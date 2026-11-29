from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

DIMENSIONS = {
    "demand": ["demand_pain"],
    "competition": ["competition", "differentiation"],
    "feasibility": ["feasibility", "learning"],
    "risk": ["risk"],
}


class Rating(BaseModel):
    model_config = ConfigDict(extra="forbid")
    score: float = Field(ge=0, le=5)
    confidence: float = Field(ge=0, le=1)
    evidence_ids: list[str] = Field(min_length=1)
    reason: str = Field(min_length=1)


class Demand(BaseModel):
    demand_pain: Rating


class Competition(BaseModel):
    competition: Rating
    differentiation: Rating
    closest_product: str | None
    same_core_features: bool


class Feasibility(BaseModel):
    feasibility: Rating
    learning: Rating


class Risk(BaseModel):
    risk: Rating


SCHEMAS = {
    "demand": Demand,
    "competition": Competition,
    "feasibility": Feasibility,
    "risk": Risk,
}


class Task(BaseModel):
    group: Literal["demand", "competition", "feasibility", "risk"]
    run_id: str
    idea: str
    evidence: list[dict]
    profile: dict
    rubric_version: str = Field(default="v1", pattern=r"^v[1-9][0-9]*$")
    attempt: int = 0
    effort: float | None = Field(default=None, gt=0)
