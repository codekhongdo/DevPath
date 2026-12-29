"""API nháp phiên học: đọc/lưu state của một unit (không tính bằng chứng)."""

from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import SessionDraft, Unit, utcnow
from app.schemas import DraftState, ErrorResponse, SessionDraftResponse

router = APIRouter(prefix="/api/sessions", tags=["sessions"])

DEFAULT_DRAFT_STATE = {
    "stage": "probe",
    "probe_answer": "",
    "learn_note": "",
    "probe_done": False,
    "learn_done": False,
}


def _error(status_code: int, code: str, message: str, detail: Any | None = None) -> JSONResponse:
    error: dict[str, Any] = {"code": code, "message": message}
    if detail is not None:
        error["detail"] = detail
    return JSONResponse(status_code=status_code, content={"error": error})


def _unit_not_found(unit_id: str) -> JSONResponse:
    return _error(
        404,
        "unit_not_found",
        f"Không tìm thấy unit '{unit_id}'.",
    )


def _invalid_draft(detail: Any) -> JSONResponse:
    return _error(
        422,
        "invalid_draft",
        "Dữ liệu nháp không hợp lệ.",
        detail=detail,
    )


def _validation_detail(exc: ValidationError) -> list[dict[str, Any]]:
    return [
        {
            "loc": [str(part) for part in err["loc"]],
            "msg": err["msg"],
            "type": err["type"],
        }
        for err in exc.errors(include_url=False, include_context=False)
    ]


def _to_response(state: DraftState, updated_at: datetime | None) -> SessionDraftResponse:
    return SessionDraftResponse(
        **state.model_dump(),
        updated_at=updated_at,
    )


def _parse_stored_state(raw: Any) -> DraftState | None:
    try:
        return DraftState.model_validate(raw)
    except (ValidationError, TypeError):
        return None


def _next_timestamp(now: datetime, previous: datetime | None) -> datetime:
    # Đảm bảo updated_at tăng nghiêm ngặt mỗi lần ghi, kể cả khi đồng hồ
    # hệ điều hành có độ phân giải thô hoặc 2 lần ghi rơi cùng một tick.
    if previous is not None and now <= previous:
        return previous + timedelta(microseconds=1)
    return now


@router.get(
    "/{unit_id}/draft",
    response_model=SessionDraftResponse,
    responses={404: {"model": ErrorResponse}},
)
def get_draft(
    unit_id: str, db: Session = Depends(get_db)
) -> SessionDraftResponse | JSONResponse:
    if db.get(Unit, unit_id) is None:
        return _unit_not_found(unit_id)

    draft = db.get(SessionDraft, unit_id)
    if draft is None:
        return SessionDraftResponse(**DEFAULT_DRAFT_STATE, updated_at=None)

    state = _parse_stored_state(draft.state_json)
    if state is None:
        # Row cũ/sai schema (vd từ M2): GET không ghi/xoá DB, coi như chưa có nháp;
        # lần PUT hợp lệ sau sẽ ghi đè state mới.
        return SessionDraftResponse(**DEFAULT_DRAFT_STATE, updated_at=None)
    return _to_response(state, draft.updated_at)


@router.put(
    "/{unit_id}/draft",
    response_model=SessionDraftResponse,
    responses={
        404: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
async def put_draft(
    unit_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> SessionDraftResponse | JSONResponse:
    if db.get(Unit, unit_id) is None:
        return _unit_not_found(unit_id)

    try:
        payload = await request.json()
    except (ValueError, UnicodeDecodeError):
        return _invalid_draft(
            [{"loc": [], "msg": "Body phải là JSON hợp lệ.", "type": "json_invalid"}]
        )

    try:
        state = DraftState.model_validate(payload)
    except ValidationError as exc:
        return _invalid_draft(_validation_detail(exc))

    state_json = state.model_dump()
    now = utcnow()
    draft = db.get(SessionDraft, unit_id)
    if draft is None:
        draft = SessionDraft(
            unit_id=unit_id,
            state_json=state_json,
            updated_at=now,
        )
        db.add(draft)
        try:
            db.commit()
        except IntegrityError:
            # Hai PUT đồng thời cùng tạo dòng cho 1 unit: rollback và cập nhật dòng đã có.
            db.rollback()
            draft = db.get(SessionDraft, unit_id)
            if draft is None:
                raise
            draft.state_json = state_json
            draft.updated_at = _next_timestamp(now, draft.updated_at)
            db.commit()
    else:
        draft.state_json = state_json
        draft.updated_at = _next_timestamp(now, draft.updated_at)
        db.commit()
    db.refresh(draft)

    return _to_response(state, draft.updated_at)
