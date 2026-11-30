"""M13 trace ingestion, replay lookup, dashboard and drift reporting."""

from datetime import datetime, timezone
from html import escape
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import HTMLResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest

from .agentops.analytics import dashboard_data
from .agentops.models import IngestionDriftRequest, TraceBatch
from .agentops.store import TraceStore

app = FastAPI(title="AgenticOps", version="1.0")
store = TraceStore()
received = Counter(
    "agentops_traces_received_total", "Trace records accepted by AgenticOps"
)
replay_requests = Counter(
    "agentops_replay_requests_total", "Replay trace lookups requested"
)
drift_reports = Counter(
    "agentops_drift_reports_total", "Ingestion drift reports written"
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "agentops"}


@app.get("/ready")
def ready() -> dict[str, str]:
    try:
        store.initialize()
    except OSError as exc:
        raise HTTPException(503, "AgenticOps trace storage is unavailable") from exc
    return {"status": "ready", "service": "agentops"}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/trace", status_code=202)
def ingest_trace(batch: TraceBatch) -> dict[str, int]:
    try:
        count = store.append(batch.records)
    except OSError as exc:
        raise HTTPException(503, "Trace storage unavailable") from exc
    received.inc(count)
    return {"accepted": count}


@app.get("/runs")
def list_runs(limit: int = 100) -> list[dict[str, Any]]:
    if not 1 <= limit <= 500:
        raise HTTPException(422, "limit must be between 1 and 500")
    return store.runs(limit)


@app.get("/runs/{run_id}/trace")
def run_trace(run_id: str) -> list[dict[str, Any]]:
    try:
        records = store.trace(run_id)
    except ValueError as exc:
        raise HTTPException(422, "Invalid run ID") from exc
    if not records:
        raise HTTPException(404, "Trace not found")
    replay_requests.inc()
    return records


@app.get("/runs/{run_id}/summary")
def run_summary(run_id: str) -> dict[str, Any]:
    try:
        index = store.index(run_id)
    except ValueError as exc:
        raise HTTPException(422, "Invalid run ID") from exc
    if index is None:
        raise HTTPException(404, "Run not found")
    return index


@app.get("/dashboard/data")
async def dashboard_json() -> dict[str, Any]:
    return await dashboard_data(store)


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard() -> HTMLResponse:
    import json

    data = await dashboard_data(store)
    rendered = escape(json.dumps(data, indent=2, sort_keys=True))
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>AgenticOps dashboard</title><style>
body{{font:16px system-ui,sans-serif;max-width:1000px;margin:40px auto;padding:0 20px;color:#17251e}}
h1{{font-size:1.8rem}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}}
section{{border:1px solid #dce4dd;border-radius:8px;padding:16px;background:#fbfcfa}}
pre{{white-space:pre-wrap;overflow-wrap:anywhere}}small{{color:#526359}}
</style></head><body><h1>AgenticOps</h1>
<p>Operational signals from trace records and currently reachable service metrics.</p>
<div class="grid"><section><h2>Cost per verdict</h2><pre>{escape(str(data["cost_per_verdict_usd"]))} USD</pre></section>
<section><h2>Average latency by agent</h2><pre>{escape(json.dumps(data["latency_ms_by_agent"], indent=2))}</pre></section>
<section><h2>Cache hit rate</h2><pre>{escape(str(data["cache_hit_rate"]))}</pre></section>
<section><h2>Fallbacks</h2><pre>{data["fallbacks"]}</pre></section>
<section><h2>Approvals</h2><pre>{data["approvals"]}</pre></section>
<section><h2>Blocked injections</h2><pre>{data["blocked_injections"]}</pre></section></div>
<h2>Budget controls</h2><p>Runs stopped at budget: {data["stopped_at_budget"]} · Runs that asked the user: {data["asked_user"]}</p>
<details><summary>Spend against per-run caps</summary><pre>{escape(json.dumps(data["spend_vs_cap"], indent=2, sort_keys=True))}</pre></details>
<section><h2>Latest ingestion drift</h2><pre>{escape(json.dumps(data["latest_drift"], indent=2, sort_keys=True) if data["latest_drift"] else "No ingestion report yet")}</pre></section>
<p><small>Raw payload: <a href="/dashboard/data">/dashboard/data</a>.</small></p>
<details><summary>Current metrics payload</summary><pre>{rendered}</pre></details>
</body></html>"""
    return HTMLResponse(page)


def _distribution(records: list[dict[str, Any]]) -> dict[str, int]:
    result: dict[str, int] = {}
    for record in records:
        output = record.get("output")
        if isinstance(output, dict) and isinstance(output.get("verdict"), str):
            label = output["verdict"]
            result[label] = result.get(label, 0) + 1
    return result


def _total_variation(old: dict[str, int], new: dict[str, int]) -> float | None:
    if not old or not new:
        return None
    old_total, new_total = sum(old.values()), sum(new.values())
    labels = set(old) | set(new)
    return round(
        0.5
        * sum(
            abs(old.get(label, 0) / old_total - new.get(label, 0) / new_total)
            for label in labels
        ),
        6,
    )


@app.post("/drift/ingestion", status_code=201)
async def report_ingestion_drift(request: IngestionDriftRequest) -> dict[str, Any]:
    import os

    kb_url = os.getenv("KB_URL", "http://kb:8000").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(kb_url + "/stats")
            response.raise_for_status()
            stats = response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(503, "Knowledge base stats unavailable") from exc

    report_date = datetime.now(timezone.utc).date().isoformat()
    previous = store.previous_drift(report_date)
    traces = store.traces_since((previous or {}).get("created_at"))
    verdicts = _distribution(traces)
    newest_by_source = stats.get("newest_by_source", {})
    today = datetime.now(timezone.utc).date()
    age_by_source = {}
    for source, fetched_at in newest_by_source.items():
        try:
            age_by_source[source] = (
                today - datetime.fromisoformat(fetched_at).date()
            ).days
        except ValueError:
            age_by_source[source] = None
    report = {
        "date": report_date,
        "run_id": request.run_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "cards": stats["cards"],
        "freshness": {
            "newest_fetched_at": stats.get("newest_fetched_at"),
            "newest_by_source": newest_by_source,
            "age_days_by_source": age_by_source,
            "stale_percent": stats.get("stale_percent", 0),
        },
        "niches": stats["niches"],
        "niche_coverage_delta": {
            niche: count - (previous or {}).get("niches", {}).get(niche, 0)
            for niche, count in stats["niches"].items()
        },
        "verdict_distribution": verdicts,
        "verdict_distribution_total_variation": _total_variation(
            (previous or {}).get("verdict_distribution", {}), verdicts
        ),
        "previous_report_date": (previous or {}).get("date"),
    }
    store.write_drift(report)
    drift_reports.inc()
    return report


@app.get("/drift/latest")
def latest_drift() -> dict[str, Any]:
    report = store.latest_drift()
    if report is None:
        raise HTTPException(404, "No drift report has been recorded")
    return report
