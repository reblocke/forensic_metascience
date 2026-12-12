"""Load the authorized offline editions of the two core trial reporting checklists."""

import hashlib
import re
from datetime import date
from pathlib import Path
from xml.etree import ElementTree

from research_project.medical_review.records import read_json

REGISTRY = Path("config/medical_review/guidance_2025/registry.json")
REGISTRY_SHA256 = "b594a8498a5d14ccecdf42bb137c6c41fd3043933e84b9ba6a08ec16ae6f130a"


def _text(element):
    return " ".join("".join(element.itertext()).split())


def load_guidance(repo: Path, *, as_of: str | None = None) -> dict:
    """Verify the registry, source bytes, edition and official table before extracting items."""
    path = repo / REGISTRY
    if hashlib.sha256(path.read_bytes()).hexdigest() != REGISTRY_SHA256:
        raise ValueError("Appraisal reporting registry hash differs from its approved edition.")
    packs = {}
    for pack in read_json(path)["packs"]:
        raw = (repo / pack["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != pack["sha256"]:
            raise ValueError("Appraisal guidance source hash differs from the approved article.")
        if pack["valid_until"] and (
            not as_of or date.fromisoformat(as_of) > date.fromisoformat(pack["valid_until"])
        ):
            raise ValueError(
                "Appraisal guidance approval expired or requires an explicit review date."
            )
        root = ElementTree.fromstring(raw)
        doi = root.findtext(".//article-meta/article-id[@pub-id-type='doi']")
        table = root.find(".//table-wrap[@id='tbl1']")
        if (
            doi != pack["doi"]
            or table is None
            or pack["edition"] not in _text(table.find("caption"))
        ):
            raise ValueError("Incorrect guidance DOI or checklist table.")
        items = {}
        section = topic = ""
        for i, row in enumerate(table.findall("./table/tbody/tr"), 1):
            cells = [_text(cell) for cell in row.findall("td")]
            if len(cells) == 1:
                section = cells[0]
                continue
            if len(cells) < 2 or not cells[-2]:
                continue
            item, wording = cells[-2:]
            if len(cells) == 3:
                topic = cells[0]
            if not re.fullmatch(r"[1-9][0-9]?[a-z]?", item) or item in items or not wording:
                raise ValueError("Invalid item in the official guidance table.")
            items[item] = {
                "item_id": item,
                "section": section,
                "topic": topic,
                "wording": wording,
                "locator": f"tbl1/tbody/tr[{i}]",
            }
        packs[pack["pack"]] = {**pack, "items": items}
    return packs
