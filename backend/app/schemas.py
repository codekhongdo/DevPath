"""Pydantic request/response schemas cho DevPath API."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

LearningStatus = Literal[
    "placed_out",
    "evidenced",
    "in_progress",
    "debt",
    "proposed",
    "not_started",
]


class UnitSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    module: str
    order_hint: int
    title: str
    summary: str
    domain: str
    target_level: int
    prereq_ids: list[str]
    status: str
    current_level: int = 0
    last_observed_at: datetime | None = None
    learning_status: LearningStatus = "not_started"


class PrereqRef(BaseModel):
    id: str
    title: str
    target_level: int


class LearnBrief(BaseModel):
    why: str
    key_points: list[str]
    self_questions: list[str]


class UnitDetail(UnitSummary):
    prereqs: list[PrereqRef]
    probe: str | None = None
    learn: LearnBrief | None = None


DraftStage = Literal["probe", "learn", "prove", "commit"]


class DraftState(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    stage: DraftStage
    probe_answer: str
    learn_note: str
    probe_done: bool
    learn_done: bool


class SessionDraftResponse(DraftState):
    updated_at: datetime | None = None


class ErrorDetail(BaseModel):
    code: str
    message: str
    detail: Any | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
