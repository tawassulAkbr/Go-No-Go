import httpx
import pytest

from services.scorer.src.main import app


@pytest.mark.asyncio
async def test_entrypoint_health_and_readiness(monkeypatch):
    monkeypatch.setenv("LLAMA_SERVER_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("LLM_MODE", "replay")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        health = await client.get("/health")
        ready = await client.get("/ready")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "service": "scorer"}
    assert ready.status_code == 200
