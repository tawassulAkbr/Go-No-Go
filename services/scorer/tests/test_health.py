import httpx
import pytest

from services.scorer.src import main

app = main.app


@pytest.mark.asyncio
async def test_entrypoint_health_and_readiness(monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("LLM_MODE", "replay")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        health = await client.get("/health")
        ready = await client.get("/ready")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "service": "scorer"}
    assert ready.status_code == 200


@pytest.mark.asyncio
async def test_missing_ollama_model_requires_a_working_hosted_provider(monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.test:11434")
    monkeypatch.setenv("TOOLS_URL", "http://tools.test:8000")
    monkeypatch.setenv("LLM_MODE", "hosted")
    calls = []
    timeouts = []

    def reply(request):
        calls.append(request.url.path)
        return httpx.Response(404 if request.url.path == "/api/show" else 503)

    original = httpx.AsyncClient

    def mocked_client(**kwargs):
        timeouts.append(kwargs["timeout"])
        return original(transport=httpx.MockTransport(reply), **kwargs)

    monkeypatch.setattr(
        main.httpx,
        "AsyncClient",
        mocked_client,
    )
    async with original(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/ready")
    assert response.status_code == 503
    assert calls == ["/api/show", "/llm/ready"]
    assert timeouts[-1] >= 10
