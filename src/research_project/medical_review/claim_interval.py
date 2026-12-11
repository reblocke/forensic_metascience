"""McCaskey–Rainey claim-region comparison for a reported confidence interval.

This module checks literal anchors and conditional set relationships. It cannot establish
the meaning of the anchored text, the validity of an interval, or a human disposition.
"""

from __future__ import annotations

import copy
import hashlib
import re
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path

from research_project.medical_review.bundle import unreviewed_report_ids
from research_project.medical_review.numeric import scoped_evidence_ids
from research_project.medical_review.records import content_hash, identity

CHECK_ID = "inference.claim_interval"
RULE_VERSION = "mccaskey_rainey_claim_interval_v2"
YES = "supported_across_interval"
MIXED = "not_established"
NO = "incompatible_at_reported_level"
GAP = "cannot_assess"
NA = "not_applicable"
NUM = r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?"
RATIO = {"risk_ratio", "odds_ratio", "hazard_ratio", "rate_ratio"}
LOG_RATIO = {"log_" + x for x in RATIO}
ADDITIVE = {"risk_difference", "mean_difference", "rate_difference", "difference"}
KINDS = (
    "benefit",
    "harm",
    "important_benefit",
    "important_harm",
    "excludes_benefit",
    "excludes_harm",
    "noninferiority",
    "equivalence",
    "exact_null",
    "quantitative_benefit",
    "quantitative_harm",
    "unspecified",
)


def _obj(**fields):
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


def _one(*choices):
    return {"type": "string", "enum": list(choices)}


def claim_schema():
    """Strict structured extraction schema shared by generated and offline readers."""
    text = {"type": "string"}
    nullable = {"type": ["string", "null"]}
    flag = {"type": "boolean"}
    source = {
        "anyOf": [_obj(evidence_id=text, quote=text), {"type": "null"}],
        "description": "Use an exact excerpt from one permitted evidence unit, or null.",
    }
    scope = _obj(
        **dict.fromkeys(
            (
                "outcome",
                "population",
                "horizon",
                "estimand",
                "contrast",
                "measure",
                "units",
                "benefit_direction",
                "analysis",
                "subgroup",
                "adjustment",
            ),
            nullable,
        )
    )
    for field, description in {
        "measure": "Use a native measure from "
        + ", ".join(sorted(ADDITIVE | RATIO | LOG_RATIO))
        + " when it matches the source. Preserve unsupported measures for review.",
        "contrast": "Name the subtracted groups or identify the numerator and denominator.",
        "units": "Preserve reported units. Distinguish percentage points, percent and a ratio.",
        "benefit_direction": "Use larger or smaller on the declared scale, or null when unclear.",
    }.items():
        scope["properties"][field] = {**nullable, "description": description}
    return _obj(
        finding_id=nullable,
        study_id=text,
        comparison_id=nullable,
        claim=text,
        strength=_one(
            "definitive",
            "estimate_description",
            "test_description",
            "qualified_possibility",
            "recommendation",
            "no_claim",
            "unclear",
        ),
        claim_source=source,
        claim_scope=scope,
        interval_scope=scope,
        interval=_obj(
            estimate=nullable,
            lower=nullable,
            upper=nullable,
            precision={
                **_one("rounded", "exact", "unknown"),
                "description": "Use displayed decimal strings. Exact requires a source "
                "explicitly identifying unrounded endpoints.",
            },
            type=_one(
                "confidence",
                "credible",
                "prediction",
                "tolerance",
                "limits_of_agreement",
                "simultaneous_band",
                "other",
                "unknown",
            ),
            level=nullable,
            sides=_one("two_sided", "lower_bound", "upper_bound", "unknown"),
            source=source,
        ),
        region=_obj(
            kind=_one(*KINDS),
            lower=nullable,
            upper=nullable,
            lower_inclusive=flag,
            upper_inclusive=flag,
            provenance=_one(
                "effect_null",
                "stated_value",
                "prespecified_margin",
                "sourced_threshold",
                "post_hoc",
                "illustrative",
                "sample_size_alternative",
                "uncertain",
                "missing",
            ),
            rationale=nullable,
            source=source,
        ),
        context=_obj(
            purpose=_one("empirical_claim", "precision_opportunity"),
            coverage=_one(
                "single_parameter",
                "adjusted_parameter",
                "joint_from_marginal",
                "separate_subgroups",
                "overall_safety",
                "unknown",
            ),
            formal=flag,
            alpha=nullable,
            construction={
                **nullable,
                "description": "For a formal margin test, use equal_tailed "
                "or one_sided only when the source establishes that construction.",
            },
            margin_timing=_one("prespecified", "post_hoc", "unknown"),
            method_source=source,
        ),
        impact=nullable,
        alternative=nullable,
        proposed_wording=nullable,
    )


def _validate(value, schema):
    if "anyOf" in schema:
        return _validate(value, schema["anyOf"][value is None])
    types = schema["type"]
    types = types if isinstance(types, list) else [types]
    if value is None and "null" in types:
        return
    if "object" in types and isinstance(value, dict) and set(value) == set(schema["properties"]):
        for k, v in value.items():
            _validate(v, schema["properties"][k])
        return
    if "boolean" in types and type(value) is bool:
        return
    if (
        "string" in types
        and isinstance(value, str)
        and 0 < len(value.strip()) <= 16384
        and ("enum" not in schema or value in schema["enum"])
    ):
        return
    raise ValueError("Unsupported claim interval extraction fields, type, size or value.")


def validate_claim(claim, schema=None):
    """Validate extraction fields against the current or a registered schema."""
    _validate(claim, claim_schema() if schema is None else schema)


def _anchors(req, bundle, check):
    known = scoped_evidence_ids(req, bundle)
    unmapped = unreviewed_report_ids(bundle)
    result = []
    for role, ref in (
        ("claim", req["claim_source"]),
        ("interval", req["interval"]["source"]),
        ("region", req["region"]["source"]),
        ("method", req["context"]["method_source"]),
    ):
        if ref is None:
            continue
        rows = [r for r in bundle["evidence"] if r["evidence_id"] == ref["evidence_id"]]
        if len(rows) != 1 or rows[0]["source_version_id"] not in check["source_version_ids"]:
            raise ValueError("Claim interval evidence is outside its frozen plan scope.")
        row = rows[0]
        docs = [
            d for d in bundle["documents"] if d.get("source_version_id") == row["source_version_id"]
        ]
        if len(docs) != 1:
            raise ValueError("Ambiguous source version for claim interval evidence.")
        if unmapped.intersection(docs[0]["report_ids"]):
            continue
        if ref["evidence_id"] not in known:
            raise ValueError("Claim interval cites unknown or unscoped evidence.")
        quote = ref["quote"]
        text = row["raw_value"]
        i = text.find(quote)
        if i < 0 or text.find(quote, i + 1) >= 0:
            continue
        start = len(text[:i].encode())
        result.append(
            {
                **ref,
                "role": role,
                "source_version_id": row["source_version_id"],
                "source_sha256": docs[0]["sha256"],
                "source_role": docs[0]["role"],
                "locator": row["locator"],
                "start_byte": start,
                "end_byte": start + len(quote.encode()),
            }
        )
    return result


def _decimal(value):
    if (
        not isinstance(value, str)
        or len(value) > 48
        or not re.fullmatch(NUM, value, flags=re.ASCII)
    ):
        return None
    try:
        number = Decimal(value)
    except InvalidOperation:
        return None
    return (
        number if abs(number.as_tuple().exponent) <= 60 and abs(number.adjusted()) <= 80 else None
    )


# A hyphen following a digit is a separator; the sign in '[-3, -1]' is a sign.
NUMBER_TOKEN = re.compile(rf"(?<![\w.])({NUM})(?![\w.])", re.ASCII)


def _numbers(text):
    return NUMBER_TOKEN.findall(text)


_MEASURE_LABELS = {
    "risk_ratio": r"RR|risk ratio|relative risk(?![- ]reduction)(?![- ]increase)(?![- ]change)",
    "odds_ratio": r"OR|odds ratio",
    "hazard_ratio": r"HR|hazard ratio",
    "rate_ratio": r"IRR|rate ratio",
    "risk_difference": r"RD|risk difference|absolute risk reduction",
    "mean_difference": r"MD|mean difference",
    "rate_difference": r"rate difference",
}


def _matches_measure(text, measure, *, require_label=False):
    normalized = text.replace("_", " ")
    labels = {
        m
        for m, pattern in _MEASURE_LABELS.items()
        if any(
            re.search(rf"\b{label}\b", normalized, 0 if label.isupper() else re.I)
            for label in pattern.split("|")
        )
    }
    if not labels:
        return not require_label
    # Labels also distinguish a ratio from its logarithm.
    if measure in LOG_RATIO:
        return labels == {measure[4:]} and bool(
            re.search(r"\blog(?:arithm(?:ic)?)?[- (]", normalized, re.I)
        )
    return labels == {measure} and not re.search(
        r"\blog[- (](?:RR|OR|HR|IRR|risk|odds|hazard|rate)\b", normalized, re.I
    )


def _ci_transcription(ci, text, scope):
    """Accept an unambiguous estimate, confidence level and ordered bound pair in the literal.

    Unsupported display layouts remain available to the source reviewer, without arithmetic.
    """
    text = text.replace("−", "-")
    measure = scope["measure"]
    if scope["units"] == "percentage points" and re.search(
        rf"({NUM})\s*(?:percent(?![a-z-]|\s+points?)|%)(?!\s*(?:CI|confidence|lower|upper))",
        text,
        re.I,
    ):
        return "The effect display uses percent where the claim specifies percentage points."
    if not _matches_measure(text, measure, require_label=measure in RATIO | LOG_RATIO):
        return "The display does not identify the stated effect measure and transformation."
    if ci["type"] != "confidence" or re.search(
        r"\b(?:credible|prediction|tolerance) interval|"
        r"limits of agreement|simultaneous band",
        text,
        re.I,
    ):
        return "This display does not identify a supported frequentist confidence interval."
    if ci["precision"] == "unknown" or (
        ci["precision"] == "exact"
        and not re.search(
            r"\b(?:unrounded|full precision|exact (?:values|endpoints|limits))\b", text, re.I
        )
    ):
        return "The precision of the displayed interval endpoints is unresolved."
    level, estimate = _decimal(ci["level"]), _decimal(ci["estimate"])
    if level is None or not 0 < level < 100 or estimate is None:
        return "The estimate or confidence level is missing or invalid."
    label = r"(?:CI\b|confidence\s+(?:interval|limit|bound)s?\b|(?:upper|lower) confidence bound\b)"
    markers = list(re.finditer(rf"(?<![\w.])({NUM})\s*%\s*{label}", text, re.I))
    if len(markers) != 1 or _decimal(markers[0][1]) != level:
        return "The reported confidence level and interval could not be matched unambiguously."
    before = text[: markers[0].start()]
    after = text[markers[0].end() :].lstrip(" \t=:[(")
    # A single table heading and data row can bind all three numbers.
    # Multiple data rows need a narrower source selection, including the matched heading.
    if "\n" in after:
        header, *rows = after.strip().splitlines()
        if len(rows) != 1 or "|" not in rows[0] or header.strip() not in {")", ") |", "|", ""}:
            return "The selected table does not identify a unique estimate and confidence interval."
        cell = rows[0].split("|")[-1].strip()
        row = re.fullmatch(rf"({NUM})\s*[(\[](.+)[)\]]", cell)
        if not row:
            return "The selected table row does not identify an estimate followed by its limits."
        before, after = row.groups()
    nums = _numbers(before.rstrip(" ;,(."))
    if not nums or nums[-1] != ci["estimate"]:
        return "The point estimate is not matched to its displayed value."
    sides = ci["sides"]
    if sides == "two_sided":
        pair = re.match(rf"({NUM})\s*(?:,|;|–|—|\bto\b|-)\s*({NUM})(?![\w.]\d)", after, re.I)
        # One-sided prose needs an explicit bound. Absent endpoints are never infinity by default.
        if not pair or pair.groups() != (ci["lower"], ci["upper"]):
            return "The transcribed limits differ from the display in value, order or precision."
    elif sides in {"lower_bound", "upper_bound"}:
        side = sides.split("_")[0]
        other = "upper" if side == "lower" else "lower"
        bound = re.match(rf"({NUM})(?![\w.]\d)", after)
        if (
            side not in markers[0][0].lower()
            or ci[other] is not None
            or not bound
            or bound[1] != ci[side]
        ):
            return "The source does not establish the declared one-sided confidence bound."
    else:
        return "The sidedness of the confidence interval is unknown."
    if any(ci[key] is not None and _decimal(ci[key]) is None for key in ("lower", "upper")):
        return "The reported endpoints are outside the supported finite decimal range."
    if (
        ci["lower"] is not None
        and ci["upper"] is not None
        and Decimal(ci["lower"]) > Decimal(ci["upper"])
    ):
        return "The confidence interval limits are reversed."
    return None


def _comparison(lo, hi, a, b, left_closed, right_closed):
    """Closed nonempty CI [lo,hi] versus a nonempty interval with explicit boundary semantics."""
    inside_low = lo > a or (lo == a and (left_closed or a.is_infinite()))
    inside_high = hi < b or (hi == b and (right_closed or b.is_infinite()))
    if inside_low and inside_high:
        return YES
    if hi < a or lo > b or (hi == a and not left_closed) or (lo == b and not right_closed):
        return NO
    return MIXED


def compare_interval(ci, region):
    """Classify only a matched CI and a specified native-scale region; do not use the estimate."""
    lo = Decimal(ci["lower"]) if ci["lower"] is not None else Decimal("-Infinity")
    hi = Decimal(ci["upper"]) if ci["upper"] is not None else Decimal("Infinity")
    a = Decimal(region["lower"]) if region["lower"] is not None else Decimal("-Infinity")
    b = Decimal(region["upper"]) if region["upper"] is not None else Decimal("Infinity")
    inc = (region["lower_inclusive"], region["upper_inclusive"])
    if lo > hi or a > b or (a == b and not all(inc)):
        return GAP

    def radius(bound):
        if ci["precision"] == "exact" or not bound.is_finite():
            return Decimal(0)
        return Decimal(5).scaleb(bound.as_tuple().exponent - 1)

    with localcontext() as ctx:
        ctx.prec = 220
        dl, du = radius(lo), radius(hi)
        outer = _comparison(lo - dl, hi + du, a, b, *inc)
        # Any possible reported interval is inside this outer interval.
        if outer in {YES, NO}:
            return outer
        if lo + dl <= hi - du and _comparison(lo + dl, hi - du, a, b, *inc) == MIXED:
            return MIXED
        return GAP


BOUND_OPS = {
    "lower": (r"more than|greater than|above|>", r"at least|>=|≥"),
    "upper": (r"less than|below|<", r"at most|<=|≤"),
}


def _stated_bound_matches(req, side, threshold):
    """Bind a stated magnitude to the operator, quantity and units in the anchored claim."""
    reg, scope = req["region"], req["claim_scope"]
    if reg["kind"] not in {"quantitative_benefit", "quantitative_harm"}:
        return False
    claim = req["claim"].replace("−", "-")
    if not _matches_measure(claim, scope["measure"]) or re.search(
        r"\b(?:not|never|no|failed to)\b", claim, re.I
    ):
        return False
    # Match narrow affirmative forms. Unrecognized wording remains open to source review.
    inclusive = reg[f"{side}_inclusive"]
    native_op = BOUND_OPS[side][inclusive]
    measure = scope["measure"]
    label = _MEASURE_LABELS.get(measure, "")
    if label and measure in RATIO:
        label = "|".join(f"(?-i:{word})" if word.isupper() else word for word in label.split("|"))
        match = re.search(
            rf"\b(?:{label})\b\s*(?:(?:was|is|of)\s*)?(?:{native_op})\s*"
            rf"({NUM})(?![\w]|\.\d|\s*%)",
            claim,
            re.I,
        )
        if match and _decimal(match[1]) == threshold:
            return True
    # "More than a 10% reduction" compares the reduction magnitude with 10, hence RR < 0.90.
    magnitude_op = BOUND_OPS["lower"][inclusive]
    start = rf"(?:{magnitude_op})\s*(?:an?\s+)?({NUM})\s*"
    if measure == "risk_ratio" and not re.search(r"\babsolute\b", claim, re.I):
        for m in re.finditer(
            start + r"(?:%|percent\b)\s*(?:(?:relative|mortality|risk)\s+)*(reduction|increase)\b",
            claim,
            re.I,
        ):
            amount = _decimal(m[1])
            reduction = m[2].lower() == "reduction"
            if amount is not None and amount > 0 and (side == "upper") == reduction:
                if 1 + (-amount if reduction else amount) / 100 == threshold:
                    return True
    elif measure in ADDITIVE:
        unit = re.escape(scope["units"])
        if scope["units"] == "percentage points":
            unit = r"(?:(?:percentage|percent)[- ]points?|pp)"
        # A signed difference uses the native-scale operator. A reduction/increase
        # is generally stated as a positive magnitude, even if the difference is negative.
        prefix = r"\b(difference|benefit|harm|reduction|increase)\s+(?:(?:was|is|of)\s+)?"
        direct = re.search(prefix + rf"(?:{native_op})\s*({NUM})\s*(?:{unit})(?!\w)", claim, re.I)
        if direct and direct[1].lower() == "difference" and _decimal(direct[2]) == threshold:
            return True
        magnitude = re.search(
            prefix + rf"(?:{magnitude_op})\s*({NUM})\s*(?:{unit})(?!\w)", claim, re.I
        )
        if not magnitude or _decimal(magnitude[2]) != abs(threshold):
            return False
        quantity = magnitude[1].lower()
        if quantity in {"benefit", "harm"}:
            return reg["kind"] == "quantitative_" + quantity
        if quantity in {"reduction", "increase"}:
            contrast = scope["contrast"].casefold()
            active = r"(?:active(?: treatment)?|treatment|intervention)"
            if re.fullmatch(rf"{active} minus control", contrast):
                increases_contrast = quantity == "increase"
            elif re.fullmatch(rf"control minus {active}", contrast):
                increases_contrast = quantity == "reduction"
            else:
                return False
            return increases_contrast == (side == "lower")
    return False


def _region_issue(req, quotes, null):
    reg, ctx = req["region"], req["context"]
    kind = reg["kind"]
    gain = 1 if req["claim_scope"]["benefit_direction"] == "larger" else -1
    bounds = {k: _decimal(reg[k]) for k in ("lower", "upper")}
    if any(reg[k] is not None and bounds[k] is None for k in bounds):
        return "The proposed claim region uses an unsupported bound."
    if not reg["rationale"] or reg["provenance"] in {
        "missing",
        "uncertain",
        "illustrative",
        "sample_size_alternative",
    }:
        return "No justified numerical threshold is established for this claim."
    if kind in {"benefit", "harm", "exact_null"} and reg["provenance"] != "effect_null":
        return "The directional or exact-null claim must use the null of its own effect scale."
    if kind not in {"benefit", "harm", "exact_null"} and reg["provenance"] == "effect_null":
        return "A test null cannot supply a clinical or magnitude threshold."
    if kind == "exact_null":
        if not (
            bounds["lower"] == bounds["upper"] == null
            and reg["lower_inclusive"]
            and reg["upper_inclusive"]
        ):
            return "An exact null claim requires the closed singleton at the scale's null."
    elif kind == "equivalence":
        if (
            bounds["lower"] is None
            or bounds["upper"] is None
            or not bounds["lower"] < null < bounds["upper"]
        ):
            return "Equivalence requires both clinical margins on opposite sides of the null."
    else:
        if kind == "unspecified":
            return "The language does not specify an assessable claim region."
        # Which side of the null is clinically at issue, and which side of its bound is asserted?
        direction = (
            gain
            if kind in {"benefit", "important_benefit", "quantitative_benefit", "excludes_benefit"}
            else -gain
        )
        condition = (
            -direction
            if kind in {"excludes_benefit", "excludes_harm", "noninferiority"}
            else direction
        )
        side = "lower" if condition > 0 else "upper"
        other = "upper" if side == "lower" else "lower"
        threshold = bounds[side]
        if threshold is None or bounds[other] is not None:
            return "The proposed region disagrees with the direction of the claim on this scale."
        if kind in {"benefit", "harm"}:
            if threshold != null or reg[f"{side}_inclusive"]:
                return (
                    "A directional claim requires a strict comparison with the scale-specific null."
                )
        elif (threshold - null) * direction <= 0:
            return "The threshold is on the wrong side of the null for the claimed effect."
    if req["claim_scope"]["measure"] in RATIO and any(
        v is not None and v <= 0 for v in bounds.values()
    ):
        return "This ratio threshold is outside the positive ratio scale."
    if reg["provenance"] == "stated_value":
        side = "lower" if bounds["lower"] is not None else "upper"
        if (reg["source"] is not None and "region" not in quotes) or not _stated_bound_matches(
            req, side, bounds[side]
        ):
            return "The claim does not establish this numerical bound, unit and comparison."
    elif reg["provenance"] != "effect_null":
        if "region" not in quotes:
            return "No exact, scoped source for the threshold is available."
        threshold_text = quotes["region"].replace("−", "-")
        if re.search(
            r"\b(?:no|without)\b[^.;\n]{0,48}\b(?:threshold|margin|MCID)|"
            r"\b(?:threshold|margin|MCID)\b[^.;\n]{0,32}\b(?:not|unknown|undefined)\b",
            threshold_text,
            re.I,
        ):
            return "The cited passage does not establish a clinical threshold."
        # Separate a stated margin from an observed result even within one sentence.
        threshold_text = " ".join(
            part
            for part in re.split(
                r"[;\n]|(?<=[.!?])\s+|(?:,?\s+(?:and|but|whereas|while|although)\s+|,\s+)"
                r"(?=(?:the|an?|we|our|observed|estimated)\b)",
                threshold_text,
                flags=re.I,
            )
            if re.search(
                r"\b(?:threshold|margin|MCID|meaningful|important|consequential|"
                r"negligible|unacceptable|equivalen(?:ce|t))",
                part,
                re.I,
            )
        )
        if not threshold_text:
            return "The cited passage does not identify an interpretation threshold."
        if not _matches_measure(threshold_text, req["claim_scope"]["measure"]):
            return "The threshold is specified on a different effect scale."
        units = req["claim_scope"]["units"]
        unit = re.escape(units)
        if units == "percentage points":
            unit = r"(?:percentage|percent)[- ]points?|pp\b"
        # Bind numbers to their units; an unrelated duration or baseline is not a margin.
        margins = {}
        for match in re.finditer(
            rf"(?<![\w.])({NUM}(?:\s*(?:,|and|to|–)\s*{NUM})*)\s*(?:{unit})(?!\w)",
            threshold_text,
            re.I,
        ):
            for token in NUMBER_TOKEN.finditer(match[1]):
                start = match.start(1) + token.start()
                margins[(start, start + len(token[0]))] = _decimal(token[0])
        if units in {"ratio", "log ratio"} and _matches_measure(
            threshold_text, req["claim_scope"]["measure"], require_label=True
        ):
            label = _MEASURE_LABELS.get(req["claim_scope"]["measure"].removeprefix("log_"), "")
            for match in re.finditer(
                rf"(?:{label}|margin|threshold)\s*(?:of|=|<|>)?\s*({NUM})", threshold_text, re.I
            ):
                margins[match.span(1)] = _decimal(match[1])
        for bound in bounds.values():
            if bound is None:
                continue
            # A threshold on the opposite side may be an asymmetric harm/benefit margin.
            # Multiple values on the same side do not identify one applicable threshold.
            candidates = {
                v for v in margins.values() if v is not None and (v - null) * (bound - null) > 0
            }
            if candidates != {bound}:
                return "The cited threshold and units do not identify a unique applicable margin."
        if kind in {"important_benefit", "important_harm"}:
            # An explicit native-scale criterion resolves strict vs inclusive equality.
            side = "lower" if bounds["lower"] is not None else "upper"
            for op_side, alternatives in BOUND_OPS.items():
                for inclusive, operator in enumerate(alternatives):
                    for match in re.finditer(
                        rf"(?:{operator})\s*({NUM})(?!\w|\.\d)", threshold_text, re.I
                    ):
                        if margins.get(match.span(1)) == bounds[side] and (
                            side != op_side or reg[f"{side}_inclusive"] != bool(inclusive)
                        ):
                            return (
                                "The proposed boundary disagrees with the cited clinical criterion."
                            )
    if kind == "noninferiority" or ctx["formal"]:
        if (
            kind not in {"noninferiority", "equivalence"}
            or reg["provenance"] != "prespecified_margin"
            or ctx["margin_timing"] != "prespecified"
            or "method" not in quotes
        ):
            return "Formal inference needs a source-documented prespecified margin and test."
        method = quotes["method"].lower()
        test = "non[- ]?inferior" if kind == "noninferiority" else "equivalen|\\btost\\b"
        if not re.search(test, method) or re.search(
            r"\b(?:not|never) (?:pre[- ]?specified|planned)|post[- ]hoc|"
            r"after (?:unblinding|outcome access)",
            method,
        ):
            return "The cited method does not document the prespecified test claimed."
        alpha = _decimal(ctx["alpha"])
        if (
            alpha is None
            or not 0 < alpha < Decimal("0.5")
            or not re.search(
                r"(?:prespecified|pre-specified|before (?:unblinding|outcome access))", method
            )
            or not re.search(rf"(?:alpha|α)\s*=?\s*{re.escape(ctx['alpha'])}(?!\d|\.\d)", method)
            or re.search(r"two[- ]sided\s+(?:alpha|α)", method)
            or not re.search(r"one[- ]sided|\bTOST\b", method, re.I)
        ):
            return "The timing of the margin or the declared test alpha is unresolved."
        ci = req["interval"]
        if (
            ci["sides"] == "two_sided"
            and ctx["construction"] == "equal_tailed"
            and re.search(r"equal[- ]tailed", method)
        ):
            required = 100 * (1 - 2 * alpha)
        elif (
            kind == "noninferiority"
            and ctx["construction"] == "one_sided"
            and ci["sides"] == ("lower_bound" if bounds["lower"] is not None else "upper_bound")
            and re.search(r"one[- ]sided", method)
        ):
            required = 100 * (1 - alpha)
        else:
            return "The interval construction is not matched to the declared formal test."
        if Decimal(ci["level"]) != required:
            return "The reported confidence level does not match the declared test alpha."
    return None


def _describe(ci, scope, null):
    def bound(label):
        raw = ci[label]
        if raw is None:
            return f"No finite {label} bound was reported for this one-sided interval."
        number = Decimal(raw)
        if number == null:
            meaning = "the null value"
        elif (number > null) == (scope["benefit_direction"] == "larger"):
            meaning = "benefit"
        else:
            meaning = "harm"
        display = raw if scope["measure"] in RATIO else f"{raw} {scope['units']}"
        if scope["measure"] == "risk_ratio" and number != 1:
            change = format(abs((number - 1) * 100).normalize(), "f")
            direction = "lower" if number < 1 else "higher"
            return (
                f"The {label} risk ratio of {raw} corresponds to {change}% {direction} risk "
                f"of {scope['outcome']} in the numerator group at {scope['horizon']}."
            )
        return f"The {label} limit of {display} corresponds to {meaning} for {scope['outcome']}."

    return bound("lower"), bound("upper")


def _check(req, check, quotes):
    ci, reg, ctx = req["interval"], req["region"], req["context"]
    scope = req["claim_scope"]
    lower = upper = None

    def reply(tag, reason):
        return tag, reason, lower, upper

    if check.get("review_stage") == "protocol" or check.get("applicability") == "not_applicable":
        return reply(NA, "The frozen plan has no applicable observed-result claim in this scope.")
    if check.get("required_source_gaps"):
        return reply(GAP, "The frozen plan identifies unavailable required source material.")
    if "claim" not in quotes or quotes["claim"].count(req["claim"]) != 1:
        return reply(GAP, "The original claim is not matched to a unique literal passage.")
    if req["strength"] == "unclear":
        return reply(GAP, "The strength of the empirical claim is unclear.")
    if req["strength"] != "definitive":
        return reply(NA, "The passage makes no definitive empirical assertion of this kind.")
    if not all(
        v is not None and v.lower() not in {"unknown", "unclear", "unspecified"}
        for v in scope.values()
    ):
        return reply(GAP, "The claim's scale, analysis or estimand is incompletely specified.")
    if scope != req["interval_scope"]:
        return reply(
            GAP, "The claim and interval do not refer to the same declared quantity and analysis."
        )
    measure = scope["measure"]
    if measure not in (ADDITIVE | RATIO | LOG_RATIO) or scope["benefit_direction"] not in {
        "smaller",
        "larger",
    }:
        return reply(GAP, "The effect scale or direction of benefit is unsupported or unclear.")
    null = Decimal(1 if measure in RATIO else 0)
    if "interval" not in quotes:
        return reply(GAP, "No unique source passage for the interval is available.")
    if issue := _ci_transcription(ci, quotes["interval"], scope):
        return reply(GAP, issue)
    if measure in RATIO and any(
        _decimal(ci[k]) is not None and Decimal(ci[k]) < 0 for k in ("estimate", "lower", "upper")
    ):
        return reply(GAP, "A reported effect is outside the nonnegative ratio scale.")
    lower, upper = _describe(ci, scope, null)
    if ctx["coverage"] == "overall_safety" or re.search(
        r"\b(?:is|was|were|appeared to be|shown to be) (?:generally )?safe\b|"
        r"\b(?:overall|general) safety\b",
        req["claim"],
        re.I,
    ):
        return reply(GAP, "An interval for one outcome cannot establish overall safety.")
    if ctx["coverage"] not in {"single_parameter", "adjusted_parameter"}:
        return reply(GAP, "No matched single-parameter inference supports this scope of claim.")
    if issue := _region_issue(req, quotes, null):
        return reply(GAP, issue)
    if ctx["purpose"] == "precision_opportunity" and reg["kind"] not in {
        "excludes_benefit",
        "excludes_harm",
        "equivalence",
    }:
        return reply(
            GAP, "An optional precision observation requires a specific source-grounded exclusion."
        )
    classification = compare_interval(ci, reg)
    reasons = {
        YES: "Every value in the reported interval satisfies the proposed region.",
        MIXED: "The interval contains values both satisfying and violating the proposed region.",
        NO: "No value in the reported interval satisfies the proposed region.",
        GAP: "Rounding or ambiguous boundaries can change the interval classification.",
    }
    return reply(classification, reasons[classification])


def _wording(req, tag, reason, lower, upper):
    if tag == NA:
        return None
    if lower is None:
        return None
    ci, reg, scope = req["interval"], req["region"], req["claim_scope"]
    measure = scope["measure"].replace("_", " ")
    units = "" if scope["measure"] in RATIO | LOG_RATIO else " " + scope["units"]
    subject = (
        f"The estimated {measure} for {scope['outcome']} at {scope['horizon']} "
        f"({scope['contrast']})"
    )
    if ci["sides"] == "two_sided":
        statement = (
            f"{subject} was {ci['estimate']}{units} "
            f"({ci['level']}% confidence interval {ci['lower']} to {ci['upper']})."
        )
    else:
        side = ci["sides"].split("_")[0]
        statement = (
            f"{subject} was {ci['estimate']}{units} "
            f"({ci['level']}% {side} confidence bound {ci[side]})."
        )
    if tag == GAP:
        return statement + " " + reason
    if reg["kind"] == "exact_null" and tag == MIXED:
        return statement + " The interval includes the null and nonzero effects."
    bounds = []
    if reg["lower"] is not None:
        bounds.append(f"{'at least' if reg['lower_inclusive'] else 'greater than'} {reg['lower']}")
    if reg["upper"] is not None:
        bounds.append(f"{'at most' if reg['upper_inclusive'] else 'less than'} {reg['upper']}")
    describe = " and ".join(bounds) + units
    label = {
        "equivalence": "clinical equivalence",
        "excludes_benefit": "excluding important benefit",
        "excludes_harm": "excluding important harm",
        "quantitative_benefit": "the stated benefit magnitude",
        "quantitative_harm": "the stated harm magnitude",
        "exact_null": "an exact null effect",
    }.get(reg["kind"], reg["kind"].replace("_", " "))
    material = {YES: "All", MIXED: "Only some", NO: "None"}[tag]
    sentence = (
        f"{material} of the values in the interval meet the criterion for {label} ({describe})."
    )
    if (
        reg["kind"]
        in {"important_benefit", "quantitative_benefit", "important_harm", "quantitative_harm"}
        and tag != YES
    ):
        null = "1" if scope["measure"] in RATIO else "0"
        for direction in ("benefit", "harm"):
            higher = (scope["benefit_direction"] == "larger") == (direction == "benefit")
            side = "lower" if higher else "upper"
            if (
                compare_interval(
                    ci,
                    {
                        "lower": null if side == "lower" else None,
                        "upper": null if side == "upper" else None,
                        "lower_inclusive": False,
                        "upper_inclusive": False,
                    },
                )
                == YES
            ):
                if (
                    direction == "benefit"
                    and scope["measure"] == "risk_difference"
                    and tag == MIXED
                    and reg["kind"] == "important_benefit"
                ):
                    threshold = Decimal(reg[side])
                    limit = ci[side]
                    if limit is not None and (
                        Decimal(limit) < threshold if higher else Decimal(limit) > threshold
                    ):
                        noun = (
                            "reductions" if scope["outcome"].lower() == "mortality" else "benefits"
                        )
                        sentence = (
                            f"The interval supports a benefit and includes {noun} smaller "
                            f"than the clinical threshold of {abs(threshold)}{units}."
                        )
                else:
                    sentence += f" The whole interval is on the side of {direction}."
                break
    return statement + " " + sentence


def assess_claim(claim, bundle, plan):
    """Calculate a conditional observation in its frozen plan, independently of human review."""
    validate_claim(claim)
    checks = [
        c
        for c in plan["checks"]
        if c["check_id"] == CHECK_ID
        and (c["study_id"], c["comparison_id"]) == (claim["study_id"], claim["comparison_id"])
    ]
    if len(checks) != 1:
        raise ValueError(
            "Claim interval requires one matching planned check in the original scope."
        )
    anchors = _anchors(claim, bundle, checks[0])
    quotes = {a["role"]: a["quote"] for a in anchors}
    if any(a["role"] == "method" and a["source_role"] == "registry_snapshot" for a in anchors):
        # The current snapshot alone cannot establish what preceded access to outcome data.
        quotes.pop("method", None)
    with localcontext() as ctx:
        ctx.prec = 220
        tag, reason, lower, upper = _check(claim, checks[0], quotes)
    limitations = [
        "Literal anchors and interval arithmetic leave source meaning, the estimand, "
        "the interval procedure and systematic bias subject to independent review."
    ]
    if claim["context"]["purpose"] == "precision_opportunity":
        limitations.append(
            "The comparison concerns a possible interpretation of precision. "
            "It is distinct from a false assertion by the authors."
        )
    if claim["region"]["provenance"] == "post_hoc":
        limitations.append("A post hoc threshold supplies only an exploratory comparison.")
    res = {
        "schema_version": "medical_claim_interval_result_v1",
        "check_id": CHECK_ID,
        "rule_version": RULE_VERSION,
        "rule_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "request": copy.deepcopy(claim),
        "bundle_sha256": content_hash(bundle),
        "plan_sha256": content_hash(plan),
        "classification": tag,
        "reason": reason,
        "limitations": limitations,
        "lower_interpretation": lower,
        "upper_interpretation": upper,
        "suggested_wording": _wording(claim, tag, reason, lower, upper),
        "anchors": anchors,
        "evidence_ids": sorted({a["evidence_id"] for a in anchors}),
        "input_verification": "proposed_transcription",
        "qualified_method_result": False,
    }
    return {**res, "result_id": identity("medicalclaiminterval", res)}
