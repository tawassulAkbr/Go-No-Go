import httpx
import json
from contextlib import nullcontext
from fastapi.testclient import TestClient
from foundation import connect
import scouts
from scouts import Plan
from services.scouts.src.main import app


def test_github_issue_search_plan_keeps_issue_kind():
    assert Plan(source="github", kind="issues", run_id="issue-plan").kind == "issues"


def test_github_issue_search_forwards_kind_without_database(monkeypatch):
    payloads = []

    def route(request):
        payloads.append(json.loads(request.content))
        return httpx.Response(200, json={
            "items": [{"name": "Offline notes request", "url": "https://github.com/example/repo/issues/1"}],
            "fetched_at": "2026-12-02", "cursor": None,
        })

    class Database:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def execute(self, *_):
            return None

    client = httpx.Client(base_url="http://tools", transport=httpx.MockTransport(route))
    monkeypatch.setattr(scouts.httpx, "Client", lambda **_: client)
    monkeypatch.setattr(scouts, "connect", Database)
    monkeypatch.setattr(scouts, "trace_step", lambda *_: nullcontext())
    result = scouts.collect(Plan(
        source="github", kind="issues", query="offline notes",
        run_id="github-issues-unit", limit=1,
    ))
    assert result["collected"] == 1
    assert payloads[0]["params"]["kind"] == "issues"


def test_on_demand_keeps_partial_result_and_budget_status(migrated_db, monkeypatch):
    calls = []

    def route(r):
        calls.append(r.url)
        if len(calls) > 1:
            return httpx.Response(402, json={"detail": "Run budget exceeded"})
        return httpx.Response(
            200,
            json=dict(
                items=[dict(name="tool", url="https://example.org/t")],
                fetched_at="2026-11-28",
                cursor=None,
            ),
        )

    client = httpx.Client(base_url="http://tools", transport=httpx.MockTransport(route))
    with TestClient(app) as api:
        monkeypatch.setattr(scouts.httpx, "Client", lambda **_: client)
        r = api.post("/scout", json=dict(source="hn", run_id="partial", limit=100))
    assert r.status_code == 402 and r.json()["detail"]["collected"] == 1
    assert all(r.host == "tools" and r.path == "/fetch" for r in calls)
    with connect() as db:
        assert db.execute("SELECT pending FROM raw_items").fetchone()["pending"]
        assert db.execute("SELECT error FROM ingestion_runs").fetchone()["error"]


def test_github_scout_can_search_issues_for_explicit_requests(migrated_db, monkeypatch):
    payloads = []

    def route(request):
        payloads.append(request.read().decode())
        return httpx.Response(200, json={
            "items": [{"name": "Offline notes request", "url": "https://github.com/example/repo/issues/1"}],
            "fetched_at": "2026-12-02", "cursor": None,
        })

    client = httpx.Client(base_url="http://tools", transport=httpx.MockTransport(route))
    with TestClient(app) as api:
        monkeypatch.setattr(scouts.httpx, "Client", lambda **_: client)
        response = api.post("/scout", json={
            "source": "github", "kind": "issues", "query": "offline notes",
            "run_id": "github-issues-test", "limit": 1,
        })
    assert response.status_code == 200
    assert '"kind":"issues"' in payloads[0]
