import httpx
import pytest
import fakeredis

from services.kb.src import main
from services.kb.tests.test_retrieval import card, index


class FixedReranker:
    def score(self, pairs):
        return [1.0] * len(pairs)


@pytest.mark.asyncio
async def test_search_returns_validated_citations_and_rejects_bad_date_range(
    monkeypatch,
):
    retrieval = index([card("Map hosting", "hn", "maps", "2026-09-01")])
    monkeypatch.setattr(main, "retrieval", lambda: retrieval)
    monkeypatch.setattr(main, "reranker", FixedReranker())
    monkeypatch.delenv("REDIS_URL", raising=False)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main.app), base_url="http://test"
    ) as client:
        response = await client.post("/search", json={"query": "map hosting", "k": 3})
        invalid = await client.post(
            "/search",
            json={
                "query": "map hosting",
                "filters": {"date_from": "2026-10-01", "date_to": "2026-09-01"},
            },
        )
    assert response.status_code == 200
    assert response.json()["cache_status"] == "bypass"
    evidence = response.json()["evidence"][0]
    assert evidence["card_id"] == "card_map hosting"
    assert evidence["evidence_id"] == "card_map hosting#c0"
    assert evidence["url"] == "https://example.org/Map%20hosting"
    assert invalid.status_code == 422


@pytest.mark.asyncio
async def test_second_search_uses_versioned_redis_cache(monkeypatch):
    retrieval = index([card("Map hosting", "hn", "maps", "2026-09-01")])
    cache = fakeredis.FakeRedis()
    monkeypatch.setattr(main, "retrieval", lambda: retrieval)
    monkeypatch.setattr(main, "reranker", FixedReranker())
    monkeypatch.setattr(main.redis.Redis, "from_url", lambda *args, **kwargs: cache)
    monkeypatch.setenv("REDIS_URL", "redis://test")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main.app), base_url="http://test"
    ) as client:
        first = await client.post("/search", json={"query": "map hosting"})
        second = await client.post("/search", json={"query": "map hosting"})
    assert first.status_code == second.status_code == 200
    assert first.json()["cache_status"] == "miss"
    assert second.json()["cache_status"] == "hit"
    assert first.json()["cache_hit"] is False
    assert second.json()["cache_hit"] is True


@pytest.mark.asyncio
async def test_resolve_evidence_returns_exact_live_chunks_and_omits_unknown_ids(
    monkeypatch,
):
    retrieval = index([card("Offline queue", "github", "offline", "2026-09-01")])
    monkeypatch.setattr(main, "retrieval", lambda: retrieval)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main.app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/evidence/resolve",
            json={"evidence_ids": ["card_offline queue#c0", "unknown#c0"]},
        )
    assert response.status_code == 200
    assert response.json()["evidence"] == [
        {
            "evidence_id": "card_offline queue#c0",
            "card_id": "card_offline queue",
            "quote": retrieval.by_id["card_offline queue#c0"][1],
            "source": "github",
            "url": "https://example.org/Offline%20queue",
        }
    ]
