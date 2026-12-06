import json
import subprocess
from pathlib import Path

from scripts.check_registry_versions import (
    registry_payload,
    validate,
    versioned_artifacts,
)


def write_registry(root: Path):
    payload = registry_payload(versioned_artifacts(root))
    path = root / "config/prompt_registry.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def test_registry_detects_a_versioned_file_changed_in_place(tmp_path):
    rubric = tmp_path / "rubrics/demand_pain@v1.yaml"
    rubric.parent.mkdir()
    rubric.write_text("version: v1\n", encoding="utf-8")
    write_registry(tmp_path)

    rubric.write_text("version: v1\nchanged: true\n", encoding="utf-8")

    assert any("hashes do not match" in error for error in validate(tmp_path))


def test_initial_registry_bootstrap_does_not_require_prior_evaluation(tmp_path):
    rubric = tmp_path / "rubrics/demand_pain@v1.yaml"
    rubric.parent.mkdir()
    rubric.write_text("version: v1\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "config", "user.name", "Registry Test"], cwd=tmp_path, check=True
    )
    subprocess.run(
        ["git", "config", "user.email", "registry@example.invalid"],
        cwd=tmp_path,
        check=True,
    )
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "existing prompts and rubrics"],
        cwd=tmp_path,
        check=True,
    )
    base = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=tmp_path, text=True
    ).strip()

    write_registry(tmp_path)

    assert validate(tmp_path, base) == []


def test_new_artifact_version_requires_passing_evaluation(tmp_path):
    rubric_v1 = tmp_path / "rubrics/demand_pain@v1.yaml"
    rubric_v1.parent.mkdir()
    rubric_v1.write_text("version: v1\n", encoding="utf-8")
    write_registry(tmp_path)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "config", "user.name", "Registry Test"], cwd=tmp_path, check=True
    )
    subprocess.run(
        ["git", "config", "user.email", "registry@example.invalid"],
        cwd=tmp_path,
        check=True,
    )
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=tmp_path, check=True)
    base = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=tmp_path, text=True
    ).strip()

    rubric_v2 = tmp_path / "rubrics/demand_pain@v2.yaml"
    rubric_v2.write_text("version: v2\n", encoding="utf-8")
    write_registry(tmp_path)
    errors = validate(tmp_path, base)
    assert any("requires a passing evaluation" in error for error in errors)

    result = tmp_path / "eval/results/version-2.json"
    result.parent.mkdir(parents=True)
    result.write_text(
        json.dumps(
            {
                "behavior_checks_passed": True,
                "registry_versions": {"rubrics/demand_pain@v2.yaml": "v2"},
            }
        ),
        encoding="utf-8",
    )
    assert validate(tmp_path, base) == []
