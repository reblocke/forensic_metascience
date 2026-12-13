"""Source precision controls for ordered native PDF page-coordinate replay."""

import json
import math
import random
import struct

import numpy as np
import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject, NumberObject

from research_project import integrity_replay as replay
from research_project.integrity_records import file_ref


def dump(path, value):
    path.write_text(json.dumps(value))
    return path


MODE = "mupdf_page_binary32"


def pdf_case(
    tmp_path, monkeypatch, *, suffix=".pdf", real_pdf=True, edit_content=None, page_edit=None
):
    # Independent decimal rectangle centers and a synthetic native detector hit.
    stream = random.Random(68)
    originals = [round(35 + 7 * stream.random(), 6) for _ in range(12)]
    source = tmp_path / ("markers" + suffix)
    if real_pdf:
        writer = PdfWriter()
        page = writer.add_blank_page(width=100, height=100)
        contents = DecodedStreamObject()
        contents.set_data("\n".join(f"{x - 1:.6f} 59 2 2 re f" for x in originals).encode("ascii"))
        if edit_content:
            contents.set_data(edit_content(contents.get_data()))
        page[NameObject("/Contents")] = writer._add_object(contents)
        if page_edit:
            page_edit(page)
        writer.write(source)
    else:
        source.write_text('{"not":"a PDF"}')
    target = dict(locator="page 1", axis="x", family="p1-fam0", obs_start=0, obs_end=len(originals))
    hit = dict(
        **target,
        source_kind="pdf_vector",
        scope="family",
        file=str(source),
        kind="ordered",
        a=35,
        b=7,
        n=len(originals),
        seed=68,
        offset=0,
        generator="python_random:uniform",
        excess_bits=25,
        observed=[float(np.float32(x)) for x in originals],
    )
    screen = dump(tmp_path / "screen.json", {})
    source_ref = file_ref(source)
    candidate = dict(
        candidate_id="1",
        source_id="s",
        source_sha256=source_ref["sha256"],
        hit=hit,
        margin_status="retained",
    )
    native = dump(tmp_path / "native.json", {})
    row = dict(**source_ref, id="s", native_output=native.name)
    monkeypatch.setattr(
        replay,
        "validate_screen",
        lambda *a, **kw: {"sources": [row], "candidates": [candidate], "status": "completed"},
    )
    fields = dict(
        source_sha256=source_ref["sha256"],
        candidate_id="1",
        reviewer="operator review",
        units="source_coordinates",
        locator="page 1, square centers 1 to 12, x",
    )
    tx = dict(
        **fields,
        native_target=target,
        values=originals,
        extraction_method="Read original PDF rectangle operators",
    )
    review = dict(
        **fields,
        decimals=6,
        precision_basis="Six decimal places in PDF operators",
        screen_sha256=file_ref(screen)["sha256"],
    )

    def compute():
        review["transcription"] = file_ref(dump(tmp_path / "transcription.json", tx))
        return replay._compute(screen, dump(tmp_path / "review.json", review))

    return compute, tx, review, hit


def opt_in(tx, review):
    review["source_projection"] = tx["source_projection"] = MODE
    tx["coordinate_layer"] = "original_pdf_operators"


def test_two_precision_layers_preserve_native_replay_against_original(tmp_path, monkeypatch):
    compute, tx, review, hit = pdf_case(tmp_path, monkeypatch)
    assert compute()["status"] == "source_disagrees"
    opt_in(tx, review)
    receipt = compute()
    assert receipt["status"] == "verified_at_reported_precision"
    assert [c["observed"] for c in receipt["comparison"]] == tx["values"]
    binding = receipt["source_binding"]
    assert binding["source_projection"] == MODE
    assert binding["coordinate_layer"] == "original_pdf_operators"
    assert [p["projected"] for p in binding["points"]] == hit["observed"]
    assert all(p["native_minus_projected"] == 0 for p in binding["points"])
    assert any(p["projected_minus_original"] != 0 for p in binding["points"])
    hit["seed"] += 1
    assert compute()["status"] == "disagrees"


def test_one_binary32_step_in_one_coordinate_blocks_entire_replay(tmp_path, monkeypatch):
    compute, tx, review, hit = pdf_case(tmp_path, monkeypatch)
    opt_in(tx, review)
    native = hit["observed"]
    native[-1] = float(np.nextafter(np.float32(native[-1]), np.float32(math.inf)))
    receipt = compute()
    assert receipt["status"] == "source_disagrees"
    assert len(receipt["comparison"]) == 0
    assert receipt["source_binding"]["points"][-1]["native_minus_projected"] != 0


@pytest.mark.parametrize(
    "field,value",
    [("source_kind", "pdf_image"), ("axis", "column"), ("kind", "sorted"), ("n_clipped", 1)],
)
def test_requires_ordered_vector_coordinates(tmp_path, monkeypatch, field, value):
    compute, tx, review, hit = pdf_case(tmp_path, monkeypatch)
    opt_in(tx, review)
    hit[field] = value
    with pytest.raises(ValueError, match="projection"):
        compute()


@pytest.mark.parametrize("suffix,real_pdf", [(".json", False), (".json", True), (".pdf", False)])
def test_requires_pdf_source_bytes_and_suffix(tmp_path, monkeypatch, suffix, real_pdf):
    compute, tx, review, _ = pdf_case(tmp_path, monkeypatch, suffix=suffix, real_pdf=real_pdf)
    opt_in(tx, review)
    with pytest.raises(ValueError, match="PDF"):
        compute()


@pytest.mark.parametrize(
    "alteration",
    [
        "unsupported",
        "null",
        "missing_transcription_mode",
        "missing_review_mode",
        "wrong_layer",
        "data_units",
        "target_mismatch",
        "missing_precision",
        "overflow",
        "underflow",
        "oversized_native",
        "source_hash",
        "nonfinite_original",
        "nonfinite_native",
    ],
)
def test_opt_in_fails_closed(tmp_path, monkeypatch, alteration):
    compute, tx, review, hit = pdf_case(tmp_path, monkeypatch)
    opt_in(tx, review)
    if alteration == "unsupported":
        review["source_projection"] = tx["source_projection"] = "approximate"
    elif alteration == "null":
        review["source_projection"] = tx["source_projection"] = None
    elif alteration == "missing_transcription_mode":
        del tx["source_projection"]
    elif alteration == "missing_review_mode":
        del review["source_projection"]
    elif alteration == "wrong_layer":
        tx["coordinate_layer"] = "mupdf_extracted"
    elif alteration == "data_units":
        tx["units"] = review["units"] = "data_units"
    elif alteration == "target_mismatch":
        tx["native_target"]["obs_end"] -= 1
    elif alteration == "missing_precision":
        del review["decimals"]
    elif alteration == "overflow":
        tx["values"][0] = 1.0e39
    elif alteration == "underflow":
        tx["values"][0] = 1.0e-50
    elif alteration == "oversized_native":
        hit["observed"][0] = 10**500
    elif alteration == "source_hash":
        tx["source_sha256"] = "1" * 64
    elif alteration == "nonfinite_original":
        tx["values"][0] = math.nan
    else:
        hit["observed"][0] = math.inf
    if alteration in {"overflow", "underflow"}:
        assert compute()["status"] == "source_disagrees"
        return
    with pytest.raises(ValueError):
        compute()


def test_projection_does_not_round_originals_to_make_a_match(tmp_path, monkeypatch):
    compute, tx, review, hit = pdf_case(tmp_path, monkeypatch)
    opt_in(tx, review)
    # A decimal within the identical binary32 bin differs from the original PDF operators.
    tx["values"][0] = math.nextafter(tx["values"][0], math.inf)
    assert struct.unpack("!f", struct.pack("!f", tx["values"][0]))[0] == hit["observed"][0]
    assert compute()["status"] == "source_disagrees"


@pytest.mark.parametrize("source_token", [b"39.191684", b"39.1916830000000000001"])
def test_mistyped_center_in_same_native_bin_cannot_verify(tmp_path, monkeypatch, source_token):
    compute, tx, review, hit = pdf_case(
        tmp_path,
        monkeypatch,
        edit_content=lambda buf: buf.replace(b"39.191683 59", source_token + b" 59", 1),
    )
    opt_in(tx, review)
    assert tx["values"][0] == 40.191683
    assert float(np.float32(float(source_token) + 1)) == hit["observed"][0]
    receipt = compute()
    assert receipt["status"] == "source_disagrees"
    assert receipt["comparison"] == []
    row = receipt["source_binding"]["points"][0]
    assert not row["operator_equals_transcription"]
    assert row["rectangle_operands"][0] == source_token.decode()
    assert row["original"] == float(source_token) + 1


@pytest.mark.parametrize("alteration", ["wrong_axis", "swapped", "wrong_block"])
def test_operator_binding_checks_axis_drawing_order_and_block(tmp_path, monkeypatch, alteration):
    compute, tx, review, hit = pdf_case(tmp_path, monkeypatch)
    opt_in(tx, review)
    if alteration == "wrong_axis":
        tx["native_target"]["axis"] = hit["axis"] = "y"
    elif alteration == "swapped":
        tx["values"][0], tx["values"][1] = tx["values"][1], tx["values"][0]
        hit["observed"][0], hit["observed"][1] = hit["observed"][1], hit["observed"][0]
    else:
        del tx["values"][-1]
        del hit["observed"][-1]
        hit["n"] -= 1
        hit["obs_start"] = tx["native_target"]["obs_start"] = 1
    receipt = compute()
    assert receipt["status"] == "source_disagrees"
    assert receipt["comparison"] == []


def test_a_valid_subrange_maps_to_the_absolute_rectangle_indices(tmp_path, monkeypatch):
    compute, tx, review, hit = pdf_case(tmp_path, monkeypatch)
    opt_in(tx, review)
    del tx["values"][:2]
    del hit["observed"][:2]
    hit["obs_start"] = tx["native_target"]["obs_start"] = hit["offset"] = 2
    hit["n"] -= 2
    receipt = compute()
    assert receipt["status"] == "verified_at_reported_precision"
    assert [v["drawing_index"] for v in receipt["source_binding"]["points"]] == list(range(2, 12))


@pytest.mark.parametrize(
    "alter",
    [
        lambda s: b"1 0 0 1 5 10 cm\n" + s,
        lambda s: s.replace(b"re f\n", b"re f\n1 0 0 rg\n", 1),
        lambda s: s.replace(b"2 2 re f", b"3 3 re f", 1),
        lambda s: s + b"\n/Artwork Do",
    ],
)
def test_unsupported_geometry_emits_source_gap(tmp_path, monkeypatch, alter):
    compute, tx, review, _ = pdf_case(tmp_path, monkeypatch, edit_content=alter)
    opt_in(tx, review)
    receipt = compute()
    assert receipt["status"] == "unavailable"
    assert "PDF operator readback" in receipt["reason"]
    assert receipt["comparison"] == []


@pytest.mark.parametrize(
    "alter",
    [
        lambda p: p.rotate(90),
        lambda p: setattr(p.cropbox, "lower_left", (8, 8)),
        lambda p: setattr(p.mediabox, "lower_left", (2, 2)),
        lambda p: p.__setitem__(NameObject("/UserUnit"), NumberObject(2)),
    ],
)
def test_page_coordinate_mapping_emits_source_gap(tmp_path, monkeypatch, alter):
    compute, tx, review, _ = pdf_case(tmp_path, monkeypatch, page_edit=alter)
    opt_in(tx, review)
    assert compute()["status"] == "unavailable"


def test_pdf_locator_comes_from_verified_page_axis_and_range(tmp_path, monkeypatch):
    compute, tx, review, _ = pdf_case(tmp_path, monkeypatch)
    opt_in(tx, review)
    wrong = "page 3, square centers 42 to 53, y"
    tx["locator"] = review["locator"] = wrong
    receipt = compute()
    assert receipt["locator"] == "markers.pdf!page 1, p1-fam0, x centers, rectangles 1-12"
    assert receipt["reviewer_locator_annotation"] == wrong
