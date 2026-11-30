import json

import pytest

from scripts.check_leakage import read_labelled_ids, read_reserved_ids


def test_reserved_ids_fail_closed_when_missing_empty_or_duplicated(tmp_path):
    path = tmp_path / "ids.txt"
    with pytest.raises(ValueError, match="missing"):
        read_reserved_ids(path)
    path.write_text("# waiting for team review\n")
    with pytest.raises(ValueError, match="no reviewed"):
        read_reserved_ids(path)
    path.write_text("idea-1\nidea-1\n")
    with pytest.raises(ValueError, match="unique"):
        read_reserved_ids(path)
    path.write_text("# selected\nidea-1\nidea-2\n")
    assert read_reserved_ids(path) == {"idea-1", "idea-2"}


def test_adjudicated_cases_must_match_reserved_ideas(tmp_path):
    path = tmp_path / "labelled.jsonl"
    row = {"evaluation": {"idea_id": "idea-1"}, "expected_verdict": "GO"}
    path.write_text(json.dumps(row) + "\n")
    assert read_labelled_ids(path, {"idea-1"}) == {"idea-1"}
    with pytest.raises(ValueError, match="differ from reserved"):
        read_labelled_ids(path, {"idea-1", "idea-2"})
    path.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n")
    with pytest.raises(ValueError, match="unique"):
        read_labelled_ids(path, {"idea-1"})
