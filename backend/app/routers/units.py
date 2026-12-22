"""API đọc catalog unit: danh sách + chi tiết kèm tiên quyết."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Unit
from app.schemas import ErrorResponse, PrereqRef, UnitDetail, UnitSummary

router = APIRouter(prefix="/api/units", tags=["units"])


@router.get("", response_model=list[UnitSummary])
def list_units(module: str | None = None, db: Session = Depends(get_db)) -> list[Unit]:
    stmt = select(Unit)
    if module is not None:
        stmt = stmt.where(Unit.module == module)
    stmt = stmt.order_by(Unit.module, Unit.order_hint, Unit.id)
    return list(db.scalars(stmt).all())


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
    summary = UnitSummary.model_validate(unit)
    return UnitDetail(**summary.model_dump(), prereqs=prereqs)
