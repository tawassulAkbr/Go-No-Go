"""Internal knowledge-base API. Public traffic enters through the gateway."""

import json
import os
from datetime import date
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Literal

import redis
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from qdrant_client import QdrantClient
from contracts import Card
from foundation import connect
from tracing import instrument_fastapi

from .retrieval import Retrieval, load_cards

SNAPSHOT = (
    Path(os.environ["SNAPSHOT_PATH"])
    if os.getenv("SNAPSHOT_PATH")
    else Path(__file__).resolve().parents[3] / "data/snapshot/cards.jsonl.gz"
)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Filters(StrictModel):
    source: str | None = None
    niche: str | None = None
    date_from: date | None = None
    date_to: date | None = None


class SearchRequest(StrictModel):
    query: str = Field(min_length=2, max_length=500)
    k: int = Field(default=10, ge=1, le=50)
    filters: Filters = Field(default_factory=Filters)


class EvidenceItem(StrictModel):
    evidence_id: str
    card_id: str
    quote: str
    source: str
    url: str
    retrieved_at: str
    score: float


class SearchResponse(StrictModel):
    evidence: list[EvidenceItem]
    kb_version: str
    cache_hit: bool
    cache_status: Literal["hit", "miss", "bypass"]


class EvidenceResolveRequest(StrictModel):
    evidence_ids: list[str] = Field(min_length=1, max_length=300)


class ResolvedEvidence(StrictModel):
    evidence_id: str
    card_id: str
    quote: str
    source: str
    url: str


class EvidenceResolveResponse(StrictModel):
    evidence: list[ResolvedEvidence]


class StatsResponse(StrictModel):
    cards: int = Field(ge=0)
    sources: dict[str, int]
    niches: dict[str, int]
    oldest_fetched_at: str | None
    newest_fetched_at: str | None
    newest_by_source: dict[str, str]
    stale_percent: float = Field(ge=0, le=100)
    niches_below_minimum: list[str]
    kb_version: str


class CrossEncoder:
    """Lazy loading avoids downloading the model during tests and health checks."""

    def __init__(self):
        self._model = None
        self._lock = Lock()

    def score(self, pairs: list[tuple[str, str]]) -> list[float]:
        with self._lock:
            if self._model is None:
                from fastembed.rerank.cross_encoder import TextCrossEncoder

                self._model = TextCrossEncoder(
                    "Xenova/ms-marco-MiniLM-L-6-v2",
                    cache_dir=os.getenv("FASTEMBED_CACHE_PATH"),
                )
            return list(self._model.rerank(pairs[0][0], [text for _, text in pairs]))


@lru_cache(maxsize=1)
def retrieval() -> Retrieval:
    qdrant = (
        QdrantClient(url=os.environ["QDRANT_URL"], timeout=15)
        if os.getenv("QDRANT_URL")
        else None
    )
    if os.getenv("POSTGRES_PASSWORD") or os.getenv("DATABASE_URL"):
        with connect() as db:
            cards = [
                Card.model_validate(row["card"])
                for row in db.execute("SELECT card FROM cards ORDER BY id")
            ]
    else:
        cards = load_cards(SNAPSHOT)
    return Retrieval(cards, qdrant)


reranker = CrossEncoder()
app = FastAPI(title="Knowledge Base", version="1.0")


@app.get("/health")
def health():
    return {"status": "ok", "service": "kb"}


@app.get("/ready")
def ready():
    try:
        index = retrieval()
        if index.qdrant is None or not index.qdrant.collection_exists("idea_cards_v1"):
            raise RuntimeError("Qdrant index unavailable")
        return {"status": "ready", "cards": len(index.cards)}
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Knowledge base unavailable: {type(exc).__name__}"
        ) from exc


@app.get("/stats", response_model=StatsResponse)
def stats():
    try:
        return retrieval().stats()
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Snapshot unavailable: {type(exc).__name__}"
        ) from exc


@app.post("/refresh")
def refresh():
    retrieval.cache_clear()
    return {"cards": len(retrieval().cards), "kb_version": retrieval().version}


@app.post("/evidence/resolve", response_model=EvidenceResolveResponse)
def resolve_evidence(request: EvidenceResolveRequest):
    index = retrieval()
    evidence = []
    for evidence_id in dict.fromkeys(request.evidence_ids):
        match = index.by_id.get(evidence_id)
        if match is None:
            continue
        card, quote = match
        evidence.append(
            ResolvedEvidence(
                evidence_id=evidence_id,
                card_id=card.id,
                quote=quote,
                source=card.source,
                url=str(card.url),
            )
        )
    return EvidenceResolveResponse(evidence=evidence)


@app.post("/search", response_model=SearchResponse)
def search(request: SearchRequest):
    if (
        request.filters.date_from
        and request.filters.date_to
        and request.filters.date_from > request.filters.date_to
    ):
        raise HTTPException(status_code=422, detail="date_from must not exceed date_to")
    try:
        index = retrieval()
        key = "kb:" + index.version + ":" + request.model_dump_json()
        cache = (
            redis.Redis.from_url(os.environ["REDIS_URL"], socket_timeout=1)
            if os.getenv("REDIS_URL")
            else None
        )
        try:
            cached = cache.get(key) if cache else None
        except redis.RedisError:
            cache = None
            cached = None
        if cached:
            return SearchResponse.model_validate(
                {**json.loads(cached), "cache_hit": True, "cache_status": "hit"}
            )
        evidence = index.search(
            request.query,
            request.k,
            request.filters.model_dump(),
            mode="reranked",
            reranker=reranker,
        )
        result = SearchResponse(
            evidence=[EvidenceItem.model_validate(item) for item in evidence],
            kb_version=index.version,
            cache_hit=False,
            cache_status="miss" if cache is not None else "bypass",
        )
        if cache:
            try:
                cache.setex(key, 600, result.model_dump_json())
            except redis.RedisError:
                pass
        return result
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Search unavailable: {type(exc).__name__}"
        ) from exc


instrument_fastapi(app, "kb")
