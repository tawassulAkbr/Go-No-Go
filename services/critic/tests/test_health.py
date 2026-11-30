import httpx
import pytest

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
