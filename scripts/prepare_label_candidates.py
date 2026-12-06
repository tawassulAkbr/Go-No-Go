"""Prepare a blind Phase 12 candidate from an exported Validate run."""
import argparse
import json
from pathlib import Path

from jobs.evaluation.runner import Evaluation


def candidate(run):
    if run.get("phase") != "CARD":
        raise ValueError("select a completed Validate run")
    evaluation = Evaluation.model_validate(run["evaluation"])
    if run.get("run_id") != evaluation.run_id or run.get("idea_id") != evaluation.idea_id:
        raise ValueError("evaluation does not belong to this run")
    return {"case_id": evaluation.run_id, "evaluation": evaluation.model_dump(mode="json")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    records = [candidate(json.loads(path.read_text(encoding="utf-8-sig"))) for path in args.runs]
    ids = [row["evaluation"]["idea_id"] for row in records]
    if len(ids) != len(set(ids)):
        parser.error("choose one completed run per idea")
    with args.output.open("x", encoding="utf-8") as stream:
        for row in records:
            stream.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
