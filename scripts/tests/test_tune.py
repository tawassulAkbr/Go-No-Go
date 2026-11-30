import json
import sys
from pathlib import Path

import pytest

from scripts.tune import (
    cross_validate,
    evaluate_config,
    main,
    read_reviewed_cases,
    safety_metrics,
    select_best_config,
    stratified_holdout,
    threshold_candidates,
    tune_cases,
    weight_candidates,
)
from services.verdict.src.engine import load_config


def make_cases(tmp_path: Path, count: int = 30) -> Path:
    fixture = json.loads(Path("eval/fixtures/labelled.jsonl").read_text())
    labels = ("GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE")
    rows = []
    for index in range(count):
        row = json.loads(json.dumps(fixture))
        row["case_id"] = f"case-{index}"
        row["evaluation"]["idea_id"] = f"idea-{index}"
        row["expected_verdict"] = labels[index % len(labels)]
        rows.append(row)
    path = tmp_path / "labelled.jsonl"
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    return path


def test_tuning_reader_requires_thirty_unique_ideas_and_four_outcomes(tmp_path: Path):
    path = make_cases(tmp_path)
    assert len(read_reviewed_cases(path)) == 30
    with pytest.raises(ValueError, match="at least 31"):
        read_reviewed_cases(path, minimum=31)
    rows = path.read_text().splitlines()
    duplicate = json.loads(rows[0])
    duplicate["case_id"] = "extra-case"
    path.write_text(path.read_text() + json.dumps(duplicate) + "\n")
    with pytest.raises(ValueError, match="one reviewed profile per idea"):
        read_reviewed_cases(path)


def test_stratified_holdout_is_reproducible_and_preserves_classes(tmp_path: Path):
    cases = read_reviewed_cases(make_cases(tmp_path))
    train, holdout = stratified_holdout(cases)
    again_train, again_holdout = stratified_holdout(list(reversed(cases)))
    assert {case.case_id for case in train} == {case.case_id for case in again_train}
    assert {case.case_id for case in holdout} == {case.case_id for case in again_holdout}
    assert not {case.case_id for case in train} & {case.case_id for case in holdout}
    assert {case.expected_verdict for case in holdout} == {
        "GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"
    }
    assert 0.2 <= len(holdout) / len(cases) <= 0.4


def test_false_go_on_human_no_go_has_explicit_high_penalty():
    risky = safety_metrics([("NO-GO", "GO"), ("GO", "GO"), ("PIVOT", "PIVOT")])
    safe = safety_metrics([("NO-GO", "PIVOT"), ("GO", "GO"), ("PIVOT", "PIVOT")])
    assert risky["accuracy"] == safe["accuracy"]
    assert risky["false_go_on_no_go"] == 1
    assert safe["false_go_on_no_go"] == 0
    assert safe["objective"] > risky["objective"]


def test_offline_evaluation_runs_the_real_verdict_engine(tmp_path: Path):
    fixture = json.loads(Path("eval/fixtures/labelled.jsonl").read_text())
    fixture_path = tmp_path / "one.jsonl"
    fixture_path.write_text(json.dumps(fixture) + "\n")
    from jobs.evaluation.runner import read_cases

    result = evaluate_config(read_cases(fixture_path), load_config())
    assert result["accuracy"] == 1
    assert result["confusion_matrix"]["INSUFFICIENT_EVIDENCE"]["INSUFFICIENT_EVIDENCE"] == 1


def test_threshold_candidates_include_baseline_and_valid_neighbours():
    config = load_config()
    candidates = threshold_candidates(config)
    assert len(candidates) == 27
    assert any(candidate.thresholds == config.thresholds for candidate in candidates)
    assert all(candidate.thresholds.T_no < candidate.thresholds.T_go for candidate in candidates)
    assert all(candidate.weights == config.weights for candidate in candidates)


def test_weight_candidates_transfer_five_points_within_one_goal():
    config = load_config()
    candidates = weight_candidates(config)
    assert len(candidates) > 50
    for candidate in candidates:
        changed_goals = [goal for goal in config.weights if candidate.weights[goal] != config.weights[goal]]
        assert len(changed_goals) == 1
        assert sum(candidate.weights[changed_goals[0]].values()) == 100
        assert candidate.thresholds == config.thresholds


def test_equal_candidates_prefer_unchanged_config(tmp_path: Path):
    fixture = json.loads(Path("eval/fixtures/labelled.jsonl").read_text())
    path = tmp_path / "one.jsonl"
    path.write_text(json.dumps(fixture) + "\n")
    from jobs.evaluation.runner import read_cases

    baseline = load_config()
    chosen, metrics = select_best_config(
        read_cases(path), threshold_candidates(baseline), baseline
    )
    assert chosen.thresholds == baseline.thresholds
    assert metrics["accuracy"] == 1


def test_tuning_never_uses_holdout_cases_to_select_config(tmp_path: Path):
    cases = read_reviewed_cases(make_cases(tmp_path, count=8), minimum=8)
    result = tune_cases(cases, load_config())
    assert len(result["train_idea_ids"]) + len(result["holdout_idea_ids"]) == 8
    assert not set(result["train_idea_ids"]) & set(result["holdout_idea_ids"])
    assert result["baseline_holdout"]["cases"] == len(result["holdout_idea_ids"])
    assert "false_go_on_no_go" in result["proposal_holdout"]


def test_cross_validation_reports_all_folds_and_case_ids(tmp_path: Path):
    cases = read_reviewed_cases(make_cases(tmp_path, count=8), minimum=8)
    report = cross_validate(cases, load_config(), folds=2)
    assert len(report["folds"]) == 2
    assert {idea_id for fold in report["folds"] for idea_id in fold["idea_ids"]} == {
        case.evaluation.idea_id for case in cases
    }
    with pytest.raises(ValueError, match="at least 5"):
        cross_validate(cases, load_config(), folds=5)


def test_cli_refuses_to_tune_without_reviewed_labels(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        ["tune", "--labels", str(tmp_path / "missing.jsonl"), "--output", str(tmp_path / "proposal.json")],
    )
    assert main() == 1
    assert "missing" in capsys.readouterr().err
    assert not (tmp_path / "proposal.json").exists()


def test_cli_writes_before_after_and_cv_from_deterministic_test_cases(tmp_path: Path, monkeypatch):
    labels = make_cases(tmp_path, count=32)
    output = tmp_path / "proposal.json"
    monkeypatch.setattr(
        sys,
        "argv",
        ["tune", "--labels", str(labels), "--output", str(output)],
    )
    assert main() == 0
    report = json.loads(output.read_text())
    assert report["baseline_holdout"]["cases"] > 0
    assert report["proposal_holdout"]["cases"] == report["baseline_holdout"]["cases"]
    assert len(report["cross_validation"]["folds"]) == 5
    assert report["proposal"]["version"] == load_config().version
    assert main() == 1  # Existing report cannot be silently overwritten.
