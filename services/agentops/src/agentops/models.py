"""Validated AgenticOps records accepted from internal services."""

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeFloat,
    NonNegativeInt,
    field_validator,
    model_validator,
)


class TraceRecord(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    run_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._-]+$")
    step_id: NonNegativeInt = 0
    parent_step: NonNegativeInt | None = None
    agent: str = Field(min_length=1, max_length=80)
    step: str | None = Field(default=None, max_length=128)
    kind: Literal["tool_call", "llm_call", "decision"] = "decision"
    tool: str | None = Field(default=None, max_length=128)
    input: Any = None
    output: Any = None
    tokens_in: NonNegativeInt = 0
    tokens_out: NonNegativeInt = 0
    cost_usd: NonNegativeFloat = 0
    latency_ms: NonNegativeInt = 0
    retries: NonNegativeInt = 0
    model: str | None = Field(default=None, max_length=128)
    cache_hit: bool = False
    error: str | None = Field(default=None, max_length=300)
    ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @model_validator(mode="before")
    @classmethod
    def accept_legacy_trace_shape(cls, value: Any) -> Any:
        if isinstance(value, dict) and "step_id" not in value and "step" in value:
            value = {
                **value,
                "step_id": abs(hash((value.get("run_id"), value["step"]))) % (2**31),
            }
        return value

    @field_validator("ts", mode="before")
    @classmethod
    def parse_timestamp(cls, value: Any) -> Any:
        return datetime.now(timezone.utc) if value is None else value


class TraceBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    records: list[TraceRecord] = Field(min_length=1, max_length=500)


class IngestionDriftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    run_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._-]+$")
