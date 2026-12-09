import json

import httpx
import pytest
from services.critic.src import main as critic

from services.critic.src.main import app


@pytest.mark.asyncio
async def test_entrypoint_health_and_readiness():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        health = await client.get("/health")
        ready = await client.get("/ready")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "service": "critic"}
    assert ready.status_code == 200


@pytest.mark.asyncio
async def test_check_rejects_duplicate_ids_and_malformed_evidence():
    claim = {"id": "same", "text": "A product serves these users", "evidence_ids": ["e1"]}
    evidence = {"evidence_id": "e1", "quote": "A product serves these users"}
    cases = [
        {"claims": [claim, claim], "evidence": [evidence]},
        {"claims": [claim], "evidence": [evidence, evidence]},
        {"claims": [claim], "evidence": [{"evidence_id": "e1"}]},
    ]
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        for case in cases:
            response = await client.post("/check", json={"run_id": "r", **case})
            assert response.status_code == 422


@pytest.mark.asyncio
async def test_challenge_requires_a_supported_objection(monkeypatch):
    class FakeClient:
        def __init__(self, _run_id):
            pass

        async def chat(self, _messages, schema):
            return schema(entails=True, objection=False, evidence_id="e1",
                          quote="Users need offline archives.", reason="Supported fact")

    monkeypatch.setattr(critic, "LLMClient", FakeClient)
    request = {"run_id": "r", "require_objection": True,
               "claims": [{"id": "c1", "text": "Users need offline archives.",
                           "evidence_ids": ["e1"]}],
               "evidence": [{"evidence_id": "e1", "quote": "Users need offline archives."}]}
    response = await critic.check(critic.Check.model_validate(request))
    assert response["claims"][0]["status"] == "not_supported"

    async def objection_chat(self, _messages, schema):
        return schema(entails=True, objection=True, evidence_id="e1",
                      quote="Users need offline archives.", reason="Supported objection")

    monkeypatch.setattr(FakeClient, "chat", objection_chat)
    response = await critic.check(critic.Check.model_validate(request))
    assert response["claims"][0]["status"] == "supported"


@pytest.mark.asyncio
async def test_check_bounds_model_excerpt_and_keeps_exact_quote_rule(monkeypatch):
    prompts = []

    class FakeClient:
        def __init__(self, _run_id):
            pass

        async def chat(self, messages, schema):
            prompts.append(json.loads(messages[1]["content"]))
            return schema(
                entails=True, evidence_id="e1", quote="Users need offline archives.",
                reason="The exact request appears in the evidence.",
            )

    monkeypatch.setattr(critic, "LLMClient", FakeClient)
    full_quote = "Users need offline archives. " + "Unrelated detail. " * 100
    request = critic.Check.model_validate({
        "run_id": "bounded-check",
        "claims": [{"id": "c1", "text": "Users need offline archives.", "evidence_ids": ["e1"]}],
        "evidence": [{"evidence_id": "e1", "quote": full_quote}],
    })
    result = await critic.check(request)
    assert result["claims"][0]["status"] == "supported"
    assert len(prompts[0]["excerpts"]["e1"]) <= 700
    assert request.evidence[0].quote == full_quote


@pytest.mark.asyncio
async def test_critic_fast_verbatim_env_verifies_exact_quote_without_llm(monkeypatch):
    monkeypatch.setenv("CRITIC_FAST_VERBATIM", "true")

    class ShouldNotCall:
        def __init__(self, _run_id):
            raise AssertionError("LLMClient should not be called for exact verbatim excerpts")

    monkeypatch.setattr(critic, "LLMClient", ShouldNotCall)
    request = critic.Check.model_validate({
        "run_id": "verbatim-fast",
        "claims": [{"id": "c1", "text": "Users need offline archives.", "evidence_ids": ["e1"]}],
        "evidence": [{"evidence_id": "e1", "quote": "Users need offline archives. Extra context."}],
    })
    result = await critic.check(request)
    assert result["claims"][0]["status"] == "supported"
