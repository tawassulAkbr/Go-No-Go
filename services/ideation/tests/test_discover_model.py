import pytest
from fastapi import HTTPException

from services.ideation.src import main as ideation
from services.ideation.src.main import (
    CandidateBatch,
    GapFindingBatch,
    ObjectionBatch,
    discover,
)
from services.ideation.tests.helpers import sample


@pytest.mark.asyncio
async def test_model_discover_runs_ideator_skeptic_and_critic(monkeypatch):
    class FakeClient:
        def __init__(self, _run_id):
            pass

        async def chat(self, _messages, schema):
            if schema is CandidateBatch:
                return CandidateBatch.model_validate(
                    {
                        "candidates": [
                            {
                                "id": "idea-1",
                                "title": "Research Interview Planner",
                                "description": "Help student researchers schedule interviews.",
                                "target_user": "Student researchers",
                                "gap_id": "gap-1",
                                "evidence_ids": ["card-1#c0"],
                                "estimated_hours": 20,
                                "skills": ["python"],
                            }
                        ]
                    }
                )
            if schema is GapFindingBatch:
                return GapFindingBatch.model_validate(
                    {
                        "findings": [
                            {
                                "idea_id": "idea-1",
                                "kind": "complaint",
                                "claim": "Researchers struggle to schedule interviews.",
                                "evidence_ids": ["card-1#c0"],
                            }
                        ]
                    }
                )
            assert schema is ObjectionBatch
            return ObjectionBatch.model_validate(
                {
                    "objections": [
                        {
                            "idea_id": "idea-1",
                            "claim": "An existing product already serves these users.",
                            "kind": "duplicate",
                            "evidence_ids": ["known-product#c0"],
                            "same_core_features": True,
                            "same_target_user": True,
                        }
                    ]
                }
            )

    async def fake_service(_name, _method, path, body):
        if path == "/search":
            assert "Research Interview Planner" in body["query"]
            return {
                "evidence": [
                    {
                        "evidence_id": "known-product#c0",
                        "card_id": "known-product",
                        "quote": "A planner schedules interviews for student researchers.",
                        "url": "https://example.org/known-product",
                    }
                ]
            }
        assert body["claims"]
        assert any(row["evidence_id"] == "known-product#c0" for row in body["evidence"])
        return {"claims": [{"id": "objection-0", "status": "supported"}]}

    monkeypatch.setattr(ideation, "LLMClient", FakeClient)
    monkeypatch.setattr(ideation, "service", fake_service)
    result = await discover(sample(candidates=[]))
    assert result["state"] == "no_survivors"
    assert result["debate"][0]["defeated"] is True


@pytest.mark.asyncio
async def test_gap_analyst_drops_unsupported_findings(monkeypatch):
    class FakeClient:
        def __init__(self, _run_id):
            pass

        async def chat(self, _messages, schema):
            if schema is CandidateBatch:
                return CandidateBatch.model_validate(
                    {
                        "candidates": [
                            {
                                "id": "idea-1",
                                "title": "Research Interview Planner",
                                "description": "Help student researchers schedule interviews.",
                                "target_user": "Student researchers",
                                "gap_id": "gap-1",
                                "evidence_ids": ["card-1#c0"],
                                "estimated_hours": 20,
                            }
                        ]
                    }
                )
            if schema is GapFindingBatch:
                return GapFindingBatch.model_validate(
                    {
                        "findings": [
                            {
                                "idea_id": "idea-1",
                                "kind": "complaint",
                                "claim": "Scheduling is difficult.",
                                "evidence_ids": ["card-1#c0"],
                            },
                            {
                                "idea_id": "idea-1",
                                "kind": "missing_feature",
                                "claim": "All products lack reminders.",
                                "evidence_ids": ["invented"],
                            },
                        ]
                    }
                )
            return ObjectionBatch(objections=[])

    async def fake_service(_name, _method, path, body):
        if path == "/search":
            return {"evidence": []}
        return {
            "claims": [
                {"id": claim["id"], "status": "supported"} for claim in body["claims"]
            ]
        }

    monkeypatch.setattr(ideation, "LLMClient", FakeClient)
    monkeypatch.setattr(ideation, "service", fake_service)
    result = await discover(sample(candidates=[]))
    assert result["results"][0]["gap_findings"] == [
        {
            "kind": "complaint",
            "claim": "Scheduling is difficult.",
            "evidence_ids": ["card-1#c0"],
        }
    ]


@pytest.mark.asyncio
async def test_model_discover_requires_budget_consent_before_calling_llm():
    with pytest.raises(HTTPException) as error:
        await discover(sample(candidates=[], budget_approved=False))
    assert error.value.status_code == 402


@pytest.mark.asyncio
async def test_duplicate_objection_requires_a_kb_product_match(monkeypatch):
    class FakeClient:
        def __init__(self, _run_id):
            pass

        async def chat(self, _messages, schema):
            if schema is CandidateBatch:
                return CandidateBatch(candidates=sample().candidates)
            if schema is GapFindingBatch:
                return GapFindingBatch(findings=[])
            return ObjectionBatch.model_validate(
                {
                    "objections": [
                        {
                            "idea_id": "idea-1",
                            "claim": "A product already serves these users.",
                            "kind": "duplicate",
                            "evidence_ids": ["card-1#c0"],
                            "same_core_features": True,
                            "same_target_user": True,
                        }
                    ]
                }
            )

    async def fake_service(_name, _method, path, _body):
        if path == "/search":
            return {"evidence": [{"evidence_id": "bad", "quote": "missing URL"}]}
        return {"claims": [{"id": "objection-0", "status": "supported"}]}

    monkeypatch.setattr(ideation, "LLMClient", FakeClient)
    monkeypatch.setattr(ideation, "service", fake_service)
    result = await discover(sample(candidates=[]))
    assert result["state"] == "ready_for_validation"
    assert result["debate"][0]["accepted_objections"] == []


@pytest.mark.asyncio
async def test_public_discover_rejects_unreviewed_candidates_and_objections():
    for changes in (
        {"candidates": [], "objections": {"idea-1": [{"kind": "duplicate"}]}},
        {"objections": {"idea-1": [{"kind": "duplicate"}]}},
    ):
        with pytest.raises(HTTPException) as error:
            await discover(sample(**changes))
        assert error.value.status_code == 422


@pytest.mark.asyncio
async def test_discover_bounds_live_kb_evidence_before_model_calls(monkeypatch):
    class FakeClient:
        def __init__(self, _run_id):
            pass

        async def chat(self, messages, schema):
            if schema is CandidateBatch:
                base = sample().candidates[0].model_dump()
                return CandidateBatch.model_validate(
                    {
                        "candidates": [
                            {
                                **base,
                                "id": f"idea-{number}",
                                "title": f"Research planner {number}",
                            }
                            for number in range(5)
                        ]
                    }
                )
            assert len(messages[1]["content"]) <= 16000
            if schema is GapFindingBatch:
                return GapFindingBatch(findings=[])
            return ObjectionBatch(objections=[])

    async def fake_service(_name, _method, path, body):
        assert path == "/search"
        return {
            "evidence": [
                {
                    "evidence_id": f"product-{number}#c0",
                    "card_id": f"product-{number}",
                    "quote": "An interview scheduling product. " * 100,
                    "url": f"https://example.org/product-{number}",
                }
                for number in range(10)
            ]
        }

    monkeypatch.setattr(ideation, "LLMClient", FakeClient)
    monkeypatch.setattr(ideation, "service", fake_service)
    result = await discover(sample(candidates=[]))
    assert result["state"] == "ready_for_validation"


@pytest.mark.asyncio
async def test_discover_drops_ideator_candidates_with_unknown_citations(monkeypatch):
    class FakeClient:
        def __init__(self, _run_id):
            pass

        async def chat(self, _messages, schema):
            if schema is CandidateBatch:
                valid = sample().candidates[0].model_dump()
                invalid = {
                    **valid,
                    "id": "idea-invented",
                    "evidence_ids": ["invented#c0"],
                }
                return CandidateBatch.model_validate({"candidates": [invalid, valid]})
            if schema is GapFindingBatch:
                return GapFindingBatch(findings=[])
            return ObjectionBatch(objections=[])

    async def fake_service(_name, _method, path, _body):
        assert path == "/search"
        return {"evidence": []}

    monkeypatch.setattr(ideation, "LLMClient", FakeClient)
    monkeypatch.setattr(ideation, "service", fake_service)
    result = await discover(sample(candidates=[]))
    assert [row["id"] for row in result["results"]] == ["idea-1"]
