"""Nightly, deterministic M11 evaluation on team-supplied labelled cases."""

import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, Field, NonNegativeFloat, NonNegativeInt, PositiveInt

from contracts import DimensionScore, Profile, Verdict
from contracts.common import Dimension


class Evaluation(BaseModel):
    idea_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    version: PositiveInt
    profile: Profile
    scores: list[DimensionScore] = Field(min_length=6, max_length=6)
    independent_sources: NonNegativeInt
    platforms: NonNegativeInt
    estimated_build_hours: NonNegativeFloat
    risk_blocker: str | None = None
    duplicate_product: str | None = None
    accepted_objections: list[Dimension] = Field(default_factory=list)


Label = Literal["GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"]


class Case(BaseModel):
    case_id: str = Field(min_length=1)
    evaluation: Evaluation
    expected_verdict: Label


def read_cases(path: Path) -> list[Case]:
    if not path.is_file():
        raise ValueError(f"label file is missing: {path}")
    records = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not records:
        raise ValueError("label file contains no evaluation cases")
    ids = [record.get("case_id") for record in records]
    if len(set(ids)) != len(ids):
        raise ValueError("case_id values must be unique")
    return [Case.model_validate(record) for record in records]


def summarize(rows: Sequence[tuple[str, str]]) -> dict:
    labels = sorted({label for pair in rows for label in pair})
    confusion: dict[str, dict[str, int]] = {
        label: {prediction: 0 for prediction in labels} for label in labels
    }
    for expected, predicted in rows:
        confusion[expected][predicted] += 1
    return {
        "cases": len(rows),
        "accuracy": sum(expected == predicted for expected, predicted in rows)
        / len(rows),
        "confusion_matrix": confusion,
    }


def run(
    case_path: Path, baseline_path: Path, verdict_url: str, max_drop: float
) -> dict:
    cases = read_cases(case_path)
    if not baseline_path.is_file():
        raise ValueError(f"evaluation baseline is missing: {baseline_path}")
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    if not isinstance(baseline.get("accuracy"), (int, float)):
        raise ValueError("baseline.json must contain a numeric accuracy field")

    rows = []
    with httpx.Client(timeout=30) as client:
        for case in cases:
            response = client.post(
                verdict_url, json=case.evaluation.model_dump(mode="json")
            )
            response.raise_for_status()
            verdict = Verdict.model_validate(response.json())
            rows.append((case.expected_verdict, verdict.verdict))

    result = summarize(rows)
    result["baseline_accuracy"] = baseline["accuracy"]
    result["max_accuracy_drop"] = max_drop
    result["baseline_passed"] = result["accuracy"] >= baseline["accuracy"] - max_drop
    print(json.dumps(result, sort_keys=True))
    if not result["baseline_passed"]:
        raise ValueError(
            "nightly verdict accuracy regressed beyond the configured tolerance"
        )
    return result


if __name__ == "__main__":
    try:
        run(
            Path(os.getenv("EVAL_CASES", "/data/labelled.jsonl")),
            Path(os.getenv("EVAL_BASELINE", "/data/baseline.json")),
            os.getenv("VERDICT_URL", "http://verdict:8000/verdict"),
            float(os.getenv("EVAL_MAX_ACCURACY_DROP", "0.02")),
        )
    except (OSError, ValueError, httpx.HTTPError) as exc:
        print(f"evaluation failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
