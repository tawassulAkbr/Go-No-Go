"""Public API gateway for the student-facing application.

The gateway owns browser authentication, rate limiting and run event streams.
It is the only public API entry point. Domain-specific services remain internal.
"""

import asyncio
import base64
import gzip
import hashlib
import hmac
import json
import os
import re
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal, cast
from uuid import uuid4

import httpx
import redis
from contracts import Profile
from contracts.common import Dimension
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from tracing import instrument_fastapi

PROFILE_URL = os.getenv("PROFILE_URL", "http://profile:8000").rstrip("/")
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://orchestrator:8000").rstrip("/")
VERDICT_URL = os.getenv("VERDICT_URL", "http://verdict:8000").rstrip("/")
IDEATION_URL = os.getenv("IDEATION_URL", "http://ideation:8000").rstrip("/")
ANALYST_URL = os.getenv("ANALYST_URL", "http://analyst:8000").rstrip("/")
KB_URL = os.getenv("KB_URL", "http://kb:8000").rstrip("/")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379")
JWT_SECRET = os.getenv("JWT_SECRET", "development-only-change-me")
JWT_TTL_SECONDS = int(os.getenv("JWT_TTL_SECONDS", "3600"))


def snapshot_path(module_file: Path, configured: str | None) -> Path:
    if configured:
        return Path(configured)
    return module_file.resolve().parents[3] / "data/snapshot/cards.jsonl.gz"


SNAPSHOT_PATH = snapshot_path(Path(__file__), os.getenv("SNAPSHOT_PATH"))

REQUESTS = Counter(
    "gateway_requests_total",
    "Requests handled by the gateway",
    ["method", "path", "status"],
)
RUNS = Counter("gateway_runs_total", "Student runs started by mode", ["mode"])


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Credentials(StrictModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=256)
    name: str | None = Field(default=None, min_length=2, max_length=80)
    skills: list[str] = Field(default_factory=list, max_length=12)
    interests: list[str] = Field(default_factory=list, max_length=12)


class TokenResponse(StrictModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: dict[str, str]


class DiscoverRequest(StrictModel):
    niche: str = Field(default="", max_length=200)
    limit: int = Field(default=12, ge=1, le=50)
    deep_search: bool = False


class DiscoverIdeasRequest(StrictModel):
    niche: str = Field(min_length=2, max_length=200)
    approve_budget: bool = False


class ValidateRequest(StrictModel):
    goal: Literal["portfolio", "startup", "course_project"] | None = None
    idea: str = Field(min_length=8, max_length=2000)
    audience: str | None = Field(default=None, max_length=300)

    @field_validator("idea")
    @classmethod
    def nonblank_idea(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("idea cannot be blank")
        return value.strip()


class AnswerRequest(StrictModel):
    answer: str = Field(min_length=1, max_length=1000)


class ApprovalRequest(StrictModel):
    decision: bool


class ChallengeRequest(StrictModel):
    dimension: Dimension
    claim: str = Field(min_length=8, max_length=1000)
    version: int | None = Field(None, ge=1)


class WhatIfRequest(StrictModel):
    version: int | None = Field(None, ge=1)
    change: str | None = Field(default=None, max_length=500)
    apply: bool = False


class IdeaWrite(StrictModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(min_length=1, max_length=4000)
    audience: str = Field(default="", max_length=300)
    source: str = Field(default="student", max_length=80)
    run_id: str | None = Field(default=None, max_length=64)
    evidence: list[dict[str, Any]] = Field(default_factory=list, max_length=30)

    @field_validator("name", "description")
    @classmethod
    def nonblank_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("value cannot be blank")
        return value.strip()


class RateLimiter:
    """Shared fixed-window limits stored in Redis for all gateway replicas."""

    def __init__(self, client: redis.Redis):
        self.client = client

    def hit(self, key: str, limit: int, seconds: int) -> int:
        count = cast(int, self.client.incr(key))
        if count == 1:
            self.client.expire(key, seconds)
        if count > limit:
            ttl = max(1, cast(int, self.client.ttl(key)))
            raise HTTPException(
                429, "Rate limit exceeded", headers={"Retry-After": str(ttl)}
            )
        return count


@lru_cache(maxsize=1)
def redis_client() -> redis.Redis:
    return redis.Redis.from_url(
        REDIS_URL, socket_connect_timeout=2, socket_timeout=2, decode_responses=True
    )


def b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def issue_token(user: dict[str, str]) -> str:
    now = int(time.time())
    head = b64encode(b'{"alg":"HS256","typ":"JWT"}')
    body = b64encode(
        json.dumps(
            {
                "sub": user["id"],
                "email": user["email"],
                "iat": now,
                "exp": now + JWT_TTL_SECONDS,
            },
            separators=(",", ":"),
        ).encode()
    )
    signature = hmac.new(
        JWT_SECRET.encode(), f"{head}.{body}".encode(), hashlib.sha256
    ).digest()
    return f"{head}.{body}.{b64encode(signature)}"


def token_payload(token: str) -> dict[str, Any]:
    try:
        head, body, signature = token.split(".")
        expected = hmac.new(
            JWT_SECRET.encode(), f"{head}.{body}".encode(), hashlib.sha256
        ).digest()
        decoded_signature = b64decode(signature)
        if b64encode(decoded_signature) != signature or not hmac.compare_digest(
            expected, decoded_signature
        ):
            raise ValueError("signature")
        payload = json.loads(b64decode(body))
        if int(payload["exp"]) <= int(time.time()) or not payload.get("sub"):
            raise ValueError("expired")
        return payload
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise HTTPException(
            401,
            "Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def current_user(authorization: str | None = Header(default=None)) -> dict[str, str]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            401, "Authentication required", headers={"WWW-Authenticate": "Bearer"}
        )
    payload = token_payload(authorization.split(" ", 1)[1].strip())
    return {"id": str(payload["sub"]), "email": str(payload.get("email", ""))}


async def call_service(
    base: str,
    method: str,
    path: str,
    *,
    json_body: Any = None,
    params: dict[str, Any] | None = None,
) -> Any:
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(
                900.0 if base in {ORCHESTRATOR_URL, IDEATION_URL} else 8.0,
                connect=2.0,
            )
        ) as client:
            response = await client.request(
                method, f"{base}{path}", json=json_body, params=params
            )
    except httpx.RequestError as exc:
        raise HTTPException(503, "A required service is unavailable") from exc
    if response.is_error:
        try:
            detail = response.json().get("detail", "Downstream request failed")
        except (ValueError, AttributeError):
            detail = "Downstream request failed"
        raise HTTPException(response.status_code, detail)
    if not response.content:
        return None
    try:
        return response.json()
    except ValueError as exc:
        raise HTTPException(502, "Downstream service returned invalid JSON") from exc


def emit(run_id: str, event: str, data: dict[str, Any]) -> str:
    client = redis_client()
    stream = f"run:{run_id}:events"
    event_id = cast(
        str,
        client.xadd(
            stream,
            {"event": event, "data": json.dumps(data, separators=(",", ":"))},
            maxlen=1000,
            approximate=True,
        ),
    )
    client.expire(stream, 86400)
    return event_id


def save_run_state(run_id: str, state: dict[str, Any]) -> None:
    redis_client().setex(
        f"run:{run_id}:state", 86400, json.dumps(state, separators=(",", ":"))
    )


def read_run_state(run_id: str, user_id: str) -> dict[str, Any]:
    raw = cast(str | None, redis_client().get(f"run:{run_id}:state"))
    if not raw:
        raise HTTPException(404, "Run not found or expired")
    state = json.loads(raw)
    if state.get("user_id") != user_id:
        raise HTTPException(404, "Run not found")
    return state


@lru_cache(maxsize=1)
def market_cards() -> list[dict[str, Any]]:
    if not SNAPSHOT_PATH.exists():
        raise HTTPException(503, "Market snapshot is unavailable")
    try:
        with gzip.open(SNAPSHOT_PATH, "rt", encoding="utf-8") as snapshot:
            return [json.loads(line) for line in snapshot if line.strip()]
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(503, "Market snapshot could not be read") from exc


def search_terms(text):
    return set(re.findall(r"(?<!\w)(?:[a-z]\+\+|[a-z]#|\w{2,})(?!\w)", text.casefold()))


def term_matches(term, text):
    return term in text if len(term) > 2 and term.isalnum() else term in search_terms(text)


def search_cards(query: str, limit: int) -> list[dict[str, Any]]:
    terms = {
        term
        for term in search_terms(query)
        if term not in {"and", "the", "for", "with", "from", "this", "that"}
    }
    if query.strip() and not terms:
        return []
    ranked: list[tuple[int, str, dict[str, Any]]] = []
    for card in market_cards():
        haystack = " ".join(
            (
                str(card.get("name") or ""),
                str(card.get("summary") or ""),
                str(card.get("problem") or ""),
                str(card.get("text") or ""),
                " ".join(card.get("niche_tags") or []),
            )
        ).casefold()
        overlap = sum(term_matches(term, haystack) for term in terms)
        if not terms or overlap:
            ranked.append((overlap, str(card.get("published_at") or ""), card))
    ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [row[2] for row in ranked[:limit]]


def recommend_cards(
    skills: list[str], interests: list[str], limit: int
) -> list[dict[str, Any]]:
    terms = {
        term
        for value in skills + interests
        for term in search_terms(value)
    }
    if not terms:
        return search_cards("", limit)
    ranked = []
    for card in market_cards():
        title = str(card.get("name") or "").casefold()
        tags = " ".join(card.get("niche_tags") or []).casefold()
        summary = str(card.get("summary") or "").casefold()
        score = sum(
            4 * term_matches(term, title) + 3 * term_matches(term, tags) + term_matches(term, summary)
            for term in terms
        )
        if score:
            ranked.append((score, str(card.get("published_at") or ""), card))
    ranked.sort(key=lambda row: (row[0], row[1]), reverse=True)
    return [row[2] for row in ranked[:limit]]


def auth_header(user: dict[str, str]) -> dict[str, str]:
    return {"X-Internal-User": user["id"]}


app = FastAPI(title="Idea Validator Gateway", version="1.0.0")


@app.middleware("http")
async def shared_rate_limit(request: Request, call_next):
    path = request.url.path
    if path in {"/health", "/ready", "/metrics"}:
        response = await call_next(request)
        REQUESTS.labels(request.method, path, str(response.status_code)).inc()
        return response
    try:
        limiter = RateLimiter(redis_client())
        client_ip = request.client.host if request.client else "unknown"
        ip_key = hashlib.sha256(client_ip.encode()).hexdigest()[:24]
        if path in {"/auth/login", "/auth/register"}:
            limit, window = 8, 300
        elif path in {"/discover", "/validate"}:
            limit, window = 12, 60
        else:
            limit, window = 120, 60
        limiter.hit(f"gateway:limit:ip:{ip_key}:{path}", limit, window)
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            try:
                payload = token_payload(auth.split(" ", 1)[1].strip())
                limiter.hit(
                    f"gateway:limit:user:{payload['sub']}:{path}", limit, window
                )
            except HTTPException:
                pass
    except HTTPException as exc:
        response = Response(
            content=json.dumps({"detail": exc.detail}),
            status_code=exc.status_code,
            headers=exc.headers,
            media_type="application/json",
        )
        REQUESTS.labels(request.method, path, str(exc.status_code)).inc()
        return response
    except redis.RedisError:
        response = Response(
            content='{"detail":"Rate limit service unavailable"}',
            status_code=503,
            media_type="application/json",
        )
        REQUESTS.labels(request.method, path, "503").inc()
        return response
    try:
        response = await call_next(request)
    except HTTPException as exc:
        response = Response(
            content=json.dumps({"detail": exc.detail}),
            status_code=exc.status_code,
            headers=exc.headers,
            media_type="application/json",
        )
    REQUESTS.labels(request.method, path, str(response.status_code)).inc()
    return response


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "gateway"}


@app.get("/ready")
async def ready() -> dict[str, str]:
    if (
        JWT_SECRET == "development-only-change-me"
        and os.getenv("ENVIRONMENT") == "production"
    ):
        raise HTTPException(503, "JWT secret is not configured")
    try:
        redis_client().ping()
        await call_service(PROFILE_URL, "GET", "/ready")
        await call_service(ORCHESTRATOR_URL, "GET", "/ready")
    except (redis.RedisError, HTTPException) as exc:
        raise HTTPException(503, "Gateway dependencies are not ready") from exc
    return {"status": "ready", "service": "gateway"}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/auth/register", status_code=201, response_model=TokenResponse)
async def register(body: Credentials) -> TokenResponse:
    initial = Profile(
        user_id="pending", skills=body.skills, hours_per_week=10, weeks_available=8,
        team_size=1, compute="laptop", goal="portfolio", interests=body.interests,
    )
    user = await call_service(
        PROFILE_URL, "POST", "/users",
        json_body={"email": str(body.email), "password": body.password,
                   "onboarding": initial.model_dump(mode="json")},
    )
    uid = str(user["id"])
    return TokenResponse(
        access_token=issue_token({"id": uid, "email": str(user["email"])}),
        expires_in=JWT_TTL_SECONDS,
        user={"id": uid, "email": str(user["email"])},
    )


@app.post("/auth/login", response_model=TokenResponse)
async def login(body: Credentials) -> TokenResponse:
    user = await call_service(
        PROFILE_URL,
        "POST",
        "/users/authenticate",
        json_body={"email": str(body.email), "password": body.password},
    )
    return TokenResponse(
        access_token=issue_token({"id": str(user["id"]), "email": str(user["email"])}),
        expires_in=JWT_TTL_SECONDS,
        user={"id": str(user["id"]), "email": str(user["email"])},
    )


@app.get("/profile")
async def get_profile(user: dict[str, str] = Depends(current_user)):
    return await call_service(PROFILE_URL, "GET", f"/users/{user['id']}/profile")


@app.put("/profile")
async def put_profile(body: Profile, user: dict[str, str] = Depends(current_user)):
    if body.user_id != user["id"]:
        raise HTTPException(403, "Profile owner mismatch")
    return await call_service(
        PROFILE_URL,
        "PUT",
        f"/users/{user['id']}/profile",
        json_body=body.model_dump(mode="json"),
    )


@app.get("/market/search")
def market_search(
    q: str = "", limit: int = 12, user: dict[str, str] = Depends(current_user)
):
    del user
    if len(q) > 200 or not 1 <= limit <= 50:
        raise HTTPException(422, "Query must be at most 200 characters and limit 1-50")
    return {
        "source": "project_snapshot",
        "total": len(market_cards()),
        "results": search_cards(q, limit),
    }


@app.get("/market/recommended")
async def market_recommended(
    limit: int = 8, user: dict[str, str] = Depends(current_user)
):
    if not 1 <= limit <= 20:
        raise HTTPException(422, "Limit must be 1-20")
    profile = await call_service(PROFILE_URL, "GET", f"/users/{user['id']}/profile")
    skills, interests = profile.get("skills") or [], profile.get("interests") or []
    return {
        "source": "project_snapshot",
        "based_on": {"skills": skills, "interests": interests},
        "results": recommend_cards(skills, interests, limit),
    }


def search_snapshot(state):
    # This cache holds the public dataset, not search results or user data.
    # Only attribute a lookup when exactly one access occurred during the search.
    info = getattr(market_cards, "cache_info", None)
    before = info() if info else None
    results = search_cards(state.get("niche", ""), int(state.get("limit", 12)))
    if before is not None:
        after = info()
        delta = after.hits - before.hits, after.misses - before.misses
        if delta in ((1, 0), (0, 1)):
            state["snapshot_cache"] = "hit" if delta[0] else "miss"
    state.update(state="done", results=results)
    return results


async def persist_discovery(state):
    rid = state["run_id"]
    await call_service(PROFILE_URL, "PUT", f"/runs/{rid}", json_body={
        "user_id": state["user_id"], "mode": "discover", "state": state["state"],
        "state_json": state, "budget_json": {"estimated_usd": 0.0},
    })
    save_run_state(rid, state)


@app.post("/discover")
async def discover(body: DiscoverRequest, user: dict[str, str] = Depends(current_user)):
    profile = await call_service(PROFILE_URL, "GET", f"/users/{user['id']}/profile")
    rid = str(uuid4())
    state = dict(run_id=rid, user_id=user["id"], mode="discover", niche=body.niche,
                 limit=body.limit, estimated_usd=0.0)
    if body.deep_search:
        # Approvals reference runs. Persist the parent before creating the child.
        state["state"] = "initializing"
        await persist_discovery(state)
        approval = await call_service(
            PROFILE_URL, "POST", "/approvals",
            json_body={"run_id": rid, "reason": "Search the project snapshot. Online collection is not connected."},
        )
        state.update(state="needs_approval", approval_id=approval["id"])
        await persist_discovery(state)
        emit(rid, "needs_approval", {"approval_id": approval["id"], "estimated_usd": 0.0,
                                     "reason": "Optional deep discovery"})
    else:
        results = search_snapshot(state)
        await persist_discovery(state)
        emit(rid, "agent_started", {"agent": "market-snapshot-search", "profile_goal": profile.get("goal")})
        emit(rid, "tool_call", {"tool": "local-project-snapshot", "cards": len(results)})
        emit(rid, "done", {"result_count": len(results), "source": "project_snapshot"})
    RUNS.labels("discover").inc()
    return state


@app.get("/discover/niches")
async def available_niches(user: dict[str, str] = Depends(current_user)):
    data = await call_service(ANALYST_URL, "GET", "/niches")
    gaps = (await call_service(ANALYST_URL, "GET", "/gaps"))["gaps"]
    # Only offer niches with at least one complete group of resolvable citations.
    ids = sorted({eid for gap in gaps for eid in gap["evidence_ids"]})
    resolved = set()
    for offset in range(0, len(ids), 300):
        rows = await call_service(KB_URL, "POST", "/evidence/resolve",
                                  json_body={"evidence_ids": ids[offset:offset+300]})
        resolved.update(row["evidence_id"] for row in rows["evidence"])
    eligible = {gap["niche"] for gap in gaps if 2 <= len(set(gap["evidence_ids"])) <= 300
                and set(gap["evidence_ids"]) <= resolved}
    return {"niches": [n for n in data["niches"] if n["id"] in eligible]}


@app.post("/discover/ideas")
async def discover_ideas(
    body: DiscoverIdeasRequest, user: dict[str, str] = Depends(current_user)
):
    if not body.approve_budget:
        raise HTTPException(
            402, "Approve the configured model budget to generate ideas"
        )
    profile = await call_service(PROFILE_URL, "GET", f"/users/{user['id']}/profile")
    niche_data = await call_service(ANALYST_URL, "GET", "/niches")
    query = body.niche.casefold().strip()
    selected = next(
        (
            item
            for item in niche_data.get("niches", [])
            if query == str(item.get("id", "")).casefold()
            or query in str(item.get("name", "")).casefold()
        ),
        None,
    )
    if not selected:
        raise HTTPException(422, "Choose a niche name from the project snapshot")
    gap_data = await call_service(
        ANALYST_URL, "GET", "/gaps", params={"niche": selected["id"]}
    )
    evidence_ids: set[str] = set()
    chosen_gaps = []
    for gap in gap_data.get("gaps", []):
        ids = set(gap.get("evidence_ids", []))
        if not ids or len(evidence_ids | ids) > 300:
            continue
        evidence_ids.update(ids)
        chosen_gaps.append(gap)
        if len(chosen_gaps) >= 100:
            break
    resolved = (
        await call_service(
            KB_URL,
            "POST",
            "/evidence/resolve",
            json_body={"evidence_ids": sorted(evidence_ids)},
        )
        if evidence_ids
        else {"evidence": []}
    )
    cards = {row["evidence_id"]: row for row in resolved["evidence"]}
    chosen_gaps = [
        gap for gap in chosen_gaps if set(gap["evidence_ids"]) <= cards.keys()
    ]
    if not chosen_gaps:
        raise HTTPException(
            422, "No recurring, source-cited gaps are available for this niche"
        )
    evidence = [
        cards[evidence_id]
        for evidence_id in sorted(
            {evidence_id for gap in chosen_gaps for evidence_id in gap["evidence_ids"]}
        )
    ]
    run_id = str(uuid4())
    result = await call_service(
        IDEATION_URL,
        "POST",
        "/discover",
        json_body={
            "run_id": run_id,
            "niche": selected["name"],
            "profile": {
                key: profile.get(key)
                for key in (
                    "skills",
                    "hours_per_week",
                    "weeks_available",
                    "team_size",
                    "compute",
                    "goal",
                )
                if profile.get(key) is not None
            },
            "gaps": chosen_gaps,
            "evidence": evidence,
            "budget_approved": True,
        },
    )
    validated = []
    verdict_rank = {"GO": 0, "PIVOT": 1, "NO-GO": 2, "INSUFFICIENT_EVIDENCE": 3}
    for candidate in result.get("results", []):
        validation = await call_service(
            ORCHESTRATOR_URL,
            "POST",
            "/validate",
            json_body={
                "user_id": user["id"],
                "idea": f"{candidate['title']}: {candidate['description']}"[:2000],
                "audience": candidate["target_user"],
                "stream": False,
                "estimated_hours": candidate["estimated_hours"],
            },
        )
        if validation.get("state") == "needs_answer" and validation.get("run_id"):
            validation = await call_service(
                ORCHESTRATOR_URL,
                "POST",
                f"/runs/{validation['run_id']}/answer",
                json_body={
                    "user_id": user["id"],
                    "answer": str(candidate["estimated_hours"]),
                },
            )
        verdict = validation.get("verdict")
        verdict_name = verdict.get("verdict") if isinstance(verdict, dict) else None
        complete = validation.get("state") == "done" and isinstance(verdict, dict)
        validated.append(
            {
                **candidate,
                "idea_id": validation.get("idea_id"),
                "validation_run_id": validation.get("run_id"),
                "validation_required": not complete,
                "verdict": verdict,
                "short_reason": (
                    verdict.get("reason") or verdict.get("summary")
                    or next((gate["reason"] for gate in verdict.get("gates", {}).values()
                             if gate.get("status") == "fail"), None)
                    or next(iter(verdict.get("missing_evidence", [])), None)
                    or (f"Weakest dimension: {verdict['weakest_dimension']}" if verdict.get("weakest_dimension")
                        else "Weighted score and checks meet the goal" if verdict_name == "GO"
                        else "Weighted score below the required threshold")
                    if complete
                    else "Validation is waiting for required input or budget approval."
                ),
            }
        )
    validated.sort(
        key=lambda item: (
            verdict_rank.get(
                str(
                    (item.get("verdict") or {}).get("verdict", "INSUFFICIENT_EVIDENCE")
                ),
                3,
            ),
            -float((item.get("verdict") or {}).get("score") or 0),
            -float((item.get("verdict") or {}).get("confidence") or 0),
            str(item["title"]).casefold(),
        )
    )
    result["results"] = validated
    result.update({"run_id": run_id, "niche": selected["name"], "evidence": evidence})
    save_run_state(
        run_id,
        {"run_id": run_id, "user_id": user["id"], "mode": "discover_ideas", **result},
    )
    emit(run_id, "done", {"workflow": "discover_ideas", "state": result["state"]})
    RUNS.labels("discover").inc()
    return result


@app.post("/validate")
async def validate(body: ValidateRequest, user: dict[str, str] = Depends(current_user)):
    RUNS.labels("validate").inc()
    return await call_service(
        ORCHESTRATOR_URL,
        "POST",
        "/validate",
        json_body={
            "user_id": user["id"],
            "idea": body.idea,
            "audience": body.audience or "",
            "goal": body.goal,
            "stream": True,
        },
    )


@app.post("/runs/{run_id}/answer")
async def answer(
    run_id: str, body: AnswerRequest, user: dict[str, str] = Depends(current_user)
):
    return await call_service(
        ORCHESTRATOR_URL,
        "POST",
        f"/runs/{run_id}/answer",
        json_body={"user_id": user["id"], "answer": body.answer},
    )


@app.post("/runs/{run_id}/continue")
async def continue_run(run_id: str, user: dict[str, str] = Depends(current_user)):
    return await call_service(
        ORCHESTRATOR_URL,
        "POST",
        f"/runs/{run_id}/continue",
        json_body={"user_id": user["id"]},
    )


async def owned_run(run_id, user_id):
    try:
        return read_run_state(run_id, user_id)
    except HTTPException as exc:
        if exc.status_code != 404:
            raise
        raw = redis_client().get(f"run:{run_id}:state")
        if raw:
            raise
    try:
        stored = await call_service(PROFILE_URL, "GET", f"/runs/{run_id}")
    except HTTPException as exc:
        if exc.status_code == 404:
            raise HTTPException(404, "Run not found") from exc
        raise
    if stored["user_id"] != user_id:
        raise HTTPException(404, "Run unavailable")
    return stored["state_json"]


@app.get("/runs/{run_id}")
async def get_run(run_id: str, user: dict[str, str] = Depends(current_user)):
    state = await owned_run(run_id, user["id"])
    # Opening historical decisions must never rewrite them with today's profile.
    if state.get("state") == "done":
        return state
    stored = await call_service(PROFILE_URL, "GET", f"/runs/{run_id}")
    return {**state, "persisted": stored}


@app.get("/runs/{run_id}/events")
async def run_events(
    run_id: str,
    request: Request,
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    user: dict[str, str] = Depends(current_user),
):
    await owned_run(run_id, user["id"])
    start = last_event_id or "0-0"

    async def stream():
        cursor = start
        end_at = time.monotonic() + 120
        while time.monotonic() < end_at:
            if await request.is_disconnected():
                break
            rows = await asyncio.to_thread(
                redis_client().xread,
                {f"run:{run_id}:events": cursor},
                count=100,
                block=3000,
            )
            if not rows:
                yield ": keep-alive\n\n"
                continue
            for _stream_name, messages in rows:
                for event_id, fields in messages:
                    cursor = event_id
                    yield f"id: {event_id}\nevent: {fields['event']}\ndata: {fields['data']}\n\n"
                    if fields["event"] == "done":
                        return

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/runs/{run_id}/approve")
async def approve(
    run_id: str, body: ApprovalRequest, user: dict[str, str] = Depends(current_user)
):
    state = await owned_run(run_id, user["id"])
    if state.get("mode") == "validate":
        return await call_service(
            ORCHESTRATOR_URL,
            "POST",
            f"/runs/{run_id}/approve",
            json_body={"user_id": user["id"], "decision": body.decision},
        )
    if state.get("state") != "needs_approval":
        raise HTTPException(409, "Run is not waiting for approval")
    decision = await call_service(
        PROFILE_URL,
        "PUT",
        f"/approvals/{state['approval_id']}",
        json_body={"decision": body.decision},
    )
    state.update(
        {"state": "approved" if body.decision else "declined", "approval": decision}
    )
    if body.decision and state.get("mode") == "discover":
        search_snapshot(state)
    await persist_discovery(state)
    if state["state"] == "done":
        emit(
            run_id,
            "done",
            {"approval": "approved", "result_count": len(state.get("results", []))},
        )
    else:
        emit(run_id, "done", {"approval": "declined"})
    return state


@app.get("/ideas")
async def ideas(user: dict[str, str] = Depends(current_user)):
    return await call_service(PROFILE_URL, "GET", f"/users/{user['id']}/ideas")


@app.post("/ideas", status_code=201)
async def save_idea(body: IdeaWrite, user: dict[str, str] = Depends(current_user)):
    return await call_service(
        PROFILE_URL,
        "POST",
        f"/users/{user['id']}/ideas",
        json_body=body.model_dump(mode="json"),
    )


@app.post("/ideas/{idea_id}/versions", status_code=201)
async def create_version(
    idea_id: str, body: IdeaWrite, user: dict[str, str] = Depends(current_user)
):
    return await call_service(
        PROFILE_URL,
        "POST",
        f"/users/{user['id']}/ideas/{idea_id}/versions",
        json_body=body.model_dump(mode="json"),
    )


@app.get("/ideas/{idea_id}/versions")
async def idea_versions(idea_id: str, user: dict[str, str] = Depends(current_user)):
    return await call_service(
        PROFILE_URL, "GET", f"/users/{user['id']}/ideas/{idea_id}/versions"
    )


@app.get("/compare")
async def compare(a: str, b: str, va: int | None = None, vb: int | None = None,
                  user: dict[str, str] = Depends(current_user)):
    return await call_service(
        PROFILE_URL, "GET", f"/users/{user['id']}/compare", params={k: v for k, v in {"a": a, "b": b, "va": va, "vb": vb}.items() if v is not None}
    )


def scenario_response(run):
    return {"applied": run.get("state") == "done", "available": True, "run": run,
            "version": run.get("version"), "verdict": run.get("verdict"), "run_id": run["run_id"]}


def scenario_id(rid, change):
    from uuid import uuid5, NAMESPACE_URL
    return str(uuid5(NAMESPACE_URL, f"scenario:{rid}:{change}"))


@app.post("/ideas/{idea_id}/whatif")
async def what_if(
    idea_id: str, body: WhatIfRequest, user: dict[str, str] = Depends(current_user)
):
    history = await call_service(
        PROFILE_URL, "GET", f"/users/{user['id']}/ideas/{idea_id}/versions"
    )
    if not history:
        raise HTTPException(404, "Idea not found")
    latest = next(
        (
            row
            for row in history
            if row.get("version") == max(item.get("version", 0) for item in history)
        ),
        history[0],
    )
    if body.version is not None and latest["version"] != body.version:
        previous = next((row for row in history if row["version"] == body.version), None)
        if body.apply and previous and body.change:
            key = scenario_id(previous["body"].get("run_id"), body.change)
            if latest["body"].get("run_id") == key:
                return scenario_response(await owned_run(key, user["id"]))
        raise HTTPException(409, "What-if requires the latest version. Refresh history.")
    run_id = latest.get("body", {}).get("run_id")
    state = await owned_run(run_id, user["id"]) if run_id else None
    evaluation = (state or {}).get("evaluation")
    if not evaluation:
        return {
            "available": False,
            "reason": "No evidence-backed scores are available for a what-if calculation.",
        }
    proposal = await call_service(VERDICT_URL, "POST", "/whatif", json_body=evaluation)
    if body.apply:
        if not proposal:
            raise HTTPException(
                409, "The verdict engine has no supported GO scenario to apply"
            )
        if not body.change or not body.change.strip():
            raise HTTPException(
                422, "A specific what-if change is required to create a version"
            )
        if not state or state.get("phase") != "CARD":
            raise HTTPException(
                409, "The source validation run is not ready to create a new version"
            )
        if proposal.get("change") != body.change:
            raise HTTPException(
                409, "Apply the exact change proposed by the verdict engine"
            )
        updated = await call_service(
            ORCHESTRATOR_URL,
            "POST",
            f"/runs/{run_id}/recompute",
            json_body={"user_id": user["id"], "answer": body.change,
                       "scenario_id": scenario_id(run_id, body.change)},
        )
        if updated.get("version") is None:
            rows = await call_service(PROFILE_URL, "GET", f"/users/{user['id']}/ideas/{idea_id}/versions")
            updated["version"] = next(row["version"] for row in rows
                                      if row["body"].get("run_id") == updated["run_id"])
        return {**scenario_response(updated), "proposal": proposal, "requested_change": body.change,
                "idea_id": idea_id}
    return {
        "available": proposal is not None,
        "proposal": proposal,
        "requested_change": body.change,
    }


@app.post("/ideas/{idea_id}/challenge")
async def challenge(
    idea_id: str, body: ChallengeRequest, user: dict[str, str] = Depends(current_user)
):
    history = await call_service(
        PROFILE_URL, "GET", f"/users/{user['id']}/ideas/{idea_id}/versions"
    )
    if not history:
        raise HTTPException(404, "Idea not found")
    selected = next((row for row in history if body.version is None or row["version"] == body.version), None)
    if not selected:
        raise HTTPException(409, "This version is no longer available")
    run_id = selected.get("body", {}).get("run_id")
    if not run_id:
        raise HTTPException(409, "Idea has no validation evidence")
    state = await owned_run(run_id, user["id"])
    if state.get("phase") != "CARD" or state.get("idea_id", idea_id) != idea_id or state.get("version",selected["version"]) != selected["version"]:
        raise HTTPException(409, "Open a completed verdict for the selected version")
    rows = state.get("results", [])
    score: dict[str, Any] = next(
        (
            r
            for r in state.get("evaluation", {}).get("scores", [])
            if r["dimension"] == body.dimension
        ),
        {},
    )
    if score.get("abstained") or not score.get("evidence_ids"):
        return {
            "status": "insufficient_evidence",
            "message": "This dimension has no cited evidence to challenge.",
        }
    claim = {
        "id": str(uuid4()),
        "text": body.claim,
        "evidence_ids": score.get("evidence_ids", []),
    }
    result = await call_service(
        os.getenv("CRITIC_URL", "http://critic:8000"),
        "POST",
        "/check",
        json_body={
            "run_id": run_id,
            "claims": [claim],
            "evidence": rows,
            "require_objection": True,
        },
    )
    reviewed = result["claims"][0]
    response = {**reviewed, "message": reviewed["reason"]}
    if reviewed.get("status") == "supported":
        evaluation = state.get("evaluation")
        if evaluation:
            challenged = dict(evaluation)
            accepted = list(challenged.get("accepted_objections", []))
            accepted.append(body.dimension)
            challenged["accepted_objections"] = accepted
            verdict = await call_service(
                VERDICT_URL, "POST", "/verdict", json_body=challenged
            )
            saved = await call_service(PROFILE_URL, "POST", "/verdicts/challenge",
                                       json_body={"verdict": verdict, "objections": accepted})
            save_run_state(run_id, saved)
            response["verdict"] = verdict
            response["penalty_applied_by"] = "M11"
    return response


@app.get("/runs/{run_id}/approvals")
async def run_approvals(run_id: str, user: dict[str, str] = Depends(current_user)):
    await owned_run(run_id, user["id"])
    return await call_service(PROFILE_URL, "GET", f"/runs/{run_id}/approvals")


@app.post("/runs/{run_id}/decline")
async def decline(run_id: str, user: dict[str, str] = Depends(current_user)):
    return await approve(run_id, ApprovalRequest(decision=False), user)


instrument_fastapi(app, "gateway")
