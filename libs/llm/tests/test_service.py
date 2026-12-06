import json

import httpx
import pytest

import llm


@pytest.mark.asyncio
async def test_model_client_waits_for_local_generation(monkeypatch):
    monkeypatch.delenv("LLM_MODE", raising=False)
    monkeypatch.setenv("LLM_CLIENT_TIMEOUT_SECONDS", "180")
    monkeypatch.setattr(llm, "record_trace", lambda *_args: None)
    timeouts = []
    original = httpx.AsyncClient

    def client(**kwargs):
        timeouts.append(kwargs["timeout"])
        return original(transport=httpx.MockTransport(lambda _request: httpx.Response(200, json={
            "content": "{}", "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            "model": "local", "estimated_cost_usd": 0,
        })), **kwargs)

    monkeypatch.setattr(llm.httpx, "AsyncClient", client)
    await llm.LLMClient("timeout-test").chat([{"role": "user", "content": "test"}])
    assert timeouts == [180.0]


@pytest.mark.asyncio
async def test_hosted_fallback_flag_reaches_tool_service(monkeypatch):
    monkeypatch.delenv("LLM_MODE", raising=False)
    monkeypatch.setattr(llm, "record_trace", lambda *_args: None)
    bodies = []
    original = httpx.AsyncClient

    def reply(request):
        bodies.append(request.read().decode())
        return httpx.Response(200, json={
            "content": "{}", "usage": {"prompt_tokens": 1, "completion_tokens": 1},
            "model": "hosted", "estimated_cost_usd": 0,
        })

    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda **kwargs: original(
        transport=httpx.MockTransport(reply), **kwargs
    ))
    await llm.LLMClient("hosted-fallback").chat(
        [{"role": "user", "content": "test"}], hosted_only=True
    )
    assert json.loads(bodies[0])["hosted_only"] is True


@pytest.mark.asyncio
async def test_scoring_service_calls_wait_for_serial_local_model(monkeypatch):
    monkeypatch.delenv("TOOL_REPLAY_FILE", raising=False)
    monkeypatch.setattr(llm, "record_trace", lambda *_args: None)
    timeouts = []
    original = httpx.AsyncClient

    def client(**kwargs):
        timeouts.append(kwargs["timeout"])
        return original(
            transport=httpx.MockTransport(lambda _request: httpx.Response(200, json={})),
            **kwargs,
        )

    monkeypatch.setattr(llm.httpx, "AsyncClient", client)
    await llm.service("validators", "POST", "/score", {"run_id": "test"})
    await llm.service("scorer", "POST", "/score", {"run_id": "test"})
    await llm.service("critic", "POST", "/check", {"run_id": "test"})
    await llm.service("kb", "GET", "/ready")
    assert timeouts == [600, 600, 600, 90]
