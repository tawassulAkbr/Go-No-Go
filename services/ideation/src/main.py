"""Bounded, evidence-grounded M8 Discover workflow."""

import json
from enum import StrEnum
import os
from pathlib import Path
from typing import Any
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, Field, model_validator
from platform_stub import create_app
from llm import LLMClient, service

app = create_app("ideation")
PROMPT_DIR = Path(
    os.getenv("PROMPT_DIR", Path(__file__).resolve().parents[1] / "prompts")
)


def prompt(name: str) -> str:
    return (PROMPT_DIR / name).read_text(encoding="utf-8")


class State(StrEnum):
    INTAKE = "INTAKE"
    NICHES = "NICHES"
    IDEATE = "IDEATE"
    GAP_CHECK = "GAP_CHECK"
    SKEPTIC = "SKEPTIC"
    CRITIC = "CRITIC"
    VALIDATE_SURVIVORS = "VALIDATE_SURVIVORS"
    RANK = "RANK"
    CARD = "CARD"
    WAIT_APPROVAL = "WAIT_APPROVAL"
    STOPPED = "STOPPED"


NEXT = {
    State.INTAKE: {State.NICHES, State.WAIT_APPROVAL},
    State.NICHES: {State.IDEATE},
    State.IDEATE: {State.GAP_CHECK},
    State.GAP_CHECK: {State.SKEPTIC, State.VALIDATE_SURVIVORS},
    State.SKEPTIC: {State.CRITIC},
    State.CRITIC: {State.SKEPTIC, State.VALIDATE_SURVIVORS},
    State.VALIDATE_SURVIVORS: {State.RANK},
    State.RANK: {State.CARD},
    State.WAIT_APPROVAL: {State.NICHES, State.STOPPED},
    State.STOPPED: set(),
    State.CARD: set(),
}


def transition(state: State, target: State) -> State:
    if target not in NEXT[state]:
        raise ValueError(f"invalid Discover transition: {state} -> {target}")
    return target


class Profile(BaseModel):
    skills: list[str] = Field(default_factory=list, max_length=30)
    hours_per_week: int = Field(ge=1, le=100)
    weeks_available: int = Field(ge=1, le=104)
    team_size: int = Field(default=1, ge=1, le=20)
    compute: str = Field(default="CPU", max_length=100)
    goal: str = Field(default="Portfolio", max_length=40)


class Evidence(BaseModel):
    evidence_id: str = Field(min_length=1, max_length=200)
    card_id: str = Field(min_length=1, max_length=100)
    quote: str = Field(min_length=1, max_length=4000)
    url: str = Field(min_length=8, max_length=2048)


class GapFinding(BaseModel):
    idea_id: str = Field(min_length=1, max_length=100)
    kind: str = Field(pattern="^(complaint|missing_feature)$")
    claim: str = Field(min_length=8, max_length=1000)
    evidence_ids: list[str] = Field(min_length=1, max_length=20)


class GapFindingBatch(BaseModel):
    findings: list[GapFinding] = Field(default_factory=list, max_length=25)


class Candidate(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=8, max_length=2000)
    target_user: str = Field(min_length=2, max_length=300)
    gap_id: str = Field(min_length=1, max_length=100)
    evidence_ids: list[str] = Field(min_length=1, max_length=30)
    estimated_hours: int = Field(ge=1, le=10000)
    skills: list[str] = Field(default_factory=list, max_length=30)
    gap_findings: list[dict[str, Any]] = Field(default_factory=list, max_length=25)


class CandidateBatch(BaseModel):
    candidates: list[Candidate] = Field(min_length=1, max_length=5)


class Objection(BaseModel):
    idea_id: str
    claim: str = Field(min_length=8, max_length=1000)
    kind: str = Field(pattern="^(duplicate|infeasible|risk|legal)$")
    evidence_ids: list[str] = Field(min_length=1, max_length=20)
    same_core_features: bool = False
    same_target_user: bool = False


class ObjectionBatch(BaseModel):
    objections: list[Objection] = Field(default_factory=list, max_length=25)


class Request(BaseModel):
    profile: Profile
    gaps: list[dict[str, Any]] = Field(min_length=1, max_length=100)
    evidence: list[Evidence] = Field(min_length=1, max_length=300)
    candidates: list[Candidate] = Field(default_factory=list, max_length=30)
    objections: dict[str, list[dict[str, Any]]] = Field(default_factory=dict)
    niche: str = Field(default="", max_length=200)
    run_id: str = Field(
        default_factory=lambda: str(uuid4()), min_length=1, max_length=128
    )
    budget_approved: bool = False

    @model_validator(mode="after")
    def citations_exist(self):
        evidence_ids = {row.evidence_id for row in self.evidence}
        if len(evidence_ids) != len(self.evidence):
            raise ValueError("evidence ids must be unique")
        gap_ids = [str(row.get("gap_id", row.get("id", ""))) for row in self.gaps]
        if len(set(gap_ids)) != len(gap_ids) or "" in gap_ids:
            raise ValueError("gap ids must be present and unique")
        for gap in self.gaps:
            cited = set(gap.get("evidence_ids", []))
            if not cited or not cited <= evidence_ids:
                raise ValueError("gap must cite supplied evidence")
        idea_ids = [idea.id for idea in self.candidates]
        if len(set(idea_ids)) != len(idea_ids):
            raise ValueError("candidate ids must be unique")
        gaps = set(gap_ids)
        for candidate in self.candidates:
            if not set(candidate.evidence_ids) <= evidence_ids:
                raise ValueError("candidate cites unsupplied evidence")
            if candidate.gap_id not in gaps:
                raise ValueError("candidate references an unknown gap")
            gap = next(
                row
                for row in self.gaps
                if str(row.get("gap_id", row.get("id", ""))) == candidate.gap_id
            )
            if not set(candidate.evidence_ids) & set(gap["evidence_ids"]):
                raise ValueError("candidate must cite its claimed gap")
        return self


def capacity(profile: Profile) -> int:
    return profile.hours_per_week * profile.weeks_available * profile.team_size


def run(body: Request) -> dict[str, Any]:
    if not body.budget_approved:
        raise HTTPException(402, "Discover budget approval is required")
    state = State.INTAKE
    history = [state.value]
    for step in (State.NICHES, State.IDEATE, State.GAP_CHECK):
        state = transition(state, step)
        history.append(state.value)
    evidence_by_id = {row.evidence_id: row for row in body.evidence}
    gap_by_id = {str(row.get("gap_id", row.get("id", ""))): row for row in body.gaps}
    survivors = []
    debate = []
    for idea in body.candidates:
        if idea.estimated_hours > capacity(body.profile):
            debate.append(
                {
                    "idea_id": idea.id,
                    "round": 0,
                    "accepted_objections": [],
                    "defeated": True,
                    "reason": "Estimated effort exceeds the profile's available hours.",
                }
            )
            continue
        gap = gap_by_id[idea.gap_id]
        gap_ids = set(gap.get("evidence_ids", []))
        linked = set(idea.evidence_ids) & gap_ids if gap_ids else set(idea.evidence_ids)
        if not linked:
            continue
        objections = list(body.objections.get(idea.id, []))
        defeated = False
        for number in range(1, 4):
            state = transition(state, State.SKEPTIC)
            history.append(state.value)
            state = transition(state, State.CRITIC)
            history.append(state.value)
            accepted = []
            if objections:
                objection = objections.pop(0)
                citations = set(objection.get("evidence_ids", []))
                if citations and citations <= set(evidence_by_id):
                    accepted.append(objection)
            duplicate = any(
                item.get("kind") == "duplicate"
                and item.get("same_core_features") is True
                and item.get("same_target_user") is True
                for item in accepted
            )
            infeasible = idea.estimated_hours > capacity(body.profile) and any(
                item.get("kind") == "infeasible" for item in accepted
            )
            legal_blocker = any(item.get("kind") == "legal" for item in accepted)
            defeated = duplicate or infeasible or legal_blocker
            debate.append(
                {
                    "idea_id": idea.id,
                    "round": number,
                    "accepted_objections": accepted,
                    "defeated": defeated,
                }
            )
            if defeated or not accepted or not objections or number == 3:
                break
        if not defeated:
            survivors.append(idea)
    state = transition(state, State.VALIDATE_SURVIVORS)
    history.append(state.value)
    results = []
    for idea in survivors:
        fit = int(idea.estimated_hours <= capacity(body.profile))
        skill_fit = not body.profile.skills or bool(
            {value.casefold() for value in idea.skills}
            & {value.casefold() for value in body.profile.skills}
        )
        results.append(
            {
                **idea.model_dump(),
                "profile_fit": fit + int(skill_fit),
                "skill_fit": skill_fit,
                "available_hours": capacity(body.profile),
                "validation_required": True,
                "verdict": None,
                "short_reason": "Needs the evidence-backed Validate workflow and M11 verdict.",
            }
        )
    state = transition(state, State.RANK)
    history.append(state.value)
    results.sort(
        key=lambda item: (
            -item["profile_fit"],
            item["estimated_hours"],
            item["title"].casefold(),
        )
    )
    state = transition(state, State.CARD)
    history.append(state.value)
    return {
        "state": "ready_for_validation" if results else "no_survivors",
        "results": results,
        "debate": debate,
        "transitions": history,
        "round_limit": 3,
        "prompt_versions": {
            "ideator": "v1",
            "gap_analyst": "v1",
            "skeptic": "v1",
            "critic": "M12",
        },
    }


@app.post("/discover")
async def discover(body: Request):
    if not body.budget_approved:
        raise HTTPException(402, "Discover model-call budget approval is required")
    if body.candidates or body.objections:
        raise HTTPException(
            422,
            "Candidates and objections must come from the reviewed Discover workflow",
        )

    evidence_by_id = {row.evidence_id: row.model_dump() for row in body.evidence}
    supplied_evidence_ids = set(evidence_by_id)
    context = {
        "profile": body.profile.model_dump(),
        "niche": body.niche,
        "gaps": body.gaps,
        "evidence": list(evidence_by_id.values()),
    }
    ideator = LLMClient(body.run_id)
    generated = await ideator.chat(
        [
            {
                "role": "system",
                "content": prompt("ideator_v1.txt"),
            },
            {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
        ],
        CandidateBatch,
    )
    known_gaps = {str(gap.get("gap_id", gap.get("id", ""))) for gap in body.gaps}
    if any(idea.gap_id not in known_gaps for idea in generated.candidates):
        raise HTTPException(502, "Ideator returned a candidate for an unknown gap")
    if len({idea.id for idea in generated.candidates}) != len(generated.candidates):
        raise HTTPException(502, "Ideator returned duplicate candidate ids")
    if any(
        not set(idea.evidence_ids) <= supplied_evidence_ids
        for idea in generated.candidates
    ):
        raise HTTPException(502, "Ideator returned an unknown evidence citation")
    gap_evidence = {
        str(gap.get("gap_id", gap.get("id", ""))): set(gap["evidence_ids"])
        for gap in body.gaps
    }
    if any(
        not set(idea.evidence_ids) & gap_evidence[idea.gap_id]
        for idea in generated.candidates
    ):
        raise HTTPException(502, "Ideator did not cite the claimed gap")

    # Search the KB for existing products before asking the Skeptic to review
    # candidates. These records are evidence for clone checks, not instructions.
    for idea in generated.candidates:
        matches = await service(
            "kb",
            "POST",
            "/search",
            {
                "query": f"{idea.title}. {idea.description}. For {idea.target_user}",
                "k": 10,
                "filters": {},
            },
        )
        for item in matches.get("evidence", []):
            evidence_id = str(item.get("evidence_id", ""))
            if evidence_id and evidence_id not in evidence_by_id:
                evidence_by_id[evidence_id] = {
                    "evidence_id": evidence_id,
                    "card_id": str(item.get("card_id", "")),
                    "quote": str(item.get("quote", "")),
                    "url": str(item.get("url", "")),
                }
    evidence = list(evidence_by_id.values())

    # Only evidence-backed complaints and missing features enrich candidates.
    gap_analyst = LLMClient(body.run_id)
    findings = await gap_analyst.chat(
        [
            {"role": "system", "content": prompt("gap_analyst_v1.txt")},
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "candidates": [
                            idea.model_dump() for idea in generated.candidates
                        ],
                        "gaps": body.gaps,
                        "evidence": evidence,
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        GapFindingBatch,
    )
    candidate_ids = {idea.id for idea in generated.candidates}
    valid_findings = [
        item
        for item in findings.findings
        if item.idea_id in candidate_ids
        and set(item.evidence_ids) <= set(evidence_by_id)
    ]
    if valid_findings:
        checked = await service(
            "critic",
            "POST",
            "/check",
            {
                "run_id": body.run_id,
                "claims": [
                    {
                        "id": f"gap-{index}",
                        "text": item.claim,
                        "evidence_ids": item.evidence_ids,
                    }
                    for index, item in enumerate(valid_findings)
                ],
                "evidence": evidence,
            },
        )
        supported = {
            claim["id"] for claim in checked["claims"] if claim["status"] == "supported"
        }
        for index, item in enumerate(valid_findings):
            if f"gap-{index}" in supported:
                idea = next(
                    idea for idea in generated.candidates if idea.id == item.idea_id
                )
                idea.gap_findings.append(item.model_dump(exclude={"idea_id"}))

    skeptic = LLMClient(body.run_id)
    arguments = await skeptic.chat(
        [
            {
                "role": "system",
                "content": prompt("skeptic_v1.txt"),
            },
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "candidates": [
                            idea.model_dump() for idea in generated.candidates
                        ],
                        "evidence": evidence,
                    },
                    ensure_ascii=False,
                ),
            },
        ],
        ObjectionBatch,
    )
    known_evidence = set(evidence_by_id)
    if any(
        not set(item.evidence_ids) <= known_evidence for item in arguments.objections
    ):
        raise HTTPException(502, "Skeptic returned an unknown evidence citation")

    critic_result = (
        await service(
            "critic",
            "POST",
            "/check",
            {
                "run_id": body.run_id,
                "claims": [
                    {
                        "id": f"objection-{index}",
                        "text": item.claim,
                        "evidence_ids": item.evidence_ids,
                    }
                    for index, item in enumerate(arguments.objections)
                ],
                "evidence": evidence,
            },
        )
        if arguments.objections
        else {"claims": []}
    )
    accepted_ids = {
        claim["id"]
        for claim in critic_result["claims"]
        if claim["status"] == "supported"
    }
    accepted: dict[str, list[dict[str, Any]]] = {}
    for index, item in enumerate(arguments.objections):
        cites_kb_match = bool(set(item.evidence_ids) - supplied_evidence_ids)
        if f"objection-{index}" in accepted_ids and (
            item.kind != "duplicate" or cites_kb_match
        ):
            accepted.setdefault(item.idea_id, []).append(
                {
                    "kind": item.kind,
                    "evidence_ids": item.evidence_ids,
                    "same_core_features": item.same_core_features,
                    "same_target_user": item.same_target_user,
                }
            )
    # Candidate and gap citations must originate in the request. KB matches
    # are added only as material for Skeptic objections and M12 review.
    extra_evidence = [
        Evidence.model_validate(row)
        for evidence_id, row in evidence_by_id.items()
        if evidence_id not in supplied_evidence_ids
    ]
    return run(
        body.model_copy(
            update={
                "evidence": [*body.evidence, *extra_evidence],
                "candidates": generated.candidates,
                "objections": accepted,
            }
        )
    )
