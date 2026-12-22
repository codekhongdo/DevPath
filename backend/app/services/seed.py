"""Loader catalog seed JSON: validate toàn bộ, upsert idempotent trong một transaction.

Chạy từ `backend/`:

    python -m app.services.seed [--file đường/dẫn/catalog.json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import Unit

DEFAULT_SEED_PATH = Path(__file__).resolve().parents[2] / "seeds" / "catalog_units.json"

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
REQUIRED_FIELDS = {
    "id",
    "module",
    "order_hint",
    "title",
    "summary",
    "domain",
    "target_level",
    "prereq_ids",
    "origin",
    "status",
}
VALID_ORIGINS = ("seed", "ai")
VALID_STATUSES = ("active", "proposed", "rejected")


class SeedError(ValueError):
    """Lỗi validate seed — chứa danh sách thông báo rõ từng chỗ sai."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("\n".join(errors))


@dataclass(frozen=True)
class SeedUnit:
    id: str
    module: str
    order_hint: int
    title: str
    summary: str
    domain: str
    target_level: int
    prereq_ids: list[str]
    origin: str
    status: str


@dataclass
class SeedReport:
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _parse_units(raw: Any) -> tuple[list[SeedUnit], list[str]]:
    errors: list[str] = []
    units: list[SeedUnit] = []
    if not isinstance(raw, list):
        return [], ["file seed phải là JSON array các unit"]

    for index, item in enumerate(raw):
        where = f"unit[{index}]"
        if not isinstance(item, dict):
            errors.append(f"{where}: phải là object")
            continue

        unit_id = item.get("id")
        if _is_non_empty_str(unit_id):
            where = f"{where} ({unit_id})"

        missing = REQUIRED_FIELDS - set(item)
        if missing:
            errors.append(f"{where}: thiếu trường {', '.join(sorted(missing))}")
        extra = set(item) - REQUIRED_FIELDS
        if extra:
            errors.append(f"{where}: trường lạ {', '.join(sorted(extra))}")

        item_errors: list[str] = []

        if not _is_non_empty_str(unit_id) or not SLUG_RE.fullmatch(unit_id):
            item_errors.append("id phải là slug hợp lệ (a-z, 0-9, dấu '-')")

        for field in ("module", "title", "summary", "domain"):
            if not _is_non_empty_str(item.get(field)):
                item_errors.append(f"{field} phải là chuỗi không rỗng")

        de = item.get("domain")
        if _is_non_empty_str(de) and de != de.strip():
            item_errors.append("domain không được có khoảng trắng đầu/cuối")

        order_hint = item.get("order_hint")
        if not _is_int(order_hint) or order_hint <= 0:
            item_errors.append("order_hint phải là số nguyên dương")

        target_level = item.get("target_level")
        if not _is_int(target_level) or target_level not in (1, 2, 3):
            item_errors.append("target_level phải là 1, 2 hoặc 3")

        prereq_ids = item.get("prereq_ids")
        if not isinstance(prereq_ids, list) or not all(
            _is_non_empty_str(pid) and SLUG_RE.fullmatch(pid) for pid in prereq_ids
        ):
            item_errors.append("prereq_ids phải là list slug id")
        elif len(set(prereq_ids)) != len(prereq_ids):
            item_errors.append("prereq_ids không được trùng lặp")
        elif _is_non_empty_str(unit_id) and unit_id in prereq_ids:
            item_errors.append("prereq_ids không được tự trỏ chính mình")

        origin = item.get("origin")
        if not isinstance(origin, str) or origin not in VALID_ORIGINS:
            item_errors.append(f"origin phải là một trong {list(VALID_ORIGINS)}")
        elif origin != "seed":
            item_errors.append("file seed chỉ được chứa unit có origin='seed'")

        status = item.get("status")
        if not isinstance(status, str) or status not in VALID_STATUSES:
            item_errors.append(f"status phải là một trong {list(VALID_STATUSES)}")

        if item_errors:
            errors.extend(f"{where}: {message}" for message in item_errors)
            continue

        units.append(
            SeedUnit(
                id=unit_id,
                module=item["module"].strip(),
                order_hint=order_hint,
                title=item["title"].strip(),
                summary=item["summary"].strip(),
                domain=item["domain"],
                target_level=target_level,
                prereq_ids=list(prereq_ids),
                origin=origin,
                status=status,
            )
        )

    return units, errors


def _validate_against_db(
    units: list[SeedUnit], db_units: dict[str, Unit]
) -> tuple[list[SeedUnit], list[str]]:
    errors: list[str] = []

    seen: set[str] = set()
    for unit in units:
        if unit.id in seen:
            errors.append(f"{unit.id}: id bị trùng trong file seed")
        seen.add(unit.id)

    file_ids = {unit.id for unit in units}
    known_ids = file_ids | set(db_units)

    for unit in units:
        for prereq_id in unit.prereq_ids:
            if prereq_id not in known_ids:
                errors.append(f"{unit.id}: prereq '{prereq_id}' không tồn tại trong file hay DB")

    for unit in units:
        existing = db_units.get(unit.id)
        if existing is not None and existing.origin != "seed":
            errors.append(
                f"{unit.id}: xung đột id với unit có origin='{existing.origin}' trong DB "
                "(không ghi đè unit ngoài seed)"
            )

    # Đồ thị tiên quyết gồm unit trong file (ưu tiên nội dung mới) + unit đã có trong DB.
    graph: dict[str, list[str]] = {
        unit_id: list(db_unit.prereq_ids or []) for unit_id, db_unit in db_units.items()
    }
    for unit in units:
        graph[unit.id] = list(unit.prereq_ids)

    state: dict[str, int] = {}
    stack: list[str] = []

    def dfs(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for prereq in graph.get(node, []):
            if prereq not in graph:
                continue
            if state.get(prereq) == 1:
                cycle_start = stack.index(prereq)
                cycle = stack[cycle_start:] + [prereq]
                errors.append(f"vòng lặp tiên quyết: {' -> '.join(cycle)}")
                continue
            if state.get(prereq) is None:
                dfs(prereq)
        stack.pop()
        state[node] = 2

    for node in sorted(graph):
        if state.get(node) is None:
            dfs(node)

    return units, errors


def _apply(units: list[SeedUnit], db_units: dict[str, Unit], session: Session) -> SeedReport:
    report = SeedReport()
    try:
        for seed_unit in units:
            existing = db_units.get(seed_unit.id)
            if existing is None:
                session.add(
                    Unit(
                        id=seed_unit.id,
                        module=seed_unit.module,
                        order_hint=seed_unit.order_hint,
                        title=seed_unit.title,
                        summary=seed_unit.summary,
                        domain=seed_unit.domain,
                        target_level=seed_unit.target_level,
                        prereq_ids=list(seed_unit.prereq_ids),
                        origin=seed_unit.origin,
                        status=seed_unit.status,
                    )
                )
                report.inserted += 1
                continue

            changed = False
            for field in (
                "module",
                "order_hint",
                "title",
                "summary",
                "domain",
                "target_level",
                "prereq_ids",
                "status",
            ):
                new_value = getattr(seed_unit, field)
                if getattr(existing, field) != new_value:
                    if field == "prereq_ids":
                        new_value = list(new_value)
                    setattr(existing, field, new_value)
                    changed = True
            if changed:
                report.updated += 1
            else:
                report.unchanged += 1
        session.commit()
    except Exception:
        session.rollback()
        raise
    return report


def load_seed(path: Path | None = None, session: Session | None = None) -> SeedReport:
    """Validate file seed rồi upsert vào DB. Lỗi bất kỳ → không ghi gì.

    Hợp đồng session: nếu caller truyền `session`, lệnh commit/rollback thuộc về
    loader (coi như caller giao transaction cho loader); nếu không truyền, loader tự
    mở và đóng SessionLocal.
    """
    seed_path = path or DEFAULT_SEED_PATH
    try:
        raw = json.loads(seed_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SeedError([f"không đọc được file seed {seed_path}: {exc}"]) from exc
    except json.JSONDecodeError as exc:
        raise SeedError([f"file seed {seed_path} không phải JSON hợp lệ: {exc}"]) from exc

    units, errors = _parse_units(raw)
    if errors:
        raise SeedError(errors)

    owns_session = session is None
    if owns_session:
        from app.db import SessionLocal

        session = SessionLocal()

    try:
        db_units = {unit.id: unit for unit in session.scalars(select(Unit)).all()}
        units, db_errors = _validate_against_db(units, db_units)
        errors.extend(db_errors)
        if errors:
            raise SeedError(errors)
        return _apply(units, db_units, session)
    except Exception:
        session.rollback()
        raise
    finally:
        if owns_session:
            session.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.services.seed",
        description="Nạp catalog unit từ file JSON vào DB (idempotent, validate trước khi ghi).",
    )
    parser.add_argument(
        "--file",
        type=Path,
        default=None,
        help=f"file seed JSON (mặc định: {DEFAULT_SEED_PATH})",
    )
    args = parser.parse_args(argv)

    try:
        report = load_seed(args.file)
    except SeedError as exc:
        print(f"Seed lỗi ({len(exc.errors)} lỗi):", file=sys.stderr)
        for error in exc.errors:
            print(f" - {error}", file=sys.stderr)
        return 1
    except SQLAlchemyError as exc:
        print(
            "Seed lỗi DB — kiểm tra đã chạy `alembic upgrade head` chưa "
            f"({exc.__class__.__name__}).",
            file=sys.stderr,
        )
        return 1

    print(
        f"Seed xong: inserted={report.inserted} updated={report.updated} "
        f"unchanged={report.unchanged}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
