"""Find repeated, explicitly labelled participant counts in different manuscript sections."""

from __future__ import annotations

import re
from collections import defaultdict

from research_project.medical_review.records import identity

HEADING = re.compile(r"^\s*#*\s*(abstract|results|table\s+[0-9]+)(?:\s*[:.]\s*(.*)|\s*)$", re.I)
COUNT = re.compile(
    r"(?<![\w.,+-])(?P<events>[0-9]{1,9})\s+"
    r"(?P<connector>(?:[a-z][a-z -]{0,45}?\s+)?among|of)\s+"
    r"(?P<denominator>[0-9]{1,9})(?![\w.,][0-9])\b",
    re.I,
)
PEOPLE = re.compile(r"\b(?:participants|patients|people|adults|children|infants)\b", re.I)
TIME = re.compile(
    r"\b(?:day|week|month|year)s?[ -]?[0-9]+\b|\b[0-9]+[ -](?:days?|weeks?|months?|years?)\b", re.I
)
GROUP = re.compile(
    r"\b(?:intervention|treatment|active|control|placebo|usual[ -]care|"
    r"both arms|all randomized|all eligible)\b",
    re.I,
)
OUTCOME = re.compile(
    r"\b(?:outcome|event|death|readmission|hospitali[sz]ation|recurrence|infection|response|admission|stroke)s?\b",
    re.I,
)


def _statements(anchors):
    section = None
    for anchor in anchors:
        for line_number, line in enumerate(anchor["raw_value"].splitlines(), 1):
            if len(line) > 500:
                continue
            header = HEADING.fullmatch(line)
            if header:
                section, line = header[1].casefold(), header[2] or ""
            elif line.lstrip().startswith("#") or (
                line.isupper() and not any(c.isdigit() for c in line)
            ):
                section = None
            if not section or not PEOPLE.search(line):
                continue
            matches = list(COUNT.finditer(line))
            if len(matches) != 1:
                continue
            match = matches[0]
            # Preserve every non-count token, including horizon, group and outcome qualifiers.
            normalized = " ".join(line.casefold().split())
            pattern = COUNT.sub(
                lambda m: "{events} " + m["connector"].casefold() + " {denominator}", normalized
            ).strip(" .")
            complete = all(p.search(line) for p in (TIME, GROUP, OUTCOME))
            yield (
                pattern,
                section,
                (int(match["events"]), int(match["denominator"])),
                complete,
                {
                    **{
                        k: anchor[k]
                        for k in ("evidence_id", "source_id", "source_version_id", "locator")
                    },
                    "raw_value": anchor["raw_value"],
                    "matched_text": line,
                    "line_within_anchor": line_number,
                },
            )


def literal_count_observations(plan, ledger, structured):
    """Compare repeated labels within distinct sections of one explicitly scoped manuscript."""
    from research_project.medical_review.appraisal_fidelity import SCOPE, source_decimal

    active = [
        r
        for r in plan["checks"]
        if r["check_id"] == "core.source_consistency" and r["selection"] == "selected"
    ]
    scopes = {tuple(s[k] for k in SCOPE): s for s in plan["scopes"]}
    versions = {
        s["source_version_id"]: s
        for s in ledger["sources"]
        if s["role"] == "manuscript" and s["availability"] == "supplied"
    }
    results = {r["result_id"]: r for r in ledger["results"]}
    by_source = defaultdict(list)
    for anchor in ledger["evidence"]:
        if anchor["source_version_id"] in versions and not anchor["unreviewed_mapping"]:
            by_source[anchor["source_version_id"]].append(anchor)
    output = []
    superseded = {s.get("supersedes_source_version_id") for s in versions.values()}
    active_versions = [v for v in by_source if v not in superseded]
    for version in active_versions:
        anchors = by_source[version]
        if (
            sum(versions[v]["source_id"] == versions[version]["source_id"] for v in active_versions)
            > 1
        ):
            continue
        matches = [r for r in active if version in r["source_version_ids"]]
        if len(matches) != 1:
            continue
        scope = {k: matches[0][k] for k in SCOPE}
        if scopes[tuple(scope.values())]["stage"] in {"protocol", "sap"}:
            continue
        groups = defaultdict(list)
        for template, *item in _statements(anchors):
            groups[template].append(item)
        for template, records in groups.items():
            if len({r[0] for r in records}) < 2:
                continue
            sources = [r[3] for r in records]
            ids = list(dict.fromkeys(s["evidence_id"] for s in sources))
            subject = identity("labelled-count", [versions[version]["source_id"], template])
            duplicates = [
                o
                for o in structured
                if all(o.get(k) == scope[k] for k in SCOPE)
                and o["check_id"] == "core.source_consistency"
                and set(ids) <= set(o["evidence_ids"])
                and all(
                    any(
                        anchor["evidence_id"] in result["evidence_ids"]
                        and result.get("numerator") is not None
                        and result.get("denominator") is not None
                        and source_decimal(result["numerator"]) == pair[0]
                        and source_decimal(result["denominator"]) == pair[1]
                        for result in (results[r] for r in o.get("result_ids", []))
                    )
                    for _, pair, _, anchor in records
                )
            ]
            if duplicates:
                # A later extraction keeps the identity of the manuscript-only concern.
                if len(duplicates) == 1:
                    duplicates[0]["subject_key"] = subject
                continue
            if len({r[1] for r in records}) < 2:
                continue
            complete = all(r[2] for r in records)
            displays = ", ".join(dict.fromkeys(f"{r[0]} {r[1][0]}/{r[1][1]}" for r in records))
            output.append(
                {
                    **scope,
                    "subject_key": subject,
                    "check_id": "core.source_consistency",
                    "state": "discrepant" if complete else "uncertain",
                    "problem": f"The same count wording gives different values ({displays}).",
                    "consequence": (
                        "Readers cannot identify the fraction for the stated group and time."
                        if complete
                        else "The population, arm, outcome or time window still needs confirmation."
                    ),
                    "alternative": "The two sections may use different populations or windows.",
                    "repair": (
                        "Check the original counts. Correct the discrepant value or label "
                        "the two populations separately."
                    ),
                    "evidence_ids": ids,
                    "locations": sources,
                    "result_ids": [],
                    "estimand_ids": [],
                    "human_input_review": "proposed",
                    "deterministic_result": {
                        "status": "literal_display_difference",
                        "qualified_method_result": False,
                    },
                }
            )
    return output
