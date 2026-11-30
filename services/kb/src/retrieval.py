"""Snapshot-backed keyword retrieval fused with the ingestion Qdrant index."""

import gzip
import hashlib
import math
import re
from datetime import date, datetime, timezone
from pathlib import Path

from contracts import Card
from qdrant_client import QdrantClient, models
from rank_bm25 import BM25Okapi

COLLECTION = "idea_cards_v1"
DIMENSIONS = 512
TOKEN = re.compile(r"\w+")


def tokenize(text: str) -> list[str]:
    return TOKEN.findall(text.casefold())


def vector(text: str) -> list[float]:
    """Match the version-one feature hashing used by the ingestion job."""
    values = [0.0] * DIMENSIONS
    for token in tokenize(text):
        digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
        values[int.from_bytes(digest, "big") % DIMENSIONS] += 1 if digest[0] & 1 else -1
    norm = math.sqrt(sum(value * value for value in values)) or 1
    return [value / norm for value in values]


def load_cards(path: Path) -> list[Card]:
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return [Card.model_validate_json(line) for line in stream if line.strip()]


def chunk_rows(cards: list[Card]) -> list[tuple[Card, str, str]]:
    rows = []
    for card in cards:
        words = card.text.split()
        for number, start in enumerate(range(0, len(words), 240)):
            rows.append(
                (card, f"{card.id}#c{number}", " ".join(words[start : start + 240]))
            )
    return rows


def _as_date(value: date | datetime | None) -> date | None:
    return value.date() if isinstance(value, datetime) else value


class Retrieval:
    def __init__(self, cards: list[Card], qdrant: QdrantClient | None = None):
        self.cards = cards
        self.rows = chunk_rows(cards)
        self.by_id = {chunk_id: (card, quote) for card, chunk_id, quote in self.rows}
        self.bm25 = (
            BM25Okapi([tokenize(quote) or [""] for _, _, quote in self.rows])
            if self.rows
            else None
        )
        self.qdrant = qdrant
        self.version = hashlib.sha256(
            "\n".join(f"{card.id}:{card.fetched_at}" for card in cards).encode()
        ).hexdigest()[:16]

    @staticmethod
    def matches(card: Card, filters: dict) -> bool:
        published = _as_date(card.published_at)
        return (
            (not filters.get("source") or card.source == filters["source"])
            and (not filters.get("niche") or filters["niche"] in card.niche_tags)
            and (
                not filters.get("date_from")
                or (published is not None and published >= filters["date_from"])
            )
            and (
                not filters.get("date_to")
                or (published is not None and published <= filters["date_to"])
            )
        )

    def keyword(self, query: str, filters: dict, limit: int = 30) -> list[str]:
        if not self.bm25:
            return []
        scores = self.bm25.get_scores(tokenize(query))
        ranked = sorted(range(len(self.rows)), key=lambda i: (-scores[i], i))
        return [
            self.rows[i][1]
            for i in ranked
            if scores[i] > 0 and self.matches(self.rows[i][0], filters)
        ][:limit]

    def dense(self, query: str, filters: dict, limit: int = 30) -> list[str]:
        if self.qdrant is None:
            raise RuntimeError("Vector index is not configured")
        conditions = []
        if filters.get("source"):
            conditions.append(
                models.FieldCondition(
                    key="source", match=models.MatchValue(value=filters["source"])
                )
            )
        if filters.get("niche"):
            conditions.append(
                models.FieldCondition(
                    key="niche", match=models.MatchValue(value=filters["niche"])
                )
            )
        if filters.get("date_from") or filters.get("date_to"):
            conditions.append(
                models.FieldCondition(
                    key="published_at",
                    range=models.DatetimeRange(
                        gte=filters["date_from"].isoformat()
                        if filters.get("date_from")
                        else None,
                        lte=filters["date_to"].isoformat() + "T23:59:59Z"
                        if filters.get("date_to")
                        else None,
                    ),
                )
            )
        points = self.qdrant.query_points(
            COLLECTION,
            query=vector(query),
            limit=limit * 5,
            query_filter=models.Filter(must=conditions) if conditions else None,
        ).points
        return [
            str(point.payload["chunk_id"])
            for point in points
            if point.payload
            and point.payload.get("chunk_id") in self.by_id
            and self.matches(self.by_id[str(point.payload["chunk_id"])][0], filters)
        ][:limit]

    def search(
        self, query: str, k: int, filters: dict, mode: str = "hybrid", reranker=None
    ) -> list[dict]:
        dense = (
            self.dense(query, filters)
            if mode in ("vector", "hybrid", "reranked")
            else []
        )
        keyword = (
            self.keyword(query, filters)
            if mode in ("keyword", "hybrid", "reranked")
            else []
        )
        scores: dict[str, float] = {}
        for ranking in (dense, keyword):
            for rank, chunk_id in enumerate(ranking):
                scores[chunk_id] = scores.get(chunk_id, 0) + 1 / (60 + rank + 1)
        candidates = sorted(scores, key=lambda cid: (-scores[cid], cid))[:30]
        final_scores = scores
        if mode == "reranked" and reranker and candidates:
            pairs = [(query, self.by_id[cid][1]) for cid in candidates]
            rerank_scores = dict(zip(candidates, reranker.score(pairs)))
            candidates.sort(key=lambda cid: (-rerank_scores[cid], -scores[cid], cid))
            final_scores = rerank_scores
        now = datetime.now(timezone.utc).isoformat()
        return [
            dict(
                evidence_id=cid,
                card_id=self.by_id[cid][0].id,
                quote=self.by_id[cid][1],
                source=self.by_id[cid][0].source,
                url=str(self.by_id[cid][0].url),
                retrieved_at=now,
                score=round(float(final_scores[cid]), 6),
            )
            for cid in candidates[:k]
        ]

    def stats(self, stale_days: int = 90, minimum: int = 10) -> dict:
        from collections import Counter

        source = Counter(card.source for card in self.cards)
        niche = Counter(tag for card in self.cards for tag in card.niche_tags)
        fetched = [_as_date(card.fetched_at) for card in self.cards]
        newest_by_source = {}
        by_source = {}
        for card in self.cards:
            by_source.setdefault(card.source, []).append(_as_date(card.fetched_at))
        newest_by_source = {
            name: max(dates).isoformat() for name, dates in sorted(by_source.items())
        }
        today = datetime.now(timezone.utc).date()
        stale = sum((today - day).days > stale_days for day in fetched)
        return dict(
            cards=len(self.cards),
            sources=dict(source),
            niches=dict(niche),
            oldest_fetched_at=min(fetched).isoformat() if fetched else None,
            newest_fetched_at=max(fetched).isoformat() if fetched else None,
            newest_by_source=newest_by_source,
            stale_percent=round(100 * stale / len(fetched), 2) if fetched else 0,
            niches_below_minimum=sorted(
                tag for tag, count in niche.items() if count < minimum
            ),
            kb_version=self.version,
        )
