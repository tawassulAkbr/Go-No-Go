import pytest
from fastapi import HTTPException

from services.ideation.src.main import (
    State,
    run,
    transition,
)
from services.ideation.tests.helpers import sample


def test_discover_has_explicit_legal_transition_table():
    assert transition(State.INTAKE, State.NICHES) is State.NICHES
    with pytest.raises(ValueError, match="invalid Discover transition"):
        transition(State.INTAKE, State.CARD)


def test_every_transition_table_edge_is_valid_and_every_other_edge_is_rejected():
    from services.ideation.src.main import NEXT

    for source, targets in NEXT.items():
        for target in targets:
            assert transition(source, target) is target
        for target in set(State) - targets:
            with pytest.raises(ValueError, match="invalid Discover transition"):
                transition(source, target)


def test_discover_requires_budget_approval():
    request = sample(budget_approved=False)
    with pytest.raises(HTTPException) as error:
        run(request)
    assert error.value.status_code == 402


def test_discover_returns_cited_candidate_and_caps_debate_at_three():
    req = sample(
        objections={
            "idea-1": [
                {"kind": "risk", "evidence_ids": ["card-1#c0"]},
                {"kind": "risk", "evidence_ids": ["card-1#c0"]},
                {"kind": "risk", "evidence_ids": ["card-1#c0"]},
                {"kind": "risk", "evidence_ids": ["card-1#c0"]},
            ]
        }
    )
    result = run(req)
    assert result["state"] == "ready_for_validation"
    assert result["round_limit"] == 3
    assert len(result["debate"]) == 3
    assert result["results"][0]["evidence_ids"] == ["card-1#c0"]
    assert result["results"][0]["verdict"] is None


def test_evidence_backed_duplicate_drops_idea():
    req = sample(
        objections={
            "idea-1": [
                {
                    "kind": "duplicate",
                    "same_core_features": True,
                    "same_target_user": True,
                    "evidence_ids": ["card-1#c0"],
                }
            ]
        }
    )
    result = run(req)
    assert result["state"] == "no_survivors"
    assert result["debate"][0]["defeated"] is True


def test_reviewed_legal_blocker_drops_idea():
    req = sample(
        objections={
            "idea-1": [
                {
                    "kind": "legal",
                    "evidence_ids": ["card-1#c0"],
                }
            ]
        }
    )
    result = run(req)
    assert result["state"] == "no_survivors"
    assert result["debate"][0]["defeated"] is True


def test_unsupported_duplicate_claim_cannot_defeat_idea():
    req = sample(
        objections={
            "idea-1": [
                {
                    "kind": "duplicate",
                    "same_core_features": True,
                    "same_target_user": True,
                    "evidence_ids": ["invented"],
                }
            ]
        }
    )
    assert run(req)["state"] == "ready_for_validation"


def test_unknown_gap_or_evidence_is_rejected():
    with pytest.raises(ValueError, match="unknown gap"):
        sample(
            candidates=[
                {
                    "id": "idea-1",
                    "title": "Research Interview Planner",
                    "description": "Help student researchers schedule interviews.",
                    "target_user": "Student researchers",
                    "gap_id": "unknown",
                    "evidence_ids": ["card-1#c0"],
                    "estimated_hours": 20,
                }
            ]
        )


def test_gap_must_cite_real_evidence():
    with pytest.raises(ValueError, match="gap must cite supplied evidence"):
        sample(gaps=[{"gap_id": "gap-1", "evidence_ids": ["invented"]}])


def test_duplicate_evidence_id_is_rejected():
    row = sample().evidence[0].model_dump()
    with pytest.raises(ValueError, match="evidence ids must be unique"):
        sample(evidence=[row, row])


def test_candidate_must_cite_its_own_gap():
    candidate = sample().candidates[0].model_dump()
    candidate["evidence_ids"] = ["card-2#c0"]
    with pytest.raises(ValueError, match="candidate must cite its claimed gap"):
        sample(
            evidence=[
                *sample().model_dump()["evidence"],
                {
                    "evidence_id": "card-2#c0",
                    "card_id": "card-2",
                    "quote": "Another source",
                    "url": "https://example.org/card-2",
                },
            ],
            candidates=[candidate],
        )


def test_debate_stops_after_round_without_a_new_objection():
    req = sample(
        objections={
            "idea-1": [
                {
                    "kind": "risk",
                    "evidence_ids": ["card-1#c0"],
                }
            ]
        }
    )
    result = run(req)
    assert len(result["debate"]) == 1
    assert result["debate"][0]["accepted_objections"]


def test_idea_over_profile_hours_is_dropped_with_reason():
    req = sample(
        candidates=[
            {
                "id": "idea-1",
                "title": "Research Interview Planner",
                "description": "Help student researchers schedule interviews.",
                "target_user": "Student researchers",
                "gap_id": "gap-1",
                "evidence_ids": ["card-1#c0"],
                "estimated_hours": 41,
                "skills": ["python"],
            }
        ]
    )
    result = run(req)
    assert result["state"] == "no_survivors"
    assert "available hours" in result["debate"][0]["reason"]
