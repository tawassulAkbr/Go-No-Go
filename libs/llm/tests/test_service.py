import httpx
import pytest

import llm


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
    await llm.service("kb", "GET", "/ready")
    assert timeouts == [600, 600, 90]
