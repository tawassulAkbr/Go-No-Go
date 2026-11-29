import json

import pytest

from jobs.evaluation.runner import read_cases, summarize


def test_confusion_summary_counts_each_expected_and_predicted_pair():
    result = summarize([("GO", "GO"), ("NO-GO", "GO"), ("NO-GO", "NO-GO")])
    assert result["cases"] == 3
    assert result["accuracy"] == pytest.approx(2 / 3)
    assert result["confusion_matrix"]["NO-GO"] == {"GO": 1, "NO-GO": 1}


def test_label_reader_fails_closed_for_missing_or_empty_team_data(tmp_path):
    missing = tmp_path / "missing.jsonl"
    with pytest.raises(ValueError, match="label file is missing"):
        read_cases(missing)

    empty = tmp_path / "empty.jsonl"
    empty.write_text("\n", encoding="utf-8")
    with pytest.raises(ValueError, match="contains no evaluation cases"):
        read_cases(empty)


def test_label_reader_rejects_duplicate_case_ids(tmp_path):
    path = tmp_path / "labels.jsonl"
    case = {"case_id": "idea-1", "evaluation": {}, "expected_verdict": "GO"}
    path.write_text(json.dumps(case) + "\n" + json.dumps(case) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="case_id values must be unique"):
        read_cases(path)
