import json

import pytest

from scripts.check_leakage import (
    check_leakage,
    read_labelled_ids,
    read_reserved_ids,
    read_training_ids,
)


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


def test_training_rows_require_idea_ids_but_allow_multiple_dimensions(tmp_path):
    path = tmp_path / "train.jsonl"
    path.write_text("\n")
    with pytest.raises(ValueError, match="empty"):
        read_training_ids(path)
    path.write_text(json.dumps({"dimension": "risk"}) + "\n")
    with pytest.raises(ValueError, match="missing idea_id"):
        read_training_ids(path)
    path.write_text(
        json.dumps({"idea_id": "train-1", "dimension": "risk"}) + "\n"
        + json.dumps({"idea_id": "train-1", "dimension": "learning"}) + "\n"
    )
    assert read_training_ids(path) == ({"train-1"}, 2)


def test_leakage_guard_rejects_training_on_human_verdict_ideas():
    check_leakage({"heldout-1"}, {"train-1"})
    with pytest.raises(ValueError, match="Phase 12 leakage"):
        check_leakage({"heldout-1"}, {"train-1", "heldout-1"})
