"""Dashboard summaries assembled from traces and Prometheus text exposition."""

import json
import os
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import httpx

from .store import TraceStore

SAMPLE = re.compile(r"^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{([^}]*)\})?\s+([-+0-9.eE]+)\s*$")
LABEL = re.compile(r'([a-zA-Z_][a-zA-Z0-9_]*)="((?:\\.|[^"])*)"')


def parse_prometheus(text: str) -> list[tuple[str, dict[str, str], float]]:
    samples = []
    for line in text.splitlines():
        match = SAMPLE.match(line)
        if not match:
            continue
        labels = {
            key: value.replace('\\"', '"').replace("\\\\", "\\")
            for key, value in LABEL.findall(match.group(2) or "")
        }
        try:
            value = float(match.group(3))
        except ValueError:
            continue
        samples.append((match.group(1), labels, value))
    return samples


async def scrape_metrics() -> list[tuple[str, dict[str, str], float]]:
    targets = [
        item.strip()
        for item in os.getenv(
            "AGENTOPS_METRICS_TARGETS",
            "tools,scorer,critic,gateway,orchestrator,verdict,profile,kb,analyst,ideation,validators,scouts",
        ).split(",")
        if item.strip()
    ]
    samples = []
    async with httpx.AsyncClient(timeout=1.5) as client:
        for target in targets:
            url = target if "://" in target else f"http://{target}:8000/metrics"
            try:
                response = await client.get(url)
                response.raise_for_status()
                samples.extend(parse_prometheus(response.text))
            except httpx.HTTPError:
                # A metrics endpoint may be temporarily unavailable; the dashboard still loads.
                continue
    return samples


def trace_metrics(store: TraceStore) -> dict[str, Any]:
    runs = store.runs(limit=500)
    traces = [record for run in runs for record in store.trace(run["run_id"])]
    latency: dict[str, list[int]] = defaultdict(list)
    cache_calls = cache_hits = 0
    total_cost = 0.0
    verdicts = 0
    approvals = 0
    for record in traces:
        latency[record.get("agent", "unknown")].append(int(record.get("latency_ms", 0)))
        if record.get("kind") == "llm_call":
            cache_calls += 1
            cache_hits += bool(record.get("cache_hit"))
        total_cost += float(record.get("cost_usd", 0))
        output = record.get("output")
        if isinstance(output, dict) and output.get("verdict"):
            verdicts += 1
        if "approval" in str(record.get("step", record.get("tool", ""))).casefold():
            approvals += 1
    return {
        "cost_per_verdict_usd": round(total_cost / verdicts, 6) if verdicts else None,
        "latency_ms_by_agent": {
            agent: round(sum(values) / len(values), 2)
            for agent, values in sorted(latency.items())
            if values
        },
        "cache_hit_rate": round(cache_hits / cache_calls, 4) if cache_calls else None,
        "approvals": approvals,
        "traces": len(traces),
    }


def budget_metrics(store: TraceStore) -> dict[str, Any]:
    budget_path = os.getenv("BUDGETS_PATH", "/app/config/budgets.yaml")
    try:
        caps = json.loads(Path(budget_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        caps = {}
    runs = store.runs(limit=500)
    spend_by_run: dict[str, dict[str, Any]] = {}
    stopped_at_budget = asked_user = 0
    for run in runs:
        run_id = run["run_id"]
        records = store.trace(run_id)
        snapshot: dict[str, Any] = {}
        for record in records:
            step = str(record.get("step", "")).casefold()
            if step == "stopped_at_budget":
                stopped_at_budget += 1
            if step in {"needs_answer", "needs_approval"}:
                asked_user += 1
            output = record.get("output")
            if isinstance(output, dict) and isinstance(output.get("budget"), dict):
                snapshot = output["budget"]
        cost = float(snapshot.get("cost_usd", 0))
        tokens = int(snapshot.get("tokens", 0))
        pages = int(snapshot.get("pages", 0))
        steps = int(snapshot.get("steps", 0))
        spend_by_run[run_id] = {
            "cost_usd": cost,
            "cost_cap_usd": int(caps.get("cost_micro_per_run", 0)) / 1_000_000,
            "tokens": tokens,
            "token_cap": caps.get("llm_tokens_per_run"),
            "pages": pages,
            "page_cap": caps.get("pages_per_run"),
            "steps": steps,
            "step_cap": caps.get("steps_per_run"),
        }
    return {
        "spend_vs_cap": spend_by_run,
        "stopped_at_budget": stopped_at_budget,
        "asked_user": asked_user,
    }


def service_metrics(samples: list[tuple[str, dict[str, str], float]]) -> dict[str, Any]:
    fallbacks = sum(
        value for name, _, value in samples if name == "scorer_fallbacks_total"
    )
    blocked = sum(
        value
        for name, _, value in samples
        if name
        in {
            "blocked_injections",
            "blocked_injections_total",
            "critic_blocked_injections",
            "critic_blocked_injections_total",
        }
    )
    return {"fallbacks": int(fallbacks), "blocked_injections": int(blocked)}


async def dashboard_data(store: TraceStore) -> dict[str, Any]:
    return {
        **trace_metrics(store),
        **budget_metrics(store),
        **service_metrics(await scrape_metrics()),
        "latest_drift": store.latest_drift(),
    }
