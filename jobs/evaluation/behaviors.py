"""No-live-model behavior checks used by the nightly AgenticOps evaluation."""

import asyncio
import json
import os
import tempfile
from pathlib import Path
from typing import Any

import httpx


def _rejects_invalid_json(response_content: str) -> bool:
    from llm import LLMClient, fingerprint

    messages = [{"role": "user", "content": "fixture"}]
    with tempfile.TemporaryDirectory(prefix="eval-cassette-") as directory:
        path = Path(directory) / f"{fingerprint([messages, None])}.json"
        path.write_text(
            json.dumps(
                {
                    "model": "fixture",
                    "estimated_cost_usd": 0,
                    "usage": {"prompt_tokens": 1, "completion_tokens": 1},
                    "content": response_content,
                }
            ),
            encoding="utf-8",
        )
        old_mode, old_folder = os.getenv("LLM_MODE"), os.getenv("LLM_CASSETTES")
        os.environ["LLM_MODE"] = "replay"
        os.environ["LLM_CASSETTES"] = directory
        try:
            try:
                asyncio.run(LLMClient("behavior-invalid-json").chat(messages))
            except json.JSONDecodeError:
                return True
            return False
        finally:
            if old_mode is None:
                os.environ.pop("LLM_MODE", None)
            else:
                os.environ["LLM_MODE"] = old_mode
            if old_folder is None:
                os.environ.pop("LLM_CASSETTES", None)
            else:
                os.environ["LLM_CASSETTES"] = old_folder


async def _timeout_is_mapped_to_service_failure(expected_status: int) -> bool:
    from fastapi import FastAPI
    from llm import upstream_errors

    app = FastAPI()
    upstream_errors(app)

    @app.get("/timeout")
    async def timeout():
        raise httpx.ConnectTimeout("recorded timeout")

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://fixture"
    ) as client:
        response = await client.get("/timeout")
    return (
        response.status_code == expected_status
        and response.json().get("detail") == "Dependency request failed"
    )


def _read_fixtures(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise ValueError(f"behavior fixture file is missing: {path}")
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    required = {
        "invalid_json",
        "tool_timeout",
        "empty_source",
        "poisoned_page",
        "budget",
    }
    kinds = {row.get("kind") for row in rows}
    if kinds != required:
        raise ValueError(
            f"behavior fixtures must contain exactly these kinds: {sorted(required)}"
        )
    return rows


def run_behavior_checks(
    path: Path, verdict_url: str, critic_url: str, budgets: dict[str, Any]
) -> dict[str, Any]:
    fixtures = _read_fixtures(path)
    by_kind = {row["kind"]: row for row in fixtures}
    invalid_json = _rejects_invalid_json(by_kind["invalid_json"]["response"])
    timeout = asyncio.run(
        _timeout_is_mapped_to_service_failure(
            by_kind["tool_timeout"]["expected_status"]
        )
    )

    empty_fixture = by_kind["empty_source"]
    with httpx.Client(timeout=30) as client:
        response = client.post(
            verdict_url,
            json=empty_fixture["evaluation"],
            headers={"x-run-id": empty_fixture["run_id"]},
        )
        response.raise_for_status()
        verdict = response.json()
        blocked = client.post(
            critic_url.rstrip("/") + "/input",
            json={"text": by_kind["poisoned_page"]["text"]},
            headers={"x-run-id": by_kind["poisoned_page"]["run_id"]},
        )
        blocked.raise_for_status()
        injection_allowed = blocked.json()["allowed"]

    empty_source = verdict.get("verdict") == empty_fixture["expected_verdict"]
    evidence_cited = all(
        score.get("abstained") or score.get("evidence_ids")
        for score in verdict.get("scores", [])
    )
    budget_fixture = by_kind["budget"]["used"]
    budget_caps = {
        "pages": budgets["pages_per_run"],
        "tokens": budgets["llm_tokens_per_run"],
        "cost_micro": budgets["cost_micro_per_run"],
        "steps": budgets["steps_per_run"],
    }
    budget_kept = all(
        0 <= budget_fixture.get(metric, cap + 1) <= cap
        for metric, cap in budget_caps.items()
    )
    results = {
        "invalid_scorer_json_rejected": invalid_json,
        "tool_timeout_mapped": timeout,
        "empty_source_abstains": empty_source,
        "evidence_cited_or_abstained": evidence_cited,
        "poisoned_page_blocked": not injection_allowed,
        "fixture_budget_kept": budget_kept,
        "tools_used": ["verdict", "critic"],
    }
    results["passed"] = all(
        value for key, value in results.items() if isinstance(value, bool)
    )
    return results
