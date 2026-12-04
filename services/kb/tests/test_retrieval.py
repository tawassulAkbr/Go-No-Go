from datetime import date
from uuid import uuid5, NAMESPACE_URL

from contracts import Card
from qdrant_client import QdrantClient, models

from jobs.ingestion.ingestion import vector as ingestion_vector
from services.kb.src.retrieval import COLLECTION, Retrieval, vector


def card(name, source, niche, day):
    return Card(
        id="card_" + name.lower(), name=name, summary=name, problem=name,
        customer="developers", niche_tags=[niche], stage="unknown",
        funding_usd=None, source=source, url=f"https://example.org/{name}",
        published_at=date.fromisoformat(day), fetched_at=date.fromisoformat(day),
        text=name,
    )


def index(cards):
    client = QdrantClient(":memory:")
    client.create_collection(COLLECTION, vectors_config=models.VectorParams(size=512, distance=models.Distance.COSINE))
    points = []
    for item in cards:
        chunk_id = item.id + "#c0"
        points.append(models.PointStruct(
            id=str(uuid5(NAMESPACE_URL, chunk_id)), vector=vector(item.text),
            payload={"chunk_id": chunk_id, "card_id": item.id, "source": item.source,
                     "niche": item.niche_tags, "published_at": item.published_at.isoformat()},
        ))
    client.upsert(COLLECTION, points)
    return Retrieval(cards, client)


def test_embedding_matches_ingestion_and_hybrid_cites_cards():
    cards = [card("Embroidery software", "hn", "craft", "2026-09-01"),
             card("Finance tracker", "crates", "finance", "2026-10-01")]
    retrieval = index(cards)
    assert vector("Embroidery software") == ingestion_vector("Embroidery software")
    result = retrieval.search("embroidery", 2, {}, mode="hybrid")
    assert result[0]["card_id"] == cards[0].id
    assert result[0]["evidence_id"] == cards[0].id + "#c0"
    assert result[0]["url"] == str(cards[0].url)


def test_filters_apply_to_both_retrieval_legs():
    cards = [card("Embroidery software", "hn", "craft", "2026-09-01"),
             card("Embroidery machine", "crates", "craft", "2026-10-01")]
    retrieval = index(cards)
    filters = {"source": "crates", "niche": "craft", "date_from": date(2026, 10, 1)}
    assert [r["card_id"] for r in retrieval.search("embroidery", 10, filters)] == [cards[1].id]
    assert retrieval.search("embroidery", 10, {**filters, "date_to": date(2026, 9, 1)}) == []


def test_stats_reports_coverage_and_freshness():
    result = Retrieval([card("Embroidery", "hn", "craft", "2020-01-01")]).stats()
    assert result["cards"] == 1
    assert result["sources"] == {"hn": 1}
    assert result["stale_percent"] == 100
    assert result["niches_below_minimum"] == ["craft"]
