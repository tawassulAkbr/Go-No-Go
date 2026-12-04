"""Internal niche and trend analyst API."""

import gzip
import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from contracts import Card
from fastapi import FastAPI, HTTPException, Query
from foundation import connect
from pydantic import BaseModel, ConfigDict, Field
from tracing import instrument_fastapi

from .analysis import recompute as analyse

SNAPSHOT = (
    Path(os.environ["SNAPSHOT_PATH"])
    if os.getenv("SNAPSHOT_PATH")
    else Path(__file__).resolve().parents[3] / "data/snapshot/cards.jsonl.gz"
)
app = FastAPI(title="Niche Analyst", version="1.0")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Niche(StrictModel):
    id: str
    name: str
    size: int = Field(ge=0)
    trend_slope: float
    trend_label: Literal["rising", "flat", "saturated"]


class Month(StrictModel):
    month: str
    launches: int = Field(ge=0)
    mentions: int = Field(ge=0)


class Trend(StrictModel):
    niche_id: str
    as_of: str | None = None
    months: list[Month]
    mentions_available: bool = False
    trend_label: Literal["rising", "flat", "saturated"] | None = None
    trend_slope: float | None = None


class Gap(StrictModel):
    gap_id: str
    niche: str
    description: str
    evidence_ids: list[str] = Field(min_length=2)
    strength: int = Field(ge=2)


class NichesResponse(StrictModel):
    niches: list[Niche]
    cards: int = Field(ge=0)


class GapsResponse(StrictModel):
    gaps: list[Gap]


def load_cards() -> list[Card]:
    if os.getenv("POSTGRES_PASSWORD") or os.getenv("DATABASE_URL"):
        with connect() as db:
            return [
                Card.model_validate(row["card"])
                for row in db.execute("SELECT card FROM cards ORDER BY id")
            ]
    with gzip.open(SNAPSHOT, "rt", encoding="utf-8") as stream:
        return [Card.model_validate_json(line) for line in stream if line.strip()]


@lru_cache(maxsize=1)
def state() -> dict:
    return analyse(load_cards())


@app.get("/health")
def health():
    return {"status": "ok", "service": "analyst"}


@app.get("/ready")
def ready():
    try:
        data = state()
        return {"status": "ready", "cards": data["cards"]}
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Analyst unavailable: {type(exc).__name__}"
        ) from exc


@app.get("/niches", response_model=NichesResponse)
def niches():
    return {"niches": state()["niches"], "cards": state()["cards"]}


@app.get("/niches/{niche_id}/trend", response_model=Trend)
def trend(niche_id: str):
    result = state()["trends"].get(niche_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Unknown niche")
    return result


@app.get("/gaps", response_model=GapsResponse)
def gaps(niche: str | None = Query(default=None, max_length=80)):
    if niche and niche not in state()["trends"]:
        raise HTTPException(status_code=404, detail="Unknown niche")
    return {
        "gaps": [gap for gap in state()["gaps"] if not niche or gap["niche"] == niche]
    }


@app.post("/recompute")
def recompute():
    state.cache_clear()
    return {"cards": state()["cards"], "niches": len(state()["niches"])}


instrument_fastapi(app, "analyst")
