"""API Prove: đọc attempt, sinh đề, autosave câu trả lời, chấm bài.

M5 chỉ dùng bảng `attempts` (kind=`prove`); không ghi `unit_evidence`, `debts`,
`detours` hay `session_drafts`.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.ai.errors import AiError
from app.ai.pipelines.grading import (
    CatalogUnitRef,
    InvalidSubmissionError,
    grade_submission,
)
from app.ai.pipelines.prove_tasks import (
    UnitContext,
    generate_prove_tasks,
)
from app.config import Settings, get_settings
from app.db import get_db
from app.models import Attempt, Unit, utcnow
from app.schemas import (
    ErrorResponse,
    ProveAnswersRequest,
    ProveAttempt,
    ProveAttemptResponse,
    ProveCurrentResponse,
    ProveSavedResponse,
    ProveSubmitRequest,
)
from app.services.session_content import SessionContentError, get_session_content

router = APIRouter(prefix="/api/sessions", tags=["prove"])


def _error(
    status_code: int, code: str, message: str, detail: Any | None = None
) -> JSONResponse:
    error: dict[str, Any] = {"code": code, "message": message}
    if detail is not None:
        error["detail"] = detail
    return JSONResponse(status_code=status_code, content={"error": error})


def get_ai_settings() -> Settings:
    """Dependency để test override cấu hình LLM (không đọc `.env` thật)."""
    return get_settings()


def _to_attempt(attempt: Attempt) -> ProveAttempt:
    tasks_payload = []
    for task in attempt.tasks_json or []:
        tasks_payload.append(
            {
                "id": task["id"],
                "kind": task["kind"],
                "prompt": task["prompt"],
                "criteria": [
                    {
                        "id": criterion["id"],
                        "level": criterion["level"],
                        "statement": criterion["statement"],
                    }
                    for criterion in task.get("criteria", [])
                ],
            }
        )
    return ProveAttempt(
        id=attempt.id,
        attempt_no=attempt.attempt_no,
        status=attempt.status,
        tasks=tasks_payload,
        answers=dict(attempt.answers_json or {}),
        result=attempt.result_json,
        created_at=attempt.created_at,
        graded_at=attempt.graded_at,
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


def _invalid_submission(
    message: str, detail: Any | None = None
) -> JSONResponse:
    return _error(422, "invalid_submission", message, detail=detail)


def _attempt_not_found(attempt_id: int) -> JSONResponse:
    return _error(
        404,
        "attempt_not_found",
        f"Không tìm thấy attempt Prove '{attempt_id}' của unit này.",
    )


def _attempt_not_in_progress(attempt: Attempt) -> JSONResponse:
    return _error(
        409,
        "attempt_not_in_progress",
        f"Attempt {attempt.id} đang ở trạng thái '{attempt.status}', không thể thay đổi.",
    )


def _ai_error_response(exc: AiError) -> JSONResponse:
    return _error(exc.status_code, exc.code, exc.message, detail=exc.detail)


def _get_prove_attempt(
    db: Session, unit_id: str, attempt_id: int
) -> Attempt | None:
    return db.scalar(
        select(Attempt).where(
            Attempt.id == attempt_id,
            Attempt.unit_id == unit_id,
            Attempt.kind == "prove",
        )
    )


def _find_in_progress(db: Session, unit_id: str) -> Attempt | None:
    return db.scalar(
        select(Attempt)
        .where(
            Attempt.unit_id == unit_id,
            Attempt.kind == "prove",
            Attempt.status == "in_progress",
        )
        .order_by(Attempt.attempt_no.desc())
    )


def _find_latest_graded(db: Session, unit_id: str) -> Attempt | None:
    return db.scalar(
        select(Attempt)
        .where(
            Attempt.unit_id == unit_id,
            Attempt.kind == "prove",
            Attempt.status == "graded",
        )
        .order_by(Attempt.attempt_no.desc())
    )


def _task_ids(attempt: Attempt) -> set[str]:
    return {
        task["id"]
        for task in (attempt.tasks_json or [])
        if isinstance(task, dict) and isinstance(task.get("id"), str)
    }


@router.get(
    "/{unit_id}/prove",
    response_model=ProveCurrentResponse,
    responses={404: {"model": ErrorResponse}},
)
def get_prove(
    unit_id: str, db: Session = Depends(get_db)
) -> ProveCurrentResponse | JSONResponse:
    if db.get(Unit, unit_id) is None:
        return _error(404, "unit_not_found", f"Không tìm thấy unit '{unit_id}'.")

    attempt = _find_in_progress(db, unit_id) or _find_latest_graded(db, unit_id)
    if attempt is None:
        return ProveCurrentResponse(attempt=None)
    return ProveCurrentResponse(attempt=_to_attempt(attempt))


@router.post(
    "/{unit_id}/prove/start",
    response_model=ProveAttemptResponse,
    responses={
        404: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def start_prove(
    unit_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_ai_settings),
) -> ProveAttemptResponse | JSONResponse:
    unit = db.get(Unit, unit_id)
    if unit is None:
        return _error(404, "unit_not_found", f"Không tìm thấy unit '{unit_id}'.")

    existing = _find_in_progress(db, unit_id)
    if existing is not None:
        return ProveAttemptResponse(attempt=_to_attempt(existing))

    try:
        content = get_session_content().get(unit_id)
    except SessionContentError as exc:
        return _error(
            500,
            "session_content_invalid",
            "Nội dung Session tĩnh trong seed không hợp lệ.",
            detail=exc.errors,
        )
    if content is None:
        return _error(
            500,
            "session_content_invalid",
            f"Không có nội dung Learn cho unit '{unit_id}'.",
        )

    graded_count = (
        db.scalar(
            select(func.count())
            .select_from(Attempt)
            .where(
                Attempt.unit_id == unit_id,
                Attempt.kind == "prove",
                Attempt.status == "graded",
            )
        )
        or 0
    )
    attempt_no = graded_count + 1

    unit_ctx = UnitContext(
        id=unit.id,
        title=unit.title,
        summary=unit.summary,
        domain=unit.domain,
        target_level=unit.target_level,
        module=unit.module,
    )
    try:
        generated = generate_prove_tasks(
            unit_ctx,
            content.learn,
            attempt_no=attempt_no,
            settings=settings,
        )
    except AiError as exc:
        return _ai_error_response(exc)
    except ValueError as exc:
        return _error(500, "internal_error", f"Không sinh được đề Prove: {exc}")

    attempt = Attempt(
        unit_id=unit_id,
        kind="prove",
        attempt_no=attempt_no,
        status="in_progress",
        tasks_json=generated.tasks,
        answers_json={},
        result_json={
            "model": generated.model,
            "prompt_version": generated.prompt_version,
        },
        created_at=utcnow(),
    )
    db.add(attempt)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raced = _find_in_progress(db, unit_id)
        if raced is not None:
            return ProveAttemptResponse(attempt=_to_attempt(raced))
        return _error(
            500,
            "internal_error",
            "Không lưu được attempt Prove do trùng dữ liệu.",
        )
    db.refresh(attempt)
    return ProveAttemptResponse(attempt=_to_attempt(attempt))


@router.put(
    "/{unit_id}/prove/{attempt_id}/answers",
    response_model=ProveSavedResponse,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
    },
)
async def save_prove_answers(
    unit_id: str,
    attempt_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> ProveSavedResponse | JSONResponse:
    if db.get(Unit, unit_id) is None:
        return _error(404, "unit_not_found", f"Không tìm thấy unit '{unit_id}'.")
    try:
        attempt_id_int = int(attempt_id)
    except ValueError:
        return _error(
            404,
            "attempt_not_found",
            f"Không tìm thấy attempt Prove '{attempt_id}' của unit này.",
        )
    if attempt_id_int <= 0:
        return _error(
            404,
            "attempt_not_found",
            f"Không tìm thấy attempt Prove '{attempt_id}' của unit này.",
        )

    # Đọc body trước khi kiểm tra/ghi DB: sau `await` không còn điểm nhường
    # event loop, tránh ghi đè attempt vừa được submit chuyển sang `graded`.
    try:
        payload = await request.json()
    except (ValueError, UnicodeDecodeError):
        return _invalid_submission(
            "Body phải là JSON hợp lệ.",
            [{"loc": [], "msg": "Body phải là JSON hợp lệ.", "type": "json_invalid"}],
        )
    try:
        body = ProveAnswersRequest.model_validate(payload)
    except ValidationError as exc:
        return _invalid_submission("Dữ liệu câu trả lời không hợp lệ.", _validation_detail(exc))

    attempt = _get_prove_attempt(db, unit_id, attempt_id_int)
    if attempt is None:
        return _attempt_not_found(attempt_id_int)
    if attempt.status != "in_progress":
        return _attempt_not_in_progress(attempt)

    task_ids = _task_ids(attempt)
    unknown = sorted(set(body.answers) - task_ids)
    if unknown:
        return _invalid_submission(
            "Có câu trả lời cho task không thuộc đề: " + ", ".join(unknown) + ".",
            [{"loc": ["answers"], "msg": "unknown task_id", "task_ids": unknown}],
        )

    attempt.answers_json = dict(body.answers)
    db.commit()
    return ProveSavedResponse(saved=True)


@router.post(
    "/{unit_id}/prove/submit",
    response_model=ProveAttemptResponse,
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        502: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
async def submit_prove(
    unit_id: str,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_ai_settings),
) -> ProveAttemptResponse | JSONResponse:
    unit = db.get(Unit, unit_id)
    if unit is None:
        return _error(404, "unit_not_found", f"Không tìm thấy unit '{unit_id}'.")

    try:
        payload = await request.json()
    except (ValueError, UnicodeDecodeError):
        return _invalid_submission(
            "Body phải là JSON hợp lệ.",
            [{"loc": [], "msg": "Body phải là JSON hợp lệ.", "type": "json_invalid"}],
        )
    try:
        body = ProveSubmitRequest.model_validate(payload)
    except ValidationError as exc:
        return _invalid_submission("Dữ liệu nộp bài không hợp lệ.", _validation_detail(exc))

    attempt = _get_prove_attempt(db, unit_id, body.attempt_id)
    if attempt is None:
        return _attempt_not_found(body.attempt_id)
    if attempt.status != "in_progress":
        return _attempt_not_in_progress(attempt)

    task_ids = _task_ids(attempt)
    missing = sorted(task_ids - set(body.answers))
    extra = sorted(set(body.answers) - task_ids)
    if missing:
        return _invalid_submission(
            "Thiếu câu trả lời cho task: " + ", ".join(missing) + ".",
            [{"loc": ["answers"], "msg": "missing task_id", "task_ids": missing}],
        )
    if extra:
        return _invalid_submission(
            "Có câu trả lời cho task không thuộc đề: " + ", ".join(extra) + ".",
            [{"loc": ["answers"], "msg": "unknown task_id", "task_ids": extra}],
        )
    empty = sorted(
        task_id
        for task_id, value in body.answers.items()
        if not isinstance(value, str) or not value.strip()
    )
    if empty:
        return _invalid_submission(
            "Câu trả lời cho task không được rỗng: " + ", ".join(empty) + ".",
            [{"loc": ["answers"], "msg": "empty answer", "task_ids": empty}],
        )

    catalog_units = db.scalars(select(Unit).where(Unit.status == "active")).all()
    catalog_refs = [CatalogUnitRef(id=row.id, title=row.title) for row in catalog_units]
    try:
        # Chấm bài gọi LLM đồng bộ: chạy ở threadpool để không chặn event loop.
        graded = await run_in_threadpool(
            grade_submission,
            attempt.tasks_json,
            dict(body.answers),
            current_unit_id=unit_id,
            catalog_units=catalog_refs,
            target_level=unit.target_level,
            settings=settings,
        )
    except InvalidSubmissionError as exc:
        return _invalid_submission(str(exc))
    except AiError as exc:
        return _ai_error_response(exc)
    except ValueError as exc:
        return _error(500, "internal_error", f"Không chấm được bài: {exc}")

    # Trong lúc chờ AI, attempt có thể đã được submit khác chấm xong.
    db.refresh(attempt)
    if attempt.status != "in_progress":
        return _attempt_not_in_progress(attempt)

    # Chỉ ghi DB khi chấm thành công: lỗi AI/cấu hình giữ nguyên attempt + answers cũ.
    attempt.answers_json = dict(body.answers)
    attempt.result_json = {
        "criteria": graded.criteria,
        "level_awarded": graded.level_awarded,
        "missing_points": graded.missing_points,
        "suggested_blocker_unit_ids": graded.suggested_blocker_unit_ids,
        "unverifiable": graded.unverifiable,
        "model": graded.model,
        "prompt_version": graded.prompt_version,
    }
    attempt.status = "graded"
    attempt.graded_at = utcnow()
    db.commit()
    db.refresh(attempt)
    return ProveAttemptResponse(attempt=_to_attempt(attempt))
