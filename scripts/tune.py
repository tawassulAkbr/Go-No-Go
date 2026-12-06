"""Tune deterministic verdict settings on team-reviewed Phase 12 cases."""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from jobs.evaluation.runner import Case, read_cases, summarize
from services.verdict.src.engine import (
    DIMENSIONS,
    EvaluationInput,
    VerdictConfig,
    decide,
    load_config,
)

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


def stratified_holdout(
    cases: list[Case], fraction: float = 0.3, seed: int = 2026
) -> tuple[list[Case], list[Case]]:
    if not 0 < fraction < 1:
        raise ValueError("holdout fraction must be between zero and one")
    by_label: dict[str, list[Case]] = defaultdict(list)
    for case in cases:
        by_label[case.expected_verdict].append(case)
    if any(len(group) < 2 for group in by_label.values()):
        raise ValueError("each verdict class needs at least two cases for a holdout")
    rng = random.Random(seed)
    train: list[Case] = []
    holdout: list[Case] = []
    for label in sorted(by_label):
        group = sorted(by_label[label], key=lambda case: case.case_id)
        rng.shuffle(group)
        size = min(len(group) - 1, max(1, round(len(group) * fraction)))
        holdout.extend(group[:size])
        train.extend(group[size:])
    return train, holdout


def safety_metrics(rows: list[tuple[str, str]], false_go_penalty: float = 5.0) -> dict[str, float | int]:
    if not rows or false_go_penalty <= 0:
        raise ValueError("safety metrics need cases and a positive false-GO penalty")
    correct = sum(expected == predicted for expected, predicted in rows)
    false_go = sum(
        expected == "NO-GO" and predicted == "GO" for expected, predicted in rows
    )
    return {
        "accuracy": correct / len(rows),
        "false_go_on_no_go": false_go,
        "false_go_rate": false_go / len(rows),
        "objective": (correct - false_go_penalty * false_go) / len(rows),
    }


def evaluate_config(cases: list[Case], config: VerdictConfig) -> dict[str, object]:
    rows = [
        (
            case.expected_verdict,
            decide(EvaluationInput.model_validate(case.evaluation.model_dump()), config).verdict,
        )
        for case in cases
    ]
    return {**summarize(rows), **safety_metrics(rows)}


def threshold_candidates(config: VerdictConfig) -> list[VerdictConfig]:
    base = config.thresholds
    candidates = []
    for go, no, floor in product(
        (base.T_go - 5, base.T_go, base.T_go + 5),
        (base.T_no - 5, base.T_no, base.T_no + 5),
        (base.floor - 0.5, base.floor, base.floor + 0.5),
    ):
        if no >= go or floor < 0 or floor > 5:
            continue
        values = config.model_dump()
        values["thresholds"].update(T_go=go, T_no=no, floor=floor)
        candidates.append(VerdictConfig.model_validate(values))
    return candidates


def weight_candidates(config: VerdictConfig, step: float = 5.0) -> list[VerdictConfig]:
    if step <= 0:
        raise ValueError("weight transfer step must be positive")
    candidates = []
    for goal in sorted(config.weights):
        for source in DIMENSIONS:
            for target in DIMENSIONS:
                if source == target or config.weights[goal][source] - step <= 0:
                    continue
                values = config.model_dump()
                values["weights"][goal][source] -= step
                values["weights"][goal][target] += step
                candidates.append(VerdictConfig.model_validate(values))
    return candidates


def config_distance(candidate: VerdictConfig, baseline: VerdictConfig) -> float:
    threshold_distance = sum(
        abs(getattr(candidate.thresholds, name) - getattr(baseline.thresholds, name))
        for name in ("T_go", "T_no", "floor")
    )
    weight_distance = sum(
        abs(candidate.weights[goal][dimension] - baseline.weights[goal][dimension])
        for goal in baseline.weights
        for dimension in DIMENSIONS
    )
    return threshold_distance + weight_distance


def select_best_config(
    cases: list[Case], candidates: list[VerdictConfig], baseline: VerdictConfig
) -> tuple[VerdictConfig, dict[str, object]]:
    if not candidates:
        raise ValueError("tuning has no candidate configurations")
    measured = [(candidate, evaluate_config(cases, candidate)) for candidate in candidates]
    return max(
        measured,
        key=lambda item: (
            item[1]["objective"],
            -item[1]["false_go_on_no_go"],
            item[1]["accuracy"],
            -config_distance(item[0], baseline),
        ),
    )


def tune_cases(cases: list[Case], baseline: VerdictConfig, seed: int = 2026) -> dict[str, object]:
    train, holdout = stratified_holdout(cases, seed=seed)
    thresholds, _ = select_best_config(train, threshold_candidates(baseline), baseline)
    proposal, train_after = select_best_config(
        train, [thresholds, *weight_candidates(thresholds)], baseline
    )
    holdout_before = evaluate_config(holdout, baseline)
    holdout_after = evaluate_config(holdout, proposal)
    report = {
        "seed": seed,
        "train_idea_ids": sorted(case.evaluation.idea_id for case in train),
        "holdout_idea_ids": sorted(case.evaluation.idea_id for case in holdout),
        "baseline_version": baseline.version,
        "baseline_train": evaluate_config(train, baseline),
        "proposal_train": train_after,
        "baseline_holdout": holdout_before,
        "proposal_holdout": holdout_after,
        "holdout_regressed": holdout_after["objective"] < holdout_before["objective"],
        "proposal": proposal.model_dump(mode="json"),
    }
    if len(cases) < 50:
        counts = Counter(case.expected_verdict for case in cases)
        if min(counts.values()) >= 5:
            report["cross_validation"] = cross_validate(cases, baseline, seed=seed)
        else:
            report["cross_validation"] = {
                "available": False,
                "reason": "each verdict class needs five cases for five-fold cross-validation",
            }
    return report


def cross_validate(
    cases: list[Case], baseline: VerdictConfig, folds: int = 5, seed: int = 2026
) -> dict[str, object]:
    if folds < 2:
        raise ValueError("cross-validation needs at least two folds")
    by_label: dict[str, list[Case]] = defaultdict(list)
    for case in cases:
        by_label[case.expected_verdict].append(case)
    if any(len(group) < folds for group in by_label.values()):
        raise ValueError(f"each verdict class needs at least {folds} cases for cross-validation")
    partitions: list[list[Case]] = [[] for _ in range(folds)]
    rng = random.Random(seed)
    for label in sorted(by_label):
        group = sorted(by_label[label], key=lambda case: case.case_id)
        rng.shuffle(group)
        for index, case in enumerate(group):
            partitions[index % folds].append(case)
    measured = []
    for fold in range(folds):
        train = [case for index, group in enumerate(partitions) if index != fold for case in group]
        proposal, _ = select_best_config(train, threshold_candidates(baseline), baseline)
        proposal, _ = select_best_config(
            train, [proposal, *weight_candidates(proposal)], baseline
        )
        metrics = evaluate_config(partitions[fold], proposal)
        measured.append(
            {
                "fold": fold + 1,
                "idea_ids": sorted(case.evaluation.idea_id for case in partitions[fold]),
                "accuracy": metrics["accuracy"],
                "false_go_on_no_go": metrics["false_go_on_no_go"],
                "objective": metrics["objective"],
            }
        )
    accuracies = [item["accuracy"] for item in measured]
    return {
        "folds": measured,
        "mean_accuracy": sum(accuracies) / folds,
        "min_accuracy": min(accuracies),
        "max_accuracy": max(accuracies),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--labels", type=Path, default=Path("eval/labelled/labelled.jsonl"))
    parser.add_argument("--config", type=Path, default=Path("k8s/base/config/verdict.yaml"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    try:
        if args.output.exists():
            raise ValueError(f"refusing to overwrite existing tuning result: {args.output}")
        cases = read_reviewed_cases(args.labels)
        report = tune_cases(cases, load_config(args.config), seed=args.seed)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"tuning failed: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
