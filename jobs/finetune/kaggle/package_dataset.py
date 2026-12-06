"""Validate and package the reviewed fine-tuning split for Kaggle upload."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from scripts.check_leakage import (  # noqa: E402
    check_leakage,
    check_manifest,
    read_labelled_ids,
    read_reserved_ids,
    read_training_ids,
)

REQUIRED = ("train.jsonl", "test.jsonl", "manifest.json")


def checked_count(path: Path, *, training: bool) -> int:
    checked = 0
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), 1
    ):
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or not isinstance(row.get("checked"), bool):
            raise ValueError(f"{path}:{line_number}: missing checked flag")
        if training and row["checked"]:
            raise ValueError(
                f"{path}:{line_number}: reviewed test example in training data"
            )
        checked += row["checked"]
    return checked


def package(data_dir: Path, ids_path: Path, labels_path: Path, output: Path) -> dict:
    reserved = read_reserved_ids(ids_path)
    labelled = read_labelled_ids(labels_path, reserved)
    train_ids, train_count = read_training_ids(data_dir / "train.jsonl")
    test_ids, test_count = read_training_ids(data_dir / "test.jsonl")
    check_leakage(labelled, train_ids | test_ids)
    check_manifest(data_dir / "manifest.json", labelled, train_ids)
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    if set(manifest["test_idea_ids"]) != test_ids:
        raise ValueError("fine-tuning manifest test IDs differ from test.jsonl")
    counts = manifest.get("counts", {})
    if (counts.get("train_examples"), counts.get("test_examples")) != (
        train_count,
        test_count,
    ):
        raise ValueError("fine-tuning manifest row counts differ from data files")
    checked_count(data_dir / "train.jsonl", training=True)
    reviewed = checked_count(data_dir / "test.jsonl", training=False)
    if counts.get("hand_checked_examples") != reviewed:
        raise ValueError("fine-tuning manifest reviewed count differs from test.jsonl")
    if train_count < 300 or reviewed < 60:
        raise ValueError("need 300 training and 60 hand-checked evaluation examples")
    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in REQUIRED:
            archive.write(data_dir / name, arcname=name)
    return {
        "train_examples": train_count,
        "test_examples": test_count,
        "zip": str(output),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "jobs/finetune/data")
    parser.add_argument("--ids", type=Path, default=ROOT / "eval/labelled/ids.txt")
    parser.add_argument(
        "--labels", type=Path, default=ROOT / "eval/labelled/labelled.jsonl"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "jobs/finetune/kaggle/upload.zip"
    )
    args = parser.parse_args()
    try:
        result = package(args.data, args.ids, args.labels, args.output)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f"Kaggle package blocked: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
