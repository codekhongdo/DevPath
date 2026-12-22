"""Pydantic request/response schemas cho DevPath API."""

from typing import Any

from pydantic import BaseModel, ConfigDict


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


class PrereqRef(BaseModel):
    id: str
    title: str
    target_level: int


class UnitDetail(UnitSummary):
    prereqs: list[PrereqRef]


class ErrorDetail(BaseModel):
    code: str
    message: str
    detail: Any | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail
