import json
from pathlib import Path

import pytest

from scripts.tune import read_reviewed_cases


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
