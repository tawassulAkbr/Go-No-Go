import json
import hashlib
import sys
from pathlib import Path

import pytest

from scripts.phase12_report import (
    apply_reviewed_config,
    main,
    plot_confusion,
    read_proposal,
    read_team_approval,
    write_confusion_artifacts,
)
from services.verdict.src.engine import load_config


def proposal():
    matrix = {"GO": {"GO": 1}}
    metrics = {"cases": 1, "accuracy": 1.0, "confusion_matrix": matrix, "false_go_on_no_go": 0, "objective": 1.0}
    return {
        "baseline_version": load_config().version,
        "baseline_holdout": metrics,
        "proposal_holdout": metrics,
        "proposal": load_config().model_dump(mode="json"),
        "train_idea_ids": ["train-1"],
        "holdout_idea_ids": ["holdout-1"],
        "holdout_regressed": False,
    }


def test_proposal_reader_rejects_overlap_and_incomplete_metrics(tmp_path):
    path = tmp_path / "proposal.json"
    path.write_text(json.dumps(proposal()))
    assert read_proposal(path)["baseline_version"] == load_config().version
    value = proposal()
    value["train_idea_ids"] = ["holdout-1"]
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="overlapping"):
        read_proposal(path)
    value = proposal()
    value["proposal_holdout"].pop("confusion_matrix")
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="incomplete"):
        read_proposal(path)
    value = proposal()
    value["proposal_holdout"]["false_go_on_no_go"] = 1
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="disagree with confusion matrix"):
        read_proposal(path)


def test_before_after_exports_keep_holdout_ids_and_safety_metric(tmp_path):
    before, after = write_confusion_artifacts(proposal(), tmp_path)
    assert json.loads(before.read_text())["holdout_idea_ids"] == ["holdout-1"]
    assert json.loads(after.read_text())["false_go_on_no_go"] == 0
    with pytest.raises(ValueError, match="overwrite"):
        write_confusion_artifacts(proposal(), tmp_path)


def test_matplotlib_plot_is_a_standalone_png(tmp_path):
    pytest.importorskip("matplotlib")
    output = tmp_path / "matrices.png"
    plot_confusion(proposal(), output)
    assert output.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_approval_is_bound_to_exact_proposal_and_both_members(tmp_path):
    source = tmp_path / "proposal.json"
    source.write_text(json.dumps(proposal()))
    approval = tmp_path / "approval.json"
    row = {
        "approved_by": ["m1", "m2"],
        "rationale": "Both members reviewed holdout errors.",
        "proposal_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    }
    approval.write_text(json.dumps(row))
    assert read_team_approval(approval, source)["approved_by"] == ["m1", "m2"]
    row["approved_by"] = ["m1"]
    approval.write_text(json.dumps(row))
    with pytest.raises(ValueError, match="both m1 and m2"):
        read_team_approval(approval, source)
    row["approved_by"] = ["m1", "m2"]
    source.write_text(source.read_text() + "\n")
    approval.write_text(json.dumps(row))
    with pytest.raises(ValueError, match="different proposal"):
        read_team_approval(approval, source)


def test_config_adoption_requires_new_version_and_safe_holdout(tmp_path):
    config = tmp_path / "verdict.yaml"
    config.write_text(Path("k8s/base/config/verdict.yaml").read_text())
    report = proposal()
    with pytest.raises(ValueError, match="new version"):
        apply_reviewed_config(report, {}, config, load_config().version)
    report["holdout_regressed"] = True
    with pytest.raises(ValueError, match="safety regressed"):
        apply_reviewed_config(report, {}, config, "w3")
    report["holdout_regressed"] = False
    apply_reviewed_config(report, {}, config, "w3")
    assert load_config(config).version == "w3"


def test_weight_change_needs_written_reason(tmp_path):
    config = tmp_path / "verdict.yaml"
    config.write_text(Path("k8s/base/config/verdict.yaml").read_text())
    report = proposal()
    report["proposal"]["weights"]["startup"]["demand_pain"] += 5
    report["proposal"]["weights"]["startup"]["competition"] -= 5
    with pytest.raises(ValueError, match="documented rationale"):
        apply_reviewed_config(report, {"weight_rationale": None}, config, "w3")


def test_report_cli_renders_and_refuses_unapproved_config_change(tmp_path, monkeypatch):
    source = tmp_path / "proposal.json"
    source.write_text(json.dumps(proposal()))
    output = tmp_path / "report"
    monkeypatch.setattr(sys, "argv", ["phase12_report", "render", "--proposal", str(source), "--output-dir", str(output)])
    assert main() == 0
    assert (output / "before.json").is_file()
    assert (output / "after.json").is_file()
    assert (output / "confusion.png").is_file()
    assert main() == 1
    config = tmp_path / "verdict.yaml"
    config.write_text(Path("k8s/base/config/verdict.yaml").read_text())
    monkeypatch.setattr(sys, "argv", ["phase12_report", "apply", "--proposal", str(source), "--config", str(config), "--new-version", "w3"])
    assert main() == 1
    assert load_config(config).version == "w2"
