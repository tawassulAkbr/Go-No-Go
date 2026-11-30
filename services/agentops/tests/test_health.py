import httpx
import pytest

from services.agentops.src.main import app
from services.agentops.src import main as agentops
from services.agentops.src.agentops.models import TraceRecord
from services.agentops.src.agentops.store import TraceStore


@pytest.mark.asyncio
async def test_entrypoint_health_and_readiness():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        health = await client.get("/health")
        ready = await client.get("/ready")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "service": "agentops"}
    assert ready.status_code == 200


@pytest.mark.asyncio
async def test_trace_batch_is_stored_and_retrievable(tmp_path, monkeypatch):
    monkeypatch.setattr(agentops, "store", TraceStore(tmp_path))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        posted = await client.post(
            "/trace",
            json={
                "records": [
                    {
                        "run_id": "run-2",
                        "agent": "m5",
                        "kind": "llm_call",
                        "tokens_in": 12,
                    }
                ]
            },
        )
        trace = await client.get("/runs/run-2/trace")
        summary = await client.get("/runs/run-2/summary")

    assert posted.status_code == 202
    assert posted.json() == {"accepted": 1}
    assert trace.json()[0]["tokens_in"] == 12
    assert summary.json()["steps"] == 1


@pytest.mark.asyncio
async def test_dashboard_exposes_all_six_requested_signals(tmp_path, monkeypatch):
    from services.agentops.src.agentops import analytics

    store = TraceStore(tmp_path)
    store.append(
        [
            TraceRecord(
                run_id="run-3",
                agent="m5",
                kind="llm_call",
                cost_usd=0.04,
                latency_ms=20,
                cache_hit=True,
            ),
            TraceRecord(
                run_id="run-3",
                agent="verdict",
                kind="decision",
                step="verdict",
                output={"verdict": "GO"},
                latency_ms=10,
            ),
            TraceRecord(
                run_id="run-3",
                agent="orchestrator",
                kind="decision",
                step="needs_approval",
            ),
        ]
    )
    monkeypatch.setattr(agentops, "store", store)

    async def scrape():
        return [
            ("scorer_fallbacks_total", {}, 2.0),
            ("blocked_injections_total", {}, 3.0),
        ]

    monkeypatch.setattr(analytics, "scrape_metrics", scrape)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/dashboard/data")

    metrics = response.json()
    assert metrics["cost_per_verdict_usd"] == 0.04
    assert metrics["cache_hit_rate"] == 1.0
    assert metrics["approvals"] == 1
    assert metrics["fallbacks"] == 2
    assert metrics["blocked_injections"] == 3
    assert metrics["latency_ms_by_agent"] == {
        "m5": 20.0,
        "orchestrator": 0.0,
        "verdict": 10.0,
    }


def test_dashboard_exposes_budget_spend_and_user_stops(tmp_path, monkeypatch):
    from services.agentops.src.agentops.analytics import budget_metrics

    monkeypatch.setenv("BUDGETS_PATH", str(tmp_path / "budgets.json"))
    (tmp_path / "budgets.json").write_text(
        '{"cost_micro_per_run":100000,"llm_tokens_per_run":32000,'
        '"pages_per_run":80,"steps_per_run":20}',
        encoding="utf-8",
    )
    store = TraceStore(tmp_path / "traces")
    store.append(
        [
            TraceRecord(
                run_id="budget-run",
                agent="orchestrator",
                kind="decision",
                step="needs_answer",
                output={
                    "budget": {"cost_usd": 0.02, "tokens": 1000, "pages": 2, "steps": 3}
                },
            ),
            TraceRecord(
                run_id="budget-run",
                agent="orchestrator",
                kind="decision",
                step="stopped_at_budget",
            ),
        ]
    )

    metrics = budget_metrics(store)
    assert metrics["asked_user"] == 1
    assert metrics["stopped_at_budget"] == 1
    assert metrics["spend_vs_cap"]["budget-run"] == {
        "cost_usd": 0.02,
        "cost_cap_usd": 0.1,
        "tokens": 1000,
        "token_cap": 32000,
        "pages": 2,
        "page_cap": 80,
        "steps": 3,
        "step_cap": 20,
    }
