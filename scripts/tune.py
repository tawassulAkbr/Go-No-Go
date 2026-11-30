"""Tune deterministic verdict settings on team-reviewed Phase 12 cases."""

from __future__ import annotations

from pathlib import Path

from jobs.evaluation.runner import Case, read_cases

VERDICTS = frozenset({"GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"})


def read_reviewed_cases(path: Path, minimum: int = 30) -> list[Case]:
    cases = read_cases(path)
    idea_ids = [case.evaluation.idea_id for case in cases]
    if len(idea_ids) != len(set(idea_ids)):
        raise ValueError("tuning needs one reviewed profile per idea")
    if len(cases) < minimum:
        raise ValueError(f"tuning needs at least {minimum} reviewed ideas")
    missing = VERDICTS - {case.expected_verdict for case in cases}
    if missing:
        raise ValueError(f"reviewed cases need all four verdicts; missing {sorted(missing)}")
    return cases
