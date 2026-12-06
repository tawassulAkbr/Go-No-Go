import json

import pytest

from services.agentops.src.agentops.models import TraceRecord
from services.agentops.src.agentops.store import TraceStore


def record(**changes):
    values = {
        "run_id": "run-1",
        "agent": "orchestrator",
        "step": "done",
        "kind": "decision",
        "latency_ms": 12,
        "cost_usd": 0.02,
        "output": {"verdict": "GO"},
    }
    values.update(changes)
    return TraceRecord.model_validate(values)


def test_append_writes_run_jsonl_and_aggregate_index(tmp_path):
    store = TraceStore(tmp_path)
    assert (
        store.append(
            [record(), record(step="llm_call", kind="llm_call", cost_usd=0.03)]
        )
        == 2
    )

    events = store.trace("run-1")
    index = store.index("run-1")
    lines = (
        (tmp_path / "traces" / "run-1.jsonl").read_text(encoding="utf-8").splitlines()
    )

    assert len(events) == len(lines) == 2
    assert json.loads(lines[0])["output"]["verdict"] == "GO"
    assert index["steps"] == 2
    assert index["cost"] == pytest.approx(0.05)
    assert index["latency"] == 24
    assert index["status"] == "complete"


def test_append_rejects_path_like_run_ids(tmp_path):
    store = TraceStore(tmp_path)
    with pytest.raises(ValueError, match="invalid run_id"):
        store.trace("../secrets")


def test_drift_report_is_durable_and_latest(tmp_path):
    store = TraceStore(tmp_path)
    report = {"date": "2026-11-30", "run_id": "ingest-1", "niches": {"education": 2}}
    store.write_drift(report)

    assert store.latest_drift() == report
    assert json.loads((tmp_path / "drift" / "2026-11-30.json").read_text()) == report


def test_same_day_drift_reports_keep_previous_run(tmp_path):
    store = TraceStore(tmp_path)
    first = {"date": "2026-11-30", "run_id": "ingest-1", "niches": {"education": 2}}
    second = {"date": "2026-11-30", "run_id": "ingest-2", "niches": {"education": 4}}
    store.write_drift(first)
    assert store.previous_drift("2026-11-30") == first
    store.write_drift(second)
    assert store.previous_drift("2026-11-30") == second
    assert store.latest_drift() == second
    assert (
        json.loads((tmp_path / "drift" / "2026-11-30-ingest-1.json").read_text())
        == first
    )
    assert (
        json.loads((tmp_path / "drift" / "2026-11-30-ingest-2.json").read_text())
        == second
    )
