"""Prepare and verify human verdict labels for Phase 12."""

from __future__ import annotations

from pathlib import Path

from jobs.evaluation.runner import Case, read_cases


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


def read_candidate_cases(path: Path, reserved_ids: list[str]) -> list[Case]:
    cases = read_cases(path)
    idea_ids = [case.evaluation.idea_id for case in cases]
    if len(idea_ids) != len(set(idea_ids)):
        raise ValueError("candidate evaluations must contain one profile per idea")
    if set(idea_ids) != set(reserved_ids):
        missing = sorted(set(reserved_ids) - set(idea_ids))
        unexpected = sorted(set(idea_ids) - set(reserved_ids))
        raise ValueError(f"candidate IDs differ from reserved IDs: missing={missing}, unexpected={unexpected}")
    return cases
