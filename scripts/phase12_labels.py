"""Prepare and verify human verdict labels for Phase 12."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from jobs.evaluation.runner import Evaluation


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    case_id: str = Field(min_length=1)
    evaluation: Evaluation


LABEL_COLUMNS = ("idea_id", "profile_id", "verdict", "rationale")


def read_reserved_ids(path: Path, minimum: int = 30) -> list[str]:
    if not path.is_file():
        raise ValueError(f"reserved ID file is missing: {path}")
    ids = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if len(ids) != len(set(ids)):
        raise ValueError("reserved idea IDs must be unique")
    if any(any(char.isspace() for char in idea_id) for idea_id in ids):
        raise ValueError("reserved idea IDs cannot contain whitespace")
    if len(ids) < minimum:
        raise ValueError(f"need at least {minimum} reserved idea IDs; found {len(ids)}")
    return ids


def read_candidate_cases(path: Path, reserved_ids: list[str]) -> list[Candidate]:
    if not path.is_file():
        raise ValueError(f"candidate evaluation file is missing: {path}")
    cases = [
        Candidate.model_validate(json.loads(line))
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len({case.case_id for case in cases}) != len(cases):
        raise ValueError("candidate case IDs must be unique")
    idea_ids = [case.evaluation.idea_id for case in cases]
    if len(idea_ids) != len(set(idea_ids)):
        raise ValueError("candidate evaluations must contain one profile per idea")
    if set(idea_ids) != set(reserved_ids):
        missing = sorted(set(reserved_ids) - set(idea_ids))
        unexpected = sorted(set(idea_ids) - set(reserved_ids))
        raise ValueError(f"candidate IDs differ from reserved IDs: missing={missing}, unexpected={unexpected}")
    return cases


def write_label_template(cases: list[Candidate], destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=LABEL_COLUMNS)
        writer.writeheader()
        for case in cases:
            writer.writerow(
                {
                    "idea_id": case.evaluation.idea_id,
                    "profile_id": case.evaluation.profile.user_id,
                    "verdict": "",
                    "rationale": "",
                }
            )
