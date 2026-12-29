"""API đọc catalog unit: danh sách + chi tiết kèm tiên quyết và trạng thái suy diễn."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Unit
from app.schemas import ErrorResponse, LearnBrief, PrereqRef, UnitDetail, UnitSummary
from app.services.progress import (
    UnitProgress,
    get_unit_progress,
    list_unit_progress,
)
from app.services.session_content import SessionContentError, get_session_content

router = APIRouter(prefix="/api/units", tags=["units"])


def _to_summary(unit: Unit, progress: UnitProgress) -> UnitSummary:
    return UnitSummary.model_validate(
        {
            **UnitSummary.model_validate(unit).model_dump(),
            "current_level": progress.current_level,
            "last_observed_at": progress.last_observed_at,
            "learning_status": progress.learning_status,
        }
    )


@router.get("", response_model=list[UnitSummary])
def list_units(module: str | None = None, db: Session = Depends(get_db)) -> list[UnitSummary]:
    progresses = list_unit_progress(db, module=module)
    if not progresses:
        return []
    units = {
        unit.id: unit
        for unit in db.scalars(
            select(Unit).where(Unit.id.in_([p.unit_id for p in progresses]))
        ).all()
    }
    return [_to_summary(units[p.unit_id], p) for p in progresses if p.unit_id in units]


@router.get(
    "/{unit_id}",
    response_model=UnitDetail,
    responses={404: {"model": ErrorResponse}},
)
def get_unit(unit_id: str, db: Session = Depends(get_db)) -> UnitDetail | JSONResponse:
    unit = db.get(Unit, unit_id)
    if unit is None:
        return JSONResponse(
            status_code=404,
            content={
                "error": {
                    "code": "unit_not_found",
                    "message": f"Không tìm thấy unit '{unit_id}'.",
                }
            },
        )

    progress = get_unit_progress(db, unit_id)
    assert progress is not None  # unit vừa tồn tại nên luôn có progress

    prereq_ids = list(unit.prereq_ids or [])
    by_id: dict[str, Unit] = {}
    if prereq_ids:
        rows = db.scalars(select(Unit).where(Unit.id.in_(prereq_ids))).all()
        by_id = {row.id: row for row in rows}

    # Giữ đúng thứ tự prereq_ids trong seed (thứ tự tác giả) cho UI ổn định.
    prereqs = [
        PrereqRef(id=pid, title=by_id[pid].title, target_level=by_id[pid].target_level)
        for pid in prereq_ids
        if pid in by_id
    ]
    summary = _to_summary(unit, progress)
    try:
        content = get_session_content().get(unit_id)
    except SessionContentError as exc:
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "session_content_invalid",
                    "message": "Nội dung Session tĩnh trong seed không hợp lệ.",
                    "detail": exc.errors,
                }
            },
        )
    probe = content.probe_question if content else None
    learn = (
        LearnBrief(
            why=content.learn.why,
            key_points=list(content.learn.key_points),
            self_questions=list(content.learn.self_questions),
        )
        if content
        else None
    )
    return UnitDetail(**summary.model_dump(), prereqs=prereqs, probe=probe, learn=learn)
