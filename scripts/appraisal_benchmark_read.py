"""Read the isolated PR #26 checkout prepared by appraisal_benchmark.py."""

import hashlib
import json
import sys
from pathlib import Path


def measure(repo: Path, plan_input: Path) -> dict:
    # Load only the explicitly materialized baseline, independently of the calling checkout.
    sys.path.insert(0, str(repo / "src"))
    from research_project.medical_review.codex_backend import execution_policy
    from research_project.medical_review.evaluation import prepare_evaluation_plan
    from research_project.medical_review.evaluation_packets import _instruction_files
    from research_project.medical_review.records import content_hash

    plan = prepare_evaluation_plan(repo, json.loads(plan_input.read_bytes()))
    cases = {row["case_id"]: row for row in plan["cases"]}
    instructions = []
    for row in plan["comparisons"]:
        if row["condition_id"] == "original_reviewer":
            continue
        scoped = _instruction_files(
            repo, cases[row["case_id"]], row["condition_id"], row["source_version_ids"]
        )
        instructions.append(
            {
                "case_id": row["case_id"],
                "track": row["track"],
                "condition": row["condition_id"],
                "source_version_ids": row["source_version_ids"],
                "instruction_manifest_sha256": content_hash(
                    {path: hashlib.sha256(data).hexdigest() for path, data in scoped.items()}
                ),
            }
        )
    return {"plan_id": plan["plan_id"], "runtime": execution_policy(), "instructions": instructions}


if __name__ == "__main__":
    print(json.dumps(measure(Path(sys.argv[1]), Path(sys.argv[2]))))
