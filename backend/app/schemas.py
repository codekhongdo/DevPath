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


TaskKind = Literal["explain", "read_code", "write_snippet"]


class ProveCriterion(BaseModel):
    id: str
    level: int
    statement: str


class ProveTask(BaseModel):
    id: str
    kind: TaskKind
    prompt: str
    criteria: list[ProveCriterion]


class ProveAnswersRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    answers: dict[str, str]


class ProveSubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    attempt_id: int
    answers: dict[str, str]


class ProveAttempt(BaseModel):
    id: int
    attempt_no: int
    status: str
    tasks: list[ProveTask]
    answers: dict[str, str]
    result: dict[str, Any] | None
    created_at: datetime
    graded_at: datetime | None


class ProveCurrentResponse(BaseModel):
    attempt: ProveAttempt | None


class ProveAttemptResponse(BaseModel):
    attempt: ProveAttempt


class ProveSavedResponse(BaseModel):
    saved: bool
