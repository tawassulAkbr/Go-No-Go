import pytest
from fastapi import HTTPException

from services.ideation.src import main as ideation
from services.ideation.src.main import CandidateBatch, ObjectionBatch, discover
from services.ideation.tests.helpers import sample


@pytest.mark.asyncio
async def test_model_discover_runs_ideator_skeptic_and_critic(monkeypatch):
    class FakeClient:
        def __init__(self, _run_id):
            pass

        async def chat(self, _messages, schema):
            if schema is CandidateBatch:
                return CandidateBatch.model_validate({
                    "candidates": [{
                        "id": "idea-1", "title": "Research Interview Planner",
                        "description": "Help student researchers schedule interviews.",
                        "target_user": "Student researchers", "gap_id": "gap-1",
                        "evidence_ids": ["card-1#c0"], "estimated_hours": 20,
                        "skills": ["python"],
                    }]
                })
            assert schema is ObjectionBatch
            return ObjectionBatch.model_validate({"objections": [{
                "idea_id": "idea-1", "claim": "An existing product already serves these users.",
                "kind": "duplicate", "evidence_ids": ["known-product#c0"],
                "same_core_features": True, "same_target_user": True,
            }]})

    async def fake_service(_name, _method, path, body):
        if path == "/search":
            assert "Research Interview Planner" in body["query"]
            return {"evidence": [{
                "evidence_id": "known-product#c0",
                "card_id": "known-product",
                "quote": "A planner schedules interviews for student researchers.",
                "url": "https://example.org/known-product",
            }]}
        assert body["claims"]
        assert any(row["evidence_id"] == "known-product#c0" for row in body["evidence"])
        return {"claims": [{"id": "objection-0", "status": "supported"}]}

    monkeypatch.setattr(ideation, "LLMClient", FakeClient)
    monkeypatch.setattr(ideation, "service", fake_service)
    result = await discover(sample(candidates=[]))
    assert result["state"] == "no_survivors"
    assert result["debate"][0]["defeated"] is True


@pytest.mark.asyncio
async def test_model_discover_requires_budget_consent_before_calling_llm():
    with pytest.raises(HTTPException) as error:
        await discover(sample(candidates=[], budget_approved=False))
    assert error.value.status_code == 402
