import pytest
from pathlib import Path
from fastapi.testclient import TestClient

from services.gateway.src import main as gateway


@pytest.mark.asyncio
async def test_gateway_keeps_long_running_scoring_request_open(monkeypatch):
    timeouts = []

    class Response:
        is_error = False
        content = b"{}"

        def json(self):
            return {}

    class Client:
        def __init__(self, *, timeout):
            timeouts.append(timeout)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def request(self, *_args, **_kwargs):
            return Response()

    monkeypatch.setattr(gateway.httpx, "AsyncClient", Client)
    await gateway.call_service(gateway.ORCHESTRATOR_URL, "GET", "/ready")
    await gateway.call_service(gateway.IDEATION_URL, "POST", "/discover")
    await gateway.call_service(gateway.PROFILE_URL, "GET", "/ready")
    assert timeouts[0].read == 900.0
    assert timeouts[1].read == 900.0
    assert timeouts[2].read == 8.0


def test_container_snapshot_path_prefers_configured_path():
    assert gateway.snapshot_path(
        Path("/app/src/main.py"), "/app/data/snapshot/cards.jsonl.gz"
    ) == Path("/app/data/snapshot/cards.jsonl.gz")


class MemoryRedis:
    def __init__(self):
        self.values = {}
        self.counts = {}
        self.events = {}
        self.lists = {}

    def ping(self):
        return True

    def incr(self, key):
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    def expire(self, *_args):
        return True

    def ttl(self, *_args):
        return 30

    def setex(self, key, _ttl, value):
        self.values[key] = value

    def get(self, key):
        return self.values.get(key)

    def xadd(self, key, fields, **_kwargs):
        rows = self.events.setdefault(key, [])
        event_id = f"{len(rows) + 1}-0"
        rows.append((event_id, fields))
        return event_id

    def xread(self, streams, **_kwargs):
        name, cursor = next(iter(streams.items()))
        rows = [
            row
            for row in self.events.get(name, [])
            if int(row[0].split("-")[0]) > int(cursor.split("-")[0])
        ]
        return [(name, rows)] if rows else []

    def rpush(self, key, value):
        self.lists.setdefault(key, []).append(value)


@pytest.fixture
def client(monkeypatch):
    fake_redis = MemoryRedis()
    monkeypatch.setattr(gateway, "redis_client", lambda: fake_redis)
    return TestClient(gateway.app)


def test_health_is_public_and_names_gateway(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "gateway"}


def test_private_endpoints_require_a_valid_bearer_token(client):
    response = client.get("/profile")
    assert response.status_code == 401


def test_ready_rejects_the_development_secret_in_production(client, monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["detail"] == "JWT secret is not configured"


def test_redis_rate_limit_returns_retry_after():
    limiter = gateway.RateLimiter(MemoryRedis())
    for _ in range(2):
        limiter.hit("ip:login", limit=2, seconds=60)
    with pytest.raises(gateway.HTTPException) as error:
        limiter.hit("ip:login", limit=2, seconds=60)
    assert error.value.status_code == 429
    assert error.value.headers["Retry-After"] == "30"


def test_jwt_round_trip_and_tampering_are_rejected(monkeypatch):
    monkeypatch.setattr(gateway, "JWT_SECRET", "test-secret")
    token = gateway.issue_token({"id": "student-1", "email": "student@example.edu"})
    assert gateway.token_payload(token)["sub"] == "student-1"
    head, body, signature = token.split(".")
    changed_signature = ("A" if signature[0] != "A" else "B") + signature[1:]
    with pytest.raises(gateway.HTTPException) as error:
        gateway.token_payload(f"{head}.{body}.{changed_signature}")
    assert error.value.status_code == 401


def test_project_snapshot_search_returns_source_links(client):
    cards = gateway.search_cards("meme creator", 5)
    assert cards
    assert any("meme" in card["name"].lower() for card in cards)
    assert all(card.get("source") and card.get("url") for card in cards)


def test_recommendations_rank_profile_skills_over_unrelated_cards(monkeypatch):
    monkeypatch.setattr(
        gateway,
        "market_cards",
        lambda: [
            {
                "id": "a",
                "name": "Recipe book",
                "summary": "Cooking",
                "niche_tags": ["food"],
                "published_at": "2026-01-01",
            },
            {
                "id": "b",
                "name": "Python study planner",
                "summary": "Python learning",
                "niche_tags": ["education"],
                "published_at": "2025-01-01",
            },
        ],
    )
    assert gateway.recommend_cards(["Python"], ["education"], 2)[0]["id"] == "b"


def test_unknown_request_fields_are_rejected():
    with pytest.raises(Exception):
        gateway.DiscoverRequest.model_validate({"niche": "education", "admin": True})


def test_sse_events_include_ids_types_and_json(client):
    user = {"id": "student-1", "email": "student@example.edu"}
    token = gateway.issue_token(user)
    gateway.save_run_state(
        "run-1", {"run_id": "run-1", "user_id": "student-1", "state": "done"}
    )
    gateway.emit("run-1", "agent_started", {"agent": "snapshot"})
    gateway.emit("run-1", "done", {"result_count": 1})
    response = client.get(
        "/runs/run-1/events", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert "event: agent_started" in response.text
    assert '"result_count":1' in response.text


def test_account_routes_issue_access_token_and_protect_profile(client, monkeypatch):
    async def fake_call(_base, method, path, *, json_body=None, params=None):
        if method == "POST" and path == "/users":
            return {"id": "student-1", "email": "student@example.edu"}
        if method == "PUT" and path == "/users/student-1/profile":
            return {**json_body, "version": 1}
        if method == "GET" and path == "/users/student-1/profile":
            return {
                "user_id": "student-1",
                "skills": [],
                "hours_per_week": 10,
                "weeks_available": 8,
                "team_size": 1,
                "compute": "laptop",
                "goal": "portfolio",
                "interests": [],
                "version": 1,
            }
        raise AssertionError((method, path, params))

    monkeypatch.setattr(gateway, "call_service", fake_call)
    registered = client.post(
        "/auth/register",
        json={"email": "student@example.edu", "password": "strong-demo-password"},
    )
    assert registered.status_code == 201
    token = registered.json()["access_token"]
    profile = client.get("/profile", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 200
    assert profile.json()["user_id"] == "student-1"


def test_deep_discovery_records_zero_cost_approval_without_claiming_online_collection(
    client, monkeypatch
):
    async def fake_call(_base, method, path, *, json_body=None, params=None):
        if method == "GET" and path == "/users/student-1/profile":
            return {"goal": "portfolio"}
        if method == "POST" and path == "/approvals":
            assert "not connected" in json_body["reason"]
            return {"id": "approval-1"}
        if method == "PUT" and path.startswith("/runs/"):
            return json_body
        raise AssertionError((method, path, params))

    monkeypatch.setattr(gateway, "call_service", fake_call)
    token = gateway.issue_token({"id": "student-1", "email": "student@example.edu"})
    response = client.post(
        "/discover",
        json={"niche": "education", "deep_search": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["state"] == "needs_approval"
    assert response.json()["estimated_usd"] == 0.0
    assert (
        gateway.read_run_state(response.json()["run_id"], "student-1")["approval_id"]
        == "approval-1"
    )


def test_authenticated_phase9_discover_uses_profile_snapshot_niche_and_gap_evidence(
    client, monkeypatch
):
    async def fake_call(_base, method, path, *, json_body=None, params=None):
        if method == "GET" and path == "/users/student-1/profile":
            return {
                "skills": ["python"],
                "hours_per_week": 5,
                "weeks_available": 8,
                "team_size": 1,
                "compute": "laptop",
                "goal": "portfolio",
            }
        if method == "GET" and path == "/niches":
            return {"niches": [{"id": "niche_1", "name": "Research Tools"}]}
        if method == "GET" and path == "/gaps":
            assert params == {"niche": "niche_1"}
            return {
                "gaps": [
                    {
                        "gap_id": "gap_1",
                        "niche": "niche_1",
                        "description": "Interview scheduling is difficult",
                        "evidence_ids": ["card-1#c0", "card-2#c0"],
                        "strength": 2,
                    }
                ]
            }
        if method == "POST" and path == "/evidence/resolve":
            assert json_body == {"evidence_ids": ["card-1#c0", "card-2#c0"]}
            return {
                "evidence": [
                    {
                        "evidence_id": "card-1#c0",
                        "card_id": "card-1",
                        "quote": "Research interviews are difficult",
                        "url": "https://example.org/one",
                        "source": "hn",
                    },
                    {
                        "evidence_id": "card-2#c0",
                        "card_id": "card-2",
                        "quote": "Scheduling interviews is difficult",
                        "url": "https://example.org/two",
                        "source": "hn",
                    },
                ]
            }
        if method == "POST" and path == "/discover":
            assert json_body["budget_approved"] is True
            assert {row["evidence_id"] for row in json_body["evidence"]} == {
                "card-1#c0",
                "card-2#c0",
            }
            return {"state": "ready_for_validation", "results": [], "debate": []}
        raise AssertionError((method, path, params))

    monkeypatch.setattr(gateway, "call_service", fake_call)
    monkeypatch.setattr(
        gateway,
        "market_cards",
        lambda: [
            {
                "id": "card-1",
                "text": "Research interviews are difficult",
                "url": "https://example.org/one",
                "name": "One",
            },
            {
                "id": "card-2",
                "text": "Scheduling interviews is difficult",
                "url": "https://example.org/two",
                "name": "Two",
            },
        ],
    )
    token = gateway.issue_token({"id": "student-1", "email": "student@example.edu"})
    response = client.post(
        "/discover/ideas",
        json={"niche": "research", "approve_budget": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["niche"] == "Research Tools"


def test_discover_uses_newly_ingested_kb_gap_evidence_not_bundled_snapshot(
    client, monkeypatch
):
    async def fake_call(_base, method, path, *, json_body=None, params=None):
        if method == "GET" and path == "/users/student-1/profile":
            return {
                "skills": ["python"],
                "hours_per_week": 10,
                "weeks_available": 8,
                "team_size": 1,
            }
        if method == "GET" and path == "/niches":
            return {"niches": [{"id": "niche_1", "name": "Offline Tools"}]}
        if method == "GET" and path == "/gaps":
            return {
                "gaps": [
                    {
                        "gap_id": "gap_live",
                        "niche": "niche_1",
                        "description": "Offline queue lacks a switch",
                        "evidence_ids": ["new-card#c0"],
                        "strength": 1,
                    }
                ]
            }
        if method == "POST" and path == "/evidence/resolve":
            assert json_body == {"evidence_ids": ["new-card#c0"]}
            return {
                "evidence": [
                    {
                        "evidence_id": "new-card#c0",
                        "card_id": "new-card",
                        "quote": "Please add an offline queue switch",
                        "url": "https://example.org/new",
                        "source": "github",
                    }
                ]
            }
        if method == "POST" and path == "/discover":
            assert (
                json_body["evidence"][0]["quote"]
                == "Please add an offline queue switch"
            )
            return {"state": "ready_for_validation", "results": [], "debate": []}
        raise AssertionError((method, path, params))

    monkeypatch.setattr(gateway, "call_service", fake_call)
    monkeypatch.setattr(gateway, "market_cards", lambda: [])
    token = gateway.issue_token({"id": "student-1", "email": "student@example.edu"})
    response = client.post(
        "/discover/ideas",
        json={"niche": "niche_1", "approve_budget": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["evidence"][0]["evidence_id"] == "new-card#c0"


def test_phase9_discover_validates_survivors_and_returns_rankable_verdicts(
    client, monkeypatch
):
    async def fake_call(_base, method, path, *, json_body=None, params=None):
        if method == "GET" and path == "/users/student-1/profile":
            return {
                "skills": ["python"],
                "hours_per_week": 5,
                "weeks_available": 8,
                "team_size": 1,
                "compute": "laptop",
                "goal": "portfolio",
            }
        if method == "GET" and path == "/niches":
            return {"niches": [{"id": "niche_1", "name": "Research Tools"}]}
        if method == "GET" and path == "/gaps":
            return {
                "gaps": [
                    {
                        "gap_id": "gap_1",
                        "niche": "niche_1",
                        "description": "Interview scheduling is difficult",
                        "evidence_ids": ["card-1#c0"],
                        "strength": 2,
                    }
                ]
            }
        if method == "POST" and path == "/evidence/resolve":
            return {
                "evidence": [
                    {
                        "evidence_id": "card-1#c0",
                        "card_id": "card-1",
                        "quote": "Research interviews are difficult",
                        "url": "https://example.org/one",
                        "source": "hn",
                    }
                ]
            }
        if method == "POST" and path == "/discover":
            return {
                "state": "ready_for_validation",
                "results": [
                    {
                        "id": "candidate-1",
                        "title": "Research Interview Planner",
                        "description": "Plan interviews for student researchers.",
                        "target_user": "Student researchers",
                        "gap_id": "gap_1",
                        "evidence_ids": ["card-1#c0"],
                        "estimated_hours": 20,
                        "skills": ["python"],
                        "profile_fit": 2,
                        "validation_required": True,
                    }
                ],
            }
        if method == "POST" and path == "/validate":
            assert json_body["stream"] is False
            assert json_body["audience"] == "Student researchers"
            return {"run_id": "validation-1", "state": "needs_answer"}
        if method == "POST" and path == "/runs/validation-1/answer":
            assert json_body["answer"] == "20"
            return {
                "run_id": "validation-1",
                "idea_id": "idea-1",
                "state": "done",
                "verdict": {"verdict": "GO", "score": 75, "confidence": 0.8},
            }
        raise AssertionError((method, path, params))

    monkeypatch.setattr(gateway, "call_service", fake_call)
    monkeypatch.setattr(
        gateway,
        "market_cards",
        lambda: [
            {
                "id": "card-1",
                "text": "Research interviews are difficult",
                "url": "https://example.org/one",
                "name": "One",
            },
        ],
    )
    token = gateway.issue_token({"id": "student-1", "email": "student@example.edu"})
    response = client.post(
        "/discover/ideas",
        json={"niche": "research", "approve_budget": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200, response.text
    candidate = response.json()["results"][0]
    assert candidate["validation_required"] is False
    assert candidate["idea_id"] == "idea-1"
    assert candidate["verdict"]["verdict"] == "GO"


def test_phase9_discover_requires_explicit_model_budget_approval(client):
    token = gateway.issue_token({"id": "student-1", "email": "student@example.edu"})
    response = client.post(
        "/discover/ideas",
        json={"niche": "research", "approve_budget": False},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 402


def test_gateway_can_continue_an_interrupted_owned_validate_run(client, monkeypatch):
    async def fake_call(base, method, path, *, json_body=None, params=None):
        assert base == gateway.ORCHESTRATOR_URL
        assert method == "POST" and path == "/runs/run-1/continue"
        assert json_body == {"user_id": "student-1"}
        return {"run_id": "run-1", "phase": "CARD", "state": "done"}

    monkeypatch.setattr(gateway, "call_service", fake_call)
    token = gateway.issue_token({"id": "student-1", "email": "student@example.edu"})
    response = client.post(
        "/runs/run-1/continue", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["phase"] == "CARD"


def test_run_state_is_not_visible_to_another_account(client):
    gateway.save_run_state(
        "private-run",
        {"run_id": "private-run", "user_id": "student-1", "state": "done"},
    )
    other = gateway.issue_token({"id": "student-2", "email": "other@example.edu"})
    response = client.get(
        "/runs/private-run", headers={"Authorization": f"Bearer {other}"}
    )
    assert response.status_code == 404


def test_whatif_proposal_can_be_applied_as_a_revalidated_version(client, monkeypatch):
    history = [
        {"idea_id": "idea-1", "version": 1, "body": {"run_id": "run-1"}, "verdicts": []}
    ]

    async def fake_call(_base, method, path, *, json_body=None, params=None):
        if method == "GET" and path == "/users/student-1/ideas/idea-1/versions":
            return history
        if method == "POST" and path == "/whatif":
            return {
                "change": "Raise demand_pain by +1 to 4",
                "new_score": 72,
                "new_verdict": "GO",
            }
        if method == "POST" and path == "/runs/run-1/recompute":
            assert json_body["answer"] == "Raise demand_pain by +1 to 4"
            history.insert(
                0,
                {
                    "idea_id": "idea-1",
                    "version": 2,
                    "body": {"run_id": "run-2"},
                    "verdicts": [],
                },
            )
            return {"run_id": "run-2", "state": "done", "verdict": {"verdict": "GO"}}
        raise AssertionError((method, path, params))

    monkeypatch.setattr(gateway, "call_service", fake_call)
    gateway.save_run_state(
        "run-1",
        {
            "run_id": "run-1",
            "user_id": "student-1",
            "phase": "CARD",
            "evaluation": {"idea_id": "idea-1", "run_id": "run-1"},
        },
    )
    token = gateway.issue_token({"id": "student-1", "email": "student@example.edu"})
    response = client.post(
        "/ideas/idea-1/whatif",
        json={"change": "Raise demand_pain by +1 to 4", "apply": True},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["applied"] is True
    assert response.json()["version"] == 2


def test_challenge_on_abstained_dimension_returns_missing_evidence(client, monkeypatch):
    async def fake_call(_base, method, path, *, json_body=None, params=None):
        if method == "GET" and path == "/users/student-1/ideas/idea-1/versions":
            return [{"idea_id": "idea-1", "version": 1, "body": {"run_id": "run-1"}}]
        raise AssertionError((method, path, json_body, params))

    monkeypatch.setattr(gateway, "call_service", fake_call)
    gateway.save_run_state(
        "run-1",
        {
            "run_id": "run-1",
            "user_id": "student-1",
            "phase": "CARD",
            "results": [],
            "evaluation": {
                "scores": [
                    {
                        "dimension": "demand_pain",
                        "evidence_ids": [],
                        "abstained": True,
                    }
                ]
            },
        },
    )
    token = gateway.issue_token({"id": "student-1", "email": "student@example.edu"})
    response = client.post(
        "/ideas/idea-1/challenge",
        json={"dimension": "demand_pain", "claim": "The demand score has no evidence."},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "insufficient_evidence"
    assert "no cited evidence" in response.json()["message"].lower()
