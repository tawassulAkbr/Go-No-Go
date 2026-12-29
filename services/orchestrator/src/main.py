"""Durable Validate workflow. M11 owns the verdict and stability calculation."""

import asyncio
import json
import os
import re
from datetime import datetime, timezone
from enum import StrEnum
from tenacity import (
    AsyncRetrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)
from pathlib import Path
from uuid import uuid4
from typing import Literal
import httpx
from fastapi import HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from platform_stub import create_app
from tracing import trace_step
from llm import service, upstream_errors, suspicious, fingerprint
from llm.scoring import DIMENSIONS

app = create_app("orchestrator")
upstream_errors(app)
redis = Redis.from_url(
    os.getenv("REDIS_URL", "redis://redis:6379"), decode_responses=True
)
LIMITS = json.loads(
    (Path(os.getenv("CONFIG_DIR", "config")) / "budgets.yaml").read_text()
)


class State(StrEnum):
    INTAKE = "INTAKE"
    CLARIFY = "CLARIFY"
    WAIT_USER = "WAIT_USER"
    EVIDENCE = "EVIDENCE"
    SCORING = "SCORING"
    FEATURES = "FEATURES"
    VERDICT = "VERDICT"
    CHALLENGE = "CHALLENGE"
    STABILITY = "STABILITY"
    CARD = "CARD"
    WAIT_APPROVAL = "WAIT_APPROVAL"
    STOPPED = "STOPPED"


S = State
NEXT = {
    S.INTAKE: {S.CLARIFY, S.EVIDENCE},
    S.CLARIFY: {S.WAIT_USER},
    S.WAIT_USER: {S.EVIDENCE},
    S.EVIDENCE: {S.SCORING},
    S.SCORING: {S.FEATURES},
    S.FEATURES: {S.VERDICT},
    S.VERDICT: {S.CHALLENGE},
    S.CHALLENGE: {S.STABILITY},
    S.STABILITY: {S.CARD},
}
ACTIVE = {
    S.INTAKE,
    S.EVIDENCE,
    S.SCORING,
    S.FEATURES,
    S.VERDICT,
    S.CHALLENGE,
    S.STABILITY,
}
NEXT[S.WAIT_APPROVAL] = ACTIVE | {S.STOPPED}
for state in ACTIVE:
    NEXT[state].add(S.WAIT_APPROVAL)


def move(s, target):
    if target not in NEXT.get(s["phase"], set()):
        raise ValueError("Invalid workflow transition")
    s["phase"] = target


async def event(s, name, data):
    with trace_step(
        s["run_id"],
        "orchestrator",
        name,
        input={"event": name},
        output={"data": data, "budget": s.get("budget", {})},
    ):
        key = f"run:{s['run_id']}:events"
        await redis.xadd(key, {"event": name, "data": json.dumps(data)}, maxlen=1000)
        await redis.expire(key, 86400)


async def persist(s):
    s["state"] = {
        S.WAIT_USER: "needs_answer",
        S.WAIT_APPROVAL: "needs_approval",
        S.CARD: "done",
        S.STOPPED: "budget_exceeded" if s.get("stop_reason") else "declined",
    }.get(s["phase"], "running")
    await service(
        "profile",
        "PUT",
        "/runs/" + s["run_id"],
        {
            "user_id": s["user_id"],
            "idea_id": s["idea_id"],
            "mode": "validate",
            "state": s["state"],
            "state_json": s,
            "budget_json": s["budget"],
        },
    )
    await redis.setex(f"run:{s['run_id']}:state", 86400, json.dumps(s))


def abstain(d, reason):
    return dict(
        dimension=d,
        score=0,
        confidence=0,
        evidence_ids=[],
        features={},
        reason=reason,
        rubric_version=os.getenv("RUBRIC_VERSION", "v1"),
        model="abstention",
        abstained=True,
    )


def scoring_evidence(s, group):
    """Keep a small, source-diverse prompt while preserving retrieval order."""
    limit = max(1, min(8, int(os.getenv("SCORER_EVIDENCE_LIMIT", "4"))))
    by_id = {row["evidence_id"]: row for row in s["results"]}
    ranked = [
        by_id[eid] for eid in s.get("group_ids", {}).get(group, []) if eid in by_id
    ]
    selected = []
    seen_sources = set()
    for row in ranked:
        if row["source"] not in seen_sources:
            selected.append(row)
            seen_sources.add(row["source"])
            if len(selected) == limit:
                return selected
    selected_ids = {row["evidence_id"] for row in selected}
    for row in ranked:
        if row["evidence_id"] not in selected_ids:
            selected.append(row)
            if len(selected) == limit:
                break
    return selected


async def record_cache(s, scope, group, status):
    # Keep the latest lookup for each step. Stream replay must not inflate totals.
    s.setdefault("cache_checks", {})[f"{scope}.{group}"] = status
    data = {"scope": scope, "group": group, "status": status}
    if scope == "score":
        data["profile_version"] = s["profile"]["version"]
    await event(s, f"cache_{status}", data)


async def group_score(s, g):
    profile = s["profile"]
    payload = dict(
        group=g,
        run_id=s["run_id"],
        idea=s["idea"],
        evidence=scoring_evidence(s, g),
        rubric_version=os.getenv("RUBRIC_VERSION", "v1"),
        profile=profile if g == "feasibility" else {},
        effort=s.get("effort") if g == "feasibility" else None,
    )
    key = fingerprint(
        [
            {k: v for k, v in payload.items() if k != "run_id"},
            os.getenv("RUBRIC_VERSION", "v1"),
            s.get("kb_version"),
        ]
    )
    saved = s["steps"].get(g)
    if saved and saved["hash"] == key:
        await record_cache(s, "score", g, "hit")
        return
    await record_cache(s, "score", g, "miss")
    if s["results"]:

        def retryable(exc):
            return isinstance(exc, (httpx.HTTPError, TimeoutError)) and not (
                isinstance(exc, httpx.HTTPStatusError)
                and exc.response.status_code == 402
            )

        out = None
        scoring_unavailable = False
        try:
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(2),
                wait=wait_exponential(multiplier=0.25),
                retry=retry_if_exception(retryable),
                reraise=True,
            ):
                with attempt:
                    try:
                        out = await asyncio.wait_for(
                            service(
                                "validators",
                                "POST",
                                "/score",
                                {
                                    **payload,
                                    "attempt": attempt.retry_state.attempt_number - 1,
                                },
                            ),
                            timeout=600,
                        )
                    except (httpx.HTTPError, TimeoutError) as exc:
                        await event(
                            s,
                            "scorer_failure",
                            {
                                "group": g,
                                "attempt": attempt.retry_state.attempt_number,
                                "error": type(exc).__name__,
                            },
                        )
                        raise
        except (httpx.HTTPError, TimeoutError) as exc:
            if not retryable(exc):
                raise
            scoring_unavailable = True
    else:
        out = None
        scoring_unavailable = False
    s["steps"][g] = {
        "hash": key,
        "output": out
        or {
            "scores": [
                abstain(
                    d,
                    "Scoring service unavailable; no validated evidence-backed score"
                    if scoring_unavailable
                    else "No validated evidence-backed score",
                )
                for d in DIMENSIONS[g]
            ],
            "gates": {},
        },
    }


async def search(s):
    # A reranker can rank every candidate even when the corpus has no match.
    # Require two idea-specific terms before promoting a card into score evidence.
    generic = {
        "about",
        "allows",
        "build",
        "create",
        "helps",
        "ideas",
        "need",
        "people",
        "project",
        "students",
        "system",
        "their",
        "there",
        "tools",
        "university",
        "users",
        "with",
        "would",
    }
    idea_terms = {
        term
        for term in re.findall(r"[a-z0-9]+", s["idea"].casefold())
        if (len(term) >= 4 or term in {"ai", "hr", "ml", "api", "iot", "sql"}) and term not in generic
    }

    def relevant(row):
        quote_terms = set(re.findall(r"[a-z0-9]+", row["quote"].casefold()))
        return bool(idea_terms) and len(idea_terms & quote_terms) >= min(2, len(idea_terms))

    async def retrieve(query):
        return await service("kb", "POST", "/search", {"query": query[:500], "k": 8})

    queries = {
        "demand": "user complaints and demand",
        "competition": "existing products with similar core features",
        "risk": "privacy, legal and platform dependencies",
    }
    base = await retrieve(s["idea"])
    groups = await asyncio.gather(
        *(retrieve(f"{hint}: {s['idea']}") for hint in queries.values()),
        return_exceptions=True,
    )
    all_rows = {}
    s["group_ids"] = {}
    for group, response in [("feasibility", base), *zip(queries, groups)]:
        if not isinstance(response, Exception):
            status = response.get("cache_status")
            if status is None and isinstance(response.get("cache_hit"), bool):
                status = "hit" if response["cache_hit"] else "miss"
            if status in ("hit", "miss", "bypass"):
                await record_cache(s, "evidence", group, status)
        rows = (
            base["evidence"]
            if isinstance(response, Exception)
            else response["evidence"]
        )
        safe = [e for e in rows if not suspicious(e["quote"])]
        usable = [e for e in safe if relevant(e)]
        if len(rows) > len(safe):
            await event(
                s,
                "blocked_injection",
                {"count": len(rows) - len(safe), "group": group},
            )
        s["group_ids"][group] = [e["evidence_id"] for e in usable]
        all_rows.update({e["evidence_id"]: e for e in usable})
    s["results"] = list(all_rows.values())
    s["kb_version"] = base["kb_version"]


async def usage(s):
    rid = s["run_id"]
    pages, tokens, cost = await redis.mget(
        "pages:" + rid, "llm-budget:" + rid, "cost-micro:" + rid
    )
    s["budget"].update(
        pages=int(pages or 0), tokens=int(tokens or 0), cost_usd=int(cost or 0) / 1e6
    )


async def wait_approval(s):
    await usage(s)
    s["resume"] = s["phase"]
    move(s, S.WAIT_APPROVAL)
    s["estimated_usd"] = LIMITS["cost_micro_per_run"] / 1e6
    reason = f"Extend run allowance by up to USD {s['estimated_usd']:.2f}"
    row = await service(
        "critic", "POST", "/approval", {"run_id": s["run_id"], "reason": reason}
    )
    s["approval_id"] = row["id"]
    await persist(s)
    await event(
        s,
        "needs_approval",
        {
            "reason": reason,
            "estimated_usd": s["estimated_usd"],
            "approval_id": row["id"],
            "validation": True,
        },
    )


async def advance(s):
    try:
        return await advance_steps(s)
    except (httpx.HTTPError, TimeoutError):
        # Preserve the last checkpoint. Never return a provisional verdict as final.
        s.pop("verdict", None)
        s["interrupted"] = True
        await persist(s)
        await event(s, "interrupted", {"workflow": "validate"})
        return s


async def advance_steps(s):
    s.pop("interrupted", None)
    while s["phase"] in ACTIVE:
        p = s["phase"]
        if s["budget"]["steps"] >= LIMITS["steps_per_run"] * s["allowance"]:
            await wait_approval(s)
            break
        daily_key = (
            f"budget-day:steps_per_day:{datetime.now(timezone.utc).date().isoformat()}"
        )
        reserved = await redis.eval(
            "local n=tonumber(redis.call('GET',KEYS[1]) or '0'); "
            "if n+1>tonumber(ARGV[1]) then return 0 end; "
            "redis.call('INCR',KEYS[1]); redis.call('EXPIRE',KEYS[1],172800); return 1",
            1,
            daily_key,
            LIMITS.get("steps_per_day", LIMITS["steps_per_run"] * 25),
        )
        if not reserved:
            await event(
                s,
                "stopped_at_budget",
                {"scope": "daily", "limit": LIMITS.get("steps_per_day")},
            )
            s["phase"] = S.STOPPED
            s["stop_reason"] = "daily_step_budget_exceeded"
            s.pop("verdict", None)
            await persist(s)
            await event(s, "done", {"workflow": "validate", "state": s["state"]})
            break
        s["budget"]["steps"] += 1
        s.setdefault("input_hashes", {})[p] = fingerprint(
            [
                s["idea"],
                s.get("kb_version"),
                s["profile"]["version"],
                s.get("effort"),
                s.get("evaluation")
                if p in (S.VERDICT, S.CHALLENGE, S.STABILITY)
                else None,
            ]
        )
        await event(s, "agent_started", {"agent": p})
        try:
            if p == S.INTAKE:
                available = (
                    s["profile"]["hours_per_week"]
                    * s["profile"]["weeks_available"]
                    * s["profile"]["team_size"]
                )
                if 24 <= available < 84 and not s.get("effort"):
                    move(s, S.CLARIFY)
                    s["question"] = (
                        f"You have {available} team hours. How many hours do you expect the first version to take?"
                    )
                    move(s, S.WAIT_USER)
                    await persist(s)
                    await event(s, "needs_answer", {"question": s["question"]})
                    break
                move(s, S.EVIDENCE)
            elif p == S.EVIDENCE:
                try:
                    await search(s)
                    if (
                        len({e["card_id"] for e in s["results"]}) < 3
                        or len({e["source"] for e in s["results"]}) < 2
                    ):
                        collected = await service(
                            "scouts",
                            "POST",
                            "/scout",
                            {
                                "run_id": s["run_id"],
                                "source": "hn",
                                "query": s["idea"][:200],
                                "limit": 10,
                            },
                        )
                        # Scouts queue raw items. They become searchable only after ingestion.
                        if collected.get("collected"):
                            s["collection_pending"] = True
                            await event(s, "collection_pending", {"collected": collected["collected"]})
                except httpx.HTTPError as exc:
                    if (
                        isinstance(exc, httpx.HTTPStatusError)
                        and exc.response.status_code == 402
                    ):
                        raise
                    await event(
                        s, "tool_failure", {"phase": p, "error": type(exc).__name__}
                    )
                move(s, S.SCORING)
            elif p == S.SCORING:
                groups = s.get("recompute_groups", list(DIMENSIONS))
                errors = await asyncio.gather(
                    *(group_score(s, g) for g in groups), return_exceptions=True
                )
                for error in errors:
                    if isinstance(error, BaseException):
                        raise error
                s.pop("recompute_groups", None)
                move(s, S.FEATURES)
            elif p == S.FEATURES:
                scores = []
                gates = {"estimated_build_hours": s.get("effort") or 24}
                for entry in s["steps"].values():
                    scores.extend(entry["output"]["scores"])
                    gates.update(entry["output"]["gates"])
                profile = {k: v for k, v in s["profile"].items() if k != "version"}
                s["evaluation"] = dict(
                    idea_id=s["idea_id"],
                    run_id=s["run_id"],
                    version=s["version"],
                    profile=profile,
                    scores=scores,
                    independent_sources=len({e["card_id"] for e in s["results"]}),
                    platforms=len({e["source"] for e in s["results"]}),
                    **gates,
                )
                move(s, S.VERDICT)
            elif p == S.VERDICT:
                await service("verdict", "POST", "/verdict", s["evaluation"])
                move(s, S.CHALLENGE)
            elif p == S.CHALLENGE:
                scores = s["evaluation"]["scores"]
                claims = [
                    {
                        "id": r["dimension"],
                        "text": r["reason"],
                        "evidence_ids": r["evidence_ids"],
                    }
                    for r in scores
                    if not r["abstained"]
                ]
                cached = s.setdefault("judgments", {})

                def claim_key(c):
                    return fingerprint(
                        [
                            c,
                            s.get("kb_version"),
                            [
                                e["quote"]
                                for e in s["results"]
                                if e["evidence_id"] in c["evidence_ids"]
                            ],
                        ]
                    )

                pending = [c for c in claims if claim_key(c) not in cached]
                if claims:
                    try:
                        if pending:
                            checked = await service(
                                "critic",
                                "POST",
                                "/check",
                                {
                                    "run_id": s["run_id"],
                                    "claims": pending,
                                    "evidence": s["results"],
                                },
                            )
                            statuses = {c["id"]: c["status"] for c in checked["claims"]}
                            cached.update(
                                {
                                    claim_key(c): statuses.get(c["id"], "not_supported")
                                    for c in pending
                                }
                            )
                        supported = {
                            c["id"]
                            for c in claims
                            if cached.get(claim_key(c)) == "supported"
                        }
                    except httpx.HTTPError as exc:
                        if (
                            isinstance(exc, httpx.HTTPStatusError)
                            and exc.response.status_code == 402
                        ):
                            raise
                        supported = set()
                    s["evaluation"]["scores"] = [
                        r
                        if r["abstained"] or r["dimension"] in supported
                        else abstain(
                            r["dimension"], "Critic could not verify the claim"
                        )
                        for r in scores
                    ]
                    if "competition" not in supported:
                        s["evaluation"].pop("duplicate_product", None)
                await event(
                    s,
                    "critic_review",
                    {
                        "claims_checked": len(claims),
                        "claims_supported": sum(
                            not score["abstained"]
                            for score in s["evaluation"]["scores"]
                        ),
                    },
                )
                move(s, S.STABILITY)
            elif p == S.STABILITY:
                s["verdict"] = await service(
                    "verdict", "POST", "/verdict", s["evaluation"]
                )
                await service("profile", "POST", "/verdicts", s["verdict"])
                move(s, S.CARD)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 402:
                raise
            await wait_approval(s)
            break
        await usage(s)
        await persist(s)
        await event(s, "cost_update", s["budget"])
        if s["phase"] == S.CARD:
            await event(
                s,
                "done",
                {
                    "verdict": s["verdict"]["verdict"],
                    "idea_id": s["idea_id"],
                    "workflow": "validate",
                },
            )
    return s


class Start(BaseModel):
    user_id: str
    idea: str = Field(min_length=2, max_length=2000)
    audience: str = ""
    stream: bool = False
    goal: Literal["portfolio", "startup", "course_project"] | None = None
    estimated_hours: int | None = Field(None, gt=0, le=10000)


@app.post("/validate")
async def validate(body: Start, background: BackgroundTasks):
    idea = (body.idea + " " + body.audience).strip()
    if not (await service("critic", "POST", "/input", {"text": idea}))["allowed"]:
        raise HTTPException(422, "Input contains model-directed instructions")
    rid = str(uuid4())
    profile = await service("profile", "GET", f"/users/{body.user_id}/profile")
    if body.goal:
        profile = {**profile, "goal": body.goal}
    stored = await service(
        "profile",
        "POST",
        f"/users/{body.user_id}/ideas",
        {"name": body.idea[:120], "description": idea, "run_id": rid},
    )
    s = dict(
        run_id=rid,
        user_id=body.user_id,
        mode="validate",
        idea=idea,
        idea_id=stored["idea_id"],
        version=stored["version"],
        phase=S.INTAKE,
        effort=body.estimated_hours,
        profile=profile,
        steps={},
        cache_checks={},
        results=[],
        budget={"steps": 0},
        allowance=1,
    )
    await persist(s)
    if body.stream and background is not None:
        background.add_task(advance, s.copy())
        return s
    return await advance(s)


class Resume(BaseModel):
    user_id: str
    answer: str = ""
    decision: bool | None = None
    scenario_id: str | None = None


def recompute_group(answer: str) -> tuple[str, float | None]:
    dimension = re.fullmatch(
        r"Raise (demand_pain|competition|differentiation|feasibility|risk|learning) by \+([0-9]+(?:\.[0-9]+)?) to ([0-9]+(?:\.[0-9]+)?)",
        answer.strip(),
    )
    if dimension:
        group = next(
            name
            for name, outputs in DIMENSIONS.items()
            if dimension.group(1) in outputs
        )
        return group, None
    effort = re.fullmatch(r"Reduce estimated effort by ([0-9]+(?:\.[0-9]+)?) hours", answer.strip())
    if effort:
        return "feasibility", float(effort.group(1))
    raise HTTPException(
        422, "Only an exact verdict-engine what-if proposal can be applied"
    )


@app.post("/runs/{rid}/{action}")
async def resume(rid: str, action: str, body: Resume):
    async with redis.lock("workflow:" + rid, timeout=900, blocking_timeout=2):
        row = await service("profile", "GET", "/runs/" + rid)
        if row["user_id"] != body.user_id or row["mode"] != "validate":
            raise HTTPException(404, "Run unavailable")
        s = row["state_json"]
        if action == "continue" and s["phase"] in ACTIVE:
            pass
        elif action == "answer" and s["phase"] == S.WAIT_USER:
            import re

            match = re.fullmatch(
                r"\s*(\d{1,5})(?:\s*(?:hours?|hrs?))?\s*", body.answer, re.I
            )
            if match and int(match[1]) > 0:
                s["effort"] = int(match[1])
            move(s, S.EVIDENCE)
        elif action in ("approve", "decline") and s["phase"] == S.WAIT_APPROVAL:
            yes = action == "approve" and body.decision is not False
            await service(
                "profile", "PUT", "/approvals/" + s["approval_id"], {"decision": yes}
            )
            move(s, s["resume"] if yes else S.STOPPED)
            if yes:
                s["allowance"] += 1
                await redis.setex("budget-allowance:" + rid, 86400, s["allowance"])
            else:
                s.pop("verdict", None)
                await persist(s)
                await event(s, "done", {"approval": "declined", "workflow": "validate"})
                return s
        elif action == "recompute" and s["phase"] == S.CARD:
            if not body.answer.strip():
                # A read or retry without an explicit change must preserve the snapshot.
                return s
            group, reduction = recompute_group(body.answer)
            if not (await service("critic", "POST", "/input", {"text": body.answer}))["allowed"]:
                raise HTTPException(422, "Unsafe proposed change")
            if reduction is None:
                s["idea"] = (s["idea"] + " " + body.answer).strip()
            else:
                previous = s["evaluation"]["estimated_build_hours"]
                s["effort"] = max(1, previous - reduction)
            for key in ("verdict", "evaluation", "approval_id", "resume", "estimated_usd", "question"):
                s.pop(key, None)
            s.update(run_id=body.scenario_id or str(uuid4()), source_run_id=rid,
                     phase=S.SCORING, state="running", budget={"steps": 0},
                     allowance=1, recompute_groups=[group], cache_checks={})
            reserved = await service("profile", "POST",
                f"/users/{body.user_id}/ideas/{s['idea_id']}/scenarios", s)
            s = reserved["run"]
            if not reserved["created"]:
                return s
        else:
            raise HTTPException(409, "Action is unavailable in this state")
        await persist(s)
        return await advance(s)
