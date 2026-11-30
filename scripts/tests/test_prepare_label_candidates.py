import json
from pathlib import Path

import pytest

from scripts.prepare_label_candidates import candidate


def test_blind_export_checks_ownership_and_omits_engine_result():
    path = Path(__file__).resolve().parents[2] / "eval/fixtures/labelled.jsonl"
    evaluation = json.loads(path.read_text().splitlines()[0])["evaluation"]
    run = {"evaluation": evaluation, "idea_id": evaluation["idea_id"],
           "run_id": evaluation["run_id"], "phase": "CARD", "verdict": "GO"}
    record = candidate(run)
    assert set(record) == {"case_id", "evaluation"}
    assert "verdict" not in record["evaluation"]
    with pytest.raises(ValueError, match="does not belong"):
        candidate({**run, "idea_id": "other"})
