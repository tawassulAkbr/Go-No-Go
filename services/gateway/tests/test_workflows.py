"""Cross-service regressions using actual profile storage and isolated model boundaries."""

import json
from uuid import uuid4

import httpx
import pytest
from fakeredis import FakeRedis
from fastapi import HTTPException

from services.gateway.src import main as gateway
from services.profile.src import main as profile
from services.profile.src.routes.api import Run
from services.orchestrator.src import main as workflow
from services.verdict.src.engine import decide, load_config, what_would_make_go
from services.verdict.tests.test_engine import case


@pytest.fixture
def local_services(migrated_db, monkeypatch):
    cache = FakeRedis(decode_responses=True)
    monkeypatch.setattr(gateway, "redis_client", lambda: cache)

    async def request(base, method, path, *, json_body=None, params=None):
        assert base == gateway.PROFILE_URL
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=profile.app), base_url="http://local"
        ) as client:
            response = await client.request(method, path, json=json_body, params=params)
            if response.is_error:
                raise HTTPException(response.status_code, response.json()["detail"])
            return response.json()

    monkeypatch.setattr(gateway, "call_service", request)
    return cache


async def register():
    return (
        await gateway.register(
            gateway.Credentials(
                email="student@example.org",
                password="test-account-only",
                skills=["Python"],
            )
        )
    ).user


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", [False, True])
async def test_discovery_survives_cache_eviction(local_services, decision):
    user = await register()
    assert (await gateway.get_profile(user))["skills"] == ["Python"]
    pending = await gateway.discover(
        gateway.DiscoverRequest(niche="education", deep_search=True), user
    )
    rid = pending["run_id"]
    local_services.flushdb()
    final = await gateway.approve(rid, gateway.ApprovalRequest(decision=decision), user)
    assert final["state"] == ("done" if decision else "declined")
    local_services.flushdb()
    assert await gateway.owned_run(rid, user["id"]) == final
    assert (await gateway.run_approvals(rid, user))[0]["decision"] == decision


@pytest.mark.asyncio
async def test_durable_verdict_and_scenario_identity(local_services, monkeypatch):
    user = await register()
    rid = str(uuid4())
    idea = await gateway.save_idea(
        gateway.IdeaWrite(name="Demo", description="A versioned project", run_id=rid),
        user,
    )
    key = idea["idea_id"]
    req = case(values=(4,) * 6, run_id=rid, idea_id=key, estimated_build_hours=240)
    req.profile.user_id = user["id"]
    cfg = load_config()
    proposal = what_would_make_go(req, cfg)
    assert workflow.recompute_group(proposal.change) == ("feasibility", 40.0)
    original = decide(req, cfg)
    state = dict(
        run_id=rid,
        idea_id=key,
        version=1,
        user_id=user["id"],
        mode="validate",
        state="done",
        phase="CARD",
        idea="A versioned project",
        cache_checks={"evidence.risk": "miss", "score.demand": "hit"},
        profile={**req.profile.model_dump(), "version": 1},
        evaluation=req.model_dump(),
        verdict=original.model_dump(),
        results=[{"evidence_id": "demo#c0"}],
        steps={},
        budget={},
        allowance=1,
    )
    profile.store.save_run(
        rid,
        Run(
            user_id=user["id"],
            idea_id=key,
            mode="validate",
            state="done",
            state_json=state,
            budget_json={},
        ),
    )
    profile.store.verdict(original)
    assert (await gateway.get_run(rid, user))["profile"]["hours_per_week"] == 20
    assert (await gateway.get_profile(user))["hours_per_week"] == 10
    req.accepted_objections = ["risk"]
    revised = decide(req, cfg)
    saved = await gateway.call_service(
        gateway.PROFILE_URL,
        "POST",
        "/verdicts/challenge",
        json_body={"verdict": revised.model_dump(), "objections": ["risk"]},
    )
    assert saved["verdict"] == profile.store.get_verdict(rid)
    assert (await gateway.get_run(rid, user))["evaluation"]["accepted_objections"] == [
        "risk"
    ]

    async def call(name, method, path, body=None):
        assert name == "profile"
        return await gateway.call_service(
            gateway.PROFILE_URL, method, path, json_body=body
        )

    async def pause(run):
        return run

    from fakeredis.aioredis import FakeRedis as AsyncRedis

    monkeypatch.setattr(workflow, "redis", AsyncRedis(decode_responses=True))
    monkeypatch.setattr(workflow, "advance", pause)

    async def with_critic(name, method, path, body=None):
        if name == "critic":
            return {"allowed": True}
        return await call(name, method, path, body)

    monkeypatch.setattr(workflow, "service", with_critic)
    action = workflow.Resume(
        user_id=user["id"],
        answer=proposal.change,
        scenario_id=gateway.scenario_id(rid, proposal.change),
    )
    for _ in range(2):
        pending = await workflow.resume(rid, "recompute", action)
        assert (
            pending["version"] == 2
            and "verdict" not in pending
            and pending["effort"] == 200
        )
    rows = await gateway.ideas(user)
    assert len(rows) == 2 and rows[1]["evidence"] == state["results"]
    assert rows[1]["cache_checks"] == state["cache_checks"]
    assert rows[0]["cache_checks"] == {}
    result = await gateway.compare(key, key, 1, 2, user)
    assert result["a"]["version"] == 1 and result["b"]["version"] == 2
    assert (
        result["a"]["verdicts"] == [revised.model_dump()]
        and not result["b"]["verdicts"]
    )


def test_search_does_not_browse_all_for_punctuation():
    assert gateway.search_cards("+++", 20) == []
    assert gateway.search_cards("C++", 20) != gateway.search_cards("", 20)
    assert not gateway.term_matches("ai", "email")
    assert gateway.term_matches("ai", "ai planner")


@pytest.mark.asyncio
async def test_unsupported_short_idea_has_no_evidence(monkeypatch):
    async def retrieve(*args):
        return {
            "kb_version": "test",
            "evidence": [
                {"quote": "Researchers need offline archives.", "evidence_id": "a#c0"}
            ],
        }

    monkeypatch.setattr(workflow, "service", retrieve)
    for idea in ["AI for HR", "build a system"]:
        state = {"idea": idea}
        await workflow.search(state)
        assert state["results"] == []


@pytest.mark.asyncio
async def test_snapshot_offers_resolvable_niches(monkeypatch):
    from services.analyst.src import main as analyst
    from services.kb.src.retrieval import chunk_rows

    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    cards = analyst.load_cards()
    output = analyst.analyse(cards)
    chunks = {key: quote for _, key, quote in chunk_rows(cards)}

    async def request(base, method, path, *, json_body=None, params=None):
        if path in ("/niches", "/gaps"):
            return output
        assert path == "/evidence/resolve"
        return {
            "evidence": [
                {"evidence_id": key}
                for key in json_body["evidence_ids"]
                if key in chunks
            ]
        }

    monkeypatch.setattr(gateway, "call_service", request)
    options = await gateway.available_niches({"id": "user"})
    assert options["niches"]
    for n in options["niches"]:
        assert any(
            g["niche"] == n["id"]
            and len(set(g["evidence_ids"])) >= 2
            and all(key in chunks for key in g["evidence_ids"])
            for g in output["gaps"]
        )


@pytest.mark.asyncio
async def test_daily_stop_is_terminal(monkeypatch):
    from fakeredis.aioredis import FakeRedis as AsyncRedis

    monkeypatch.setattr(workflow, "redis", AsyncRedis(decode_responses=True))
    monkeypatch.setitem(workflow.LIMITS, "steps_per_day", 0)
    saved = []

    async def save(name, method, path, body):
        saved.append(body["state"])

    monkeypatch.setattr(workflow, "service", save)
    run = dict(
        user_id="test",
        idea_id="abc",
        run_id="r",
        phase="INTAKE",
        state="running",
        budget={"steps": 0},
        allowance=1,
    )
    await workflow.advance(run)
    events = await workflow.redis.xrange("run:r:events")
    assert saved == ["budget_exceeded"] and events[-1][1]["event"] == "done"
    assert json.loads(events[-1][1]["data"])["state"] == "budget_exceeded"


@pytest.mark.asyncio
async def test_decline_saves_stop_before_notifying_client(monkeypatch):
    from fakeredis.aioredis import FakeRedis as AsyncRedis

    monkeypatch.setattr(workflow, "redis", AsyncRedis(decode_responses=True))
    run = dict(
        user_id="test",
        idea_id="abc",
        run_id="r",
        phase=workflow.S.WAIT_APPROVAL,
        budget={"steps": 1},
        state="needs_approval",
        approval_id="pending",
        verdict={"score": 75},
    )
    writes = []

    async def store(name, method, path, body=None):
        if method == "GET":
            return {"mode": "validate", "user_id": "test", "state_json": run}
        assert not await workflow.redis.xrange("run:r:events")
        writes.append((path, body))

    monkeypatch.setattr(workflow, "service", store)
    final = await workflow.resume(
        "r", "decline", workflow.Resume(user_id="test", decision=False)
    )
    assert writes[0] == ("/approvals/pending", {"decision": False})
    assert writes[1][1]["state"] == final["state"] == "declined"
    assert "verdict" not in final
    assert (await workflow.redis.xrange("run:r:events"))[-1][1]["event"] == "done"


def test_discover_reports_dataset_reuse_and_skips_invalid_search():
    gateway.market_cards.cache_clear()
    first, second, skipped = {"niche": "education"}, {"niche": "games"}, {"niche": "+++"}
    for state in [first, second, skipped]:
        gateway.search_snapshot(state)
    assert first["snapshot_cache"] == "miss"
    assert second["snapshot_cache"] == "hit"
    assert "snapshot_cache" not in skipped
