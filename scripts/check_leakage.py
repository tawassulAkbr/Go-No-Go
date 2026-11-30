"""Fail closed when Phase 12 verdict ideas appear in fine-tuning training data."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def read_reserved_ids(path: Path) -> set[str]:
    if not path.is_file():
        raise ValueError(f"reserved idea ID file is missing: {path}")
    ids = [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if not ids:
        raise ValueError("reserved idea ID file contains no reviewed ideas")
    if len(ids) != len(set(ids)):
        raise ValueError("reserved idea IDs must be unique")
    return set(ids)


def read_labelled_ids(path: Path, reserved: set[str]) -> set[str]:
    if not path.is_file():
        raise ValueError(f"adjudicated label file is missing: {path}")
    seen: list[str] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_number}: invalid JSON") from exc
        if not isinstance(row, dict) or not isinstance(row.get("evaluation"), dict):
            raise ValueError(f"{path}:{line_number}: missing evaluation")
        idea_id = row["evaluation"].get("idea_id")
        if not isinstance(idea_id, str) or not idea_id:
            raise ValueError(f"{path}:{line_number}: missing idea_id")
        if row.get("expected_verdict") not in {
            "GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"
        }:
            raise ValueError(f"{path}:{line_number}: missing human verdict")
        seen.append(idea_id)
    if len(seen) != len(set(seen)):
        raise ValueError("adjudicated idea IDs must be unique")
    if set(seen) != reserved:
        raise ValueError(
            f"adjudicated IDs differ from reserved IDs: "
            f"missing={sorted(reserved - set(seen))}, extra={sorted(set(seen) - reserved)}"
        )
    return set(seen)


def read_training_ids(path: Path) -> tuple[set[str], int]:
    if not path.is_file():
        raise ValueError(f"fine-tuning train file is missing: {path}")
    ids: set[str] = set()
    count = 0
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_number}: invalid JSON") from exc
        if not isinstance(row, dict) or not isinstance(row.get("idea_id"), str) or not row["idea_id"].strip():
            raise ValueError(f"{path}:{line_number}: missing idea_id")
        ids.add(row["idea_id"].strip())
        count += 1
    if not count:
        raise ValueError("fine-tuning train file is empty")
    return ids, count


def check_leakage(labelled_ids: set[str], train_ids: set[str]) -> None:
    overlap = labelled_ids & train_ids
    if overlap:
        raise ValueError(
            f"Phase 12 leakage: {len(overlap)} labelled ideas in train: "
            f"{sorted(overlap)[:10]}"
        )


def check_manifest(path: Path, labelled_ids: set[str], train_ids: set[str]) -> None:
    if not path.is_file():
        raise ValueError(f"fine-tuning manifest is missing: {path}")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if manifest.get("split_by") != "idea_id":
        raise ValueError("fine-tuning manifest must split by idea_id")
    listed_train = manifest.get("train_idea_ids")
    listed_test = manifest.get("test_idea_ids")
    if not isinstance(listed_train, list) or not isinstance(listed_test, list):
        raise ValueError("fine-tuning manifest must list train and test idea IDs")
    if len(listed_train) != len(set(listed_train)) or len(listed_test) != len(set(listed_test)):
        raise ValueError("fine-tuning manifest contains duplicate idea IDs")
    if set(listed_train) != train_ids:
        raise ValueError("fine-tuning manifest train IDs differ from train.jsonl")
    if set(listed_train) & set(listed_test):
        raise ValueError("fine-tuning manifest leaks ideas between train and test")
    if labelled_ids & (set(listed_train) | set(listed_test)):
        raise ValueError("Phase 12 ideas must be excluded from all model-development splits")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ids", type=Path, default=Path("eval/labelled/ids.txt"))
    parser.add_argument("--labels", type=Path, default=Path("eval/labelled/labelled.jsonl"))
    parser.add_argument("--train", type=Path, default=Path("jobs/finetune/data/train.jsonl"))
    parser.add_argument("--manifest", type=Path, default=Path("jobs/finetune/data/manifest.json"))
    args = parser.parse_args()
    try:
        reserved = read_reserved_ids(args.ids)
        labelled = read_labelled_ids(args.labels, reserved)
        train_ids, train_rows = read_training_ids(args.train)
        check_leakage(labelled, train_ids)
        check_manifest(args.manifest, labelled, train_ids)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"leakage check failed: {exc}", file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "status": "pass",
                "labelled_ideas": len(labelled),
                "training_ideas": len(train_ids),
                "training_rows": train_rows,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
