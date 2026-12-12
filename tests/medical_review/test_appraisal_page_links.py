"""A physical PDF page in the shared evidence index must open the cited page."""

from urllib.parse import quote

import pytest
from test_appraisal_report import model

from research_project.medical_review.appraisal_report import review_markdown


@pytest.mark.parametrize(
    ("name", "locator", "metadata", "fragment"),
    [
        ("Trial paper.PDF", "page=37", {}, "#page=37"),
        ("Trial paper.PDF", "page=1", {}, "#page=1"),
        ("Trial paper.PDF", "Table A", {"page_index": 4}, "#page=5"),
        ("Trial paper.PDF", "page=0", {}, ""),
        ("Trial paper.PDF", "page=iv", {}, ""),
        ("Trial paper.txt", "page=37", {}, ""),
    ],
)
def test_evidence_link_targets_physical_pdf_page(name, locator, metadata, fragment):
    review = model()
    review["evidence"][0].update(locator=locator, **metadata)
    url = "../sources/" + quote(name)
    report = review_markdown(review, {"ms-v1": url})
    assert f"]({url}{fragment})" in report
