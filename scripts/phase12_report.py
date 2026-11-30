"""Validate and present a reviewed Phase 12 tuning proposal."""

from __future__ import annotations

import argparse
import json
import hashlib
import sys
from pathlib import Path
from typing import Any

import yaml

from services.verdict.src.engine import VerdictConfig, load_config

LABELS = ("GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE")


def read_team_approval(path: Path, proposal_path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ValueError(f"team approval is missing: {path}")
    approval = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(approval, dict):
        raise ValueError("team approval must be a JSON object")
    if set(approval.get("approved_by", [])) != {"m1", "m2"}:
        raise ValueError("team approval needs both m1 and m2")
    if not isinstance(approval.get("rationale"), str) or not approval["rationale"].strip():
        raise ValueError("team approval needs a rationale")
    digest = hashlib.sha256(proposal_path.read_bytes()).hexdigest()
    if approval.get("proposal_sha256") != digest:
        raise ValueError("team approval is for a different proposal")
    return approval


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
    if any(not isinstance(value, str) or not value.strip() for value in train + holdout):
        raise ValueError("tuning proposal idea IDs must be nonempty strings")
    if set(train) & set(holdout) or len(train) != len(set(train)) or len(holdout) != len(set(holdout)):
        raise ValueError("tuning proposal has overlapping or duplicate idea IDs")
    before = report["baseline_holdout"]
    after = report["proposal_holdout"]
    for name, result in (("baseline", before), ("proposal", after)):
        if not isinstance(result, dict) or result.get("cases") != len(holdout):
            raise ValueError(f"{name} holdout case count does not match idea IDs")
        if (
            not isinstance(result.get("confusion_matrix"), dict)
            or not isinstance(result.get("false_go_on_no_go"), int)
            or not isinstance(result.get("accuracy"), (int, float))
            or not 0 <= result["accuracy"] <= 1
            or not isinstance(result.get("objective"), (int, float))
        ):
            raise ValueError(f"{name} holdout metrics are incomplete")
        matrix = result["confusion_matrix"]
        if any(label not in LABELS for label in matrix):
            raise ValueError(f"{name} confusion matrix has unknown labels")
        if any(not isinstance(row, dict) or any(label not in LABELS for label in row) for row in matrix.values()):
            raise ValueError(f"{name} confusion matrix has unknown predictions")
        counts = [count for row in matrix.values() for count in row.values()]
        if any(not isinstance(count, int) or count < 0 for count in counts) or sum(counts) != result["cases"]:
            raise ValueError(f"{name} confusion matrix count differs from holdout size")
        correct = sum(matrix.get(label, {}).get(label, 0) for label in LABELS)
        false_go = matrix.get("NO-GO", {}).get("GO", 0)
        if (
            abs(result["accuracy"] - correct / result["cases"]) > 1e-9
            or result["false_go_on_no_go"] != false_go
            or abs(result["objective"] - (correct - 5 * false_go) / result["cases"]) > 1e-9
        ):
            raise ValueError(f"{name} metrics disagree with confusion matrix")
    config = VerdictConfig.model_validate(report["proposal"])
    if config.version != report["baseline_version"]:
        raise ValueError("proposal must retain baseline version until approved")
    if report["holdout_regressed"] != (after["objective"] < before["objective"]):
        raise ValueError("holdout regression flag disagrees with measured objective")
    return report


def write_confusion_artifacts(report: dict[str, Any], output_dir: Path) -> tuple[Path, Path]:
    before_path = output_dir / "before.json"
    after_path = output_dir / "after.json"
    if before_path.exists() or after_path.exists():
        raise ValueError("refusing to overwrite existing before/after artifacts")
    output_dir.mkdir(parents=True, exist_ok=True)
    common = {
        "source": "phase12_offline_heldout",
        "seed": report.get("seed"),
        "holdout_idea_ids": report["holdout_idea_ids"],
    }
    before = {
        **common,
        "config_version": report["baseline_version"],
        **report["baseline_holdout"],
    }
    after = {
        **common,
        "config_version": report["proposal"]["version"],
        "holdout_regressed": report["holdout_regressed"],
        **report["proposal_holdout"],
    }
    before_path.write_text(json.dumps(before, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    after_path.write_text(json.dumps(after, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return before_path, after_path


def plot_confusion(report: dict[str, Any], destination: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot as plt

    if destination.exists():
        raise ValueError(f"refusing to overwrite existing plot: {destination}")
    figure, axes = plt.subplots(1, 2, figsize=(12, 5), constrained_layout=True)
    for axis, title, metrics in zip(
        axes,
        ("Before", "After"),
        (report["baseline_holdout"], report["proposal_holdout"]),
        strict=True,
    ):
        matrix = [
            [metrics["confusion_matrix"].get(expected, {}).get(predicted, 0) for predicted in LABELS]
            for expected in LABELS
        ]
        axis.imshow(matrix, cmap="Blues", vmin=0)
        axis.set_xticks(range(4), LABELS, rotation=35, ha="right")
        axis.set_yticks(range(4), LABELS)
        axis.set_xlabel("Engine verdict")
        axis.set_ylabel("Human verdict")
        axis.set_title(
            f"{title}: accuracy {metrics['accuracy']:.1%}; false GO on NO-GO: {metrics['false_go_on_no_go']}"
        )
        for row in range(4):
            for column in range(4):
                axis.text(column, row, str(matrix[row][column]), ha="center", va="center")
    destination.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(destination, dpi=160)
    plt.close(figure)


def apply_reviewed_config(
    report: dict[str, Any], approval: dict[str, Any], config_path: Path, new_version: str
) -> None:
    baseline = load_config(config_path)
    candidate = VerdictConfig.model_validate(report["proposal"])
    if baseline.version != report["baseline_version"] or candidate.version != baseline.version:
        raise ValueError("baseline config version changed since tuning")
    if not new_version.strip() or new_version == baseline.version:
        raise ValueError("approved config needs a new version")
    before = baseline.model_dump()
    after = candidate.model_dump()
    for key in ("version", "thresholds", "weights"):
        before.pop(key)
        after.pop(key)
    if before != after:
        raise ValueError("proposal changes rules beyond thresholds and weights")
    old_metrics = report["baseline_holdout"]
    new_metrics = report["proposal_holdout"]
    if report["holdout_regressed"] or new_metrics["false_go_on_no_go"] > old_metrics["false_go_on_no_go"]:
        raise ValueError("holdout safety regressed; config cannot be applied")
    if candidate.weights != baseline.weights:
        rationale = approval.get("weight_rationale")
        if not isinstance(rationale, str) or not rationale.strip():
            raise ValueError("weight changes need a documented rationale")
    values = candidate.model_dump(mode="json")
    values["version"] = new_version
    VerdictConfig.model_validate(values)
    temporary = config_path.with_suffix(".yaml.tmp")
    temporary.write_text(yaml.safe_dump(values, sort_keys=False), encoding="utf-8")
    temporary.replace(config_path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("render", "apply"))
    parser.add_argument("--proposal", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("eval/results/phase12"))
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--new-version")
    parser.add_argument("--config", type=Path, default=Path("k8s/base/config/verdict.yaml"))
    args = parser.parse_args()
    try:
        report = read_proposal(args.proposal)
        if args.action == "render":
            plot = args.output_dir / "confusion.png"
            if any((args.output_dir / name).exists() for name in ("before.json", "after.json", "confusion.png")):
                raise ValueError("refusing to overwrite existing Phase 12 report artifacts")
            write_confusion_artifacts(report, args.output_dir)
            plot_confusion(report, plot)
            print(f"wrote {args.output_dir}")
        else:
            if args.approval is None or args.new_version is None:
                raise ValueError("apply needs --approval and --new-version")
            approval = read_team_approval(args.approval, args.proposal)
            apply_reviewed_config(report, approval, args.config, args.new_version)
            print(f"updated {args.config} to {args.new_version}")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Phase 12 report failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
