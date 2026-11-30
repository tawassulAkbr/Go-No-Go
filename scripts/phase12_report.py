"""Validate and present a reviewed Phase 12 tuning proposal."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from services.verdict.src.engine import VerdictConfig


def read_proposal(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ValueError(f"tuning proposal is missing: {path}")
    report = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(report, dict):
        raise ValueError("tuning proposal must be a JSON object")
    required = {
        "baseline_version", "baseline_holdout", "proposal_holdout", "proposal",
        "train_idea_ids", "holdout_idea_ids", "holdout_regressed",
    }
    if required - report.keys():
        raise ValueError(f"tuning proposal is incomplete: {sorted(required - report.keys())}")
    train = report["train_idea_ids"]
    holdout = report["holdout_idea_ids"]
    if not isinstance(train, list) or not isinstance(holdout, list) or not train or not holdout:
        raise ValueError("tuning proposal needs nonempty train and holdout idea IDs")
    if set(train) & set(holdout) or len(train) != len(set(train)) or len(holdout) != len(set(holdout)):
        raise ValueError("tuning proposal has overlapping or duplicate idea IDs")
    before = report["baseline_holdout"]
    after = report["proposal_holdout"]
    for name, result in (("baseline", before), ("proposal", after)):
        if not isinstance(result, dict) or result.get("cases") != len(holdout):
            raise ValueError(f"{name} holdout case count does not match idea IDs")
        if not isinstance(result.get("confusion_matrix"), dict) or not isinstance(result.get("false_go_on_no_go"), int):
            raise ValueError(f"{name} holdout metrics are incomplete")
    config = VerdictConfig.model_validate(report["proposal"])
    if config.version != report["baseline_version"]:
        raise ValueError("proposal must retain baseline version until approved")
    if report["holdout_regressed"] != (after["objective"] < before["objective"]):
        raise ValueError("holdout regression flag disagrees with measured objective")
    return report
