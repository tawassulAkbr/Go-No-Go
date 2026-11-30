import json
from pathlib import Path

import pytest

from scripts.phase12_labels import read_candidate_cases, read_reserved_ids


def test_reserved_ids_require_at_least_thirty_unique_ideas(tmp_path: Path):
    path = tmp_path / "ids.txt"
    path.write_text("# P12 ideas\n" + "\n".join(f"idea-{n}" for n in range(30)))
    assert len(read_reserved_ids(path)) == 30
    with pytest.raises(ValueError, match="at least 31"):
        read_reserved_ids(path, minimum=31)
    path.write_text("idea-1\nidea-1\n")
    with pytest.raises(ValueError, match="unique"):
        read_reserved_ids(path)


def test_candidate_cases_must_match_reserved_ideas(tmp_path: Path):
    fixture = json.loads(Path("eval/fixtures/labelled.jsonl").read_text())
    fixture["case_id"] = "idea-1"
    fixture["evaluation"]["idea_id"] = "idea-1"
    fixture.pop("expected_verdict")
    fixture.pop("required_tools")
    fixture.pop("budget_used")
    path = tmp_path / "candidates.jsonl"
    path.write_text(json.dumps(fixture) + "\n")
    assert read_candidate_cases(path, ["idea-1"])[0].evaluation.idea_id == "idea-1"
    with pytest.raises(ValueError, match="candidate IDs differ"):
        read_candidate_cases(path, ["idea-2"])
    duplicate = dict(fixture, case_id="idea-2")
    path.write_text(json.dumps(fixture) + "\n" + json.dumps(duplicate) + "\n")
    with pytest.raises(ValueError, match="one profile per idea"):
        read_candidate_cases(path, ["idea-1", "idea-2"])
