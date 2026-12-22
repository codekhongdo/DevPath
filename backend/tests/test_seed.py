import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models import Base, Unit
from app.services.seed import DEFAULT_SEED_PATH, SeedError, load_seed

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _make_session(tmp_path: Path, name: str = "seed.db") -> tuple[Session, object]:
    engine = create_engine(f"sqlite:///{(tmp_path / name).as_posix()}")
    Base.metadata.create_all(engine)
    return Session(engine), engine


def _unit(**overrides: object) -> dict[str, object]:
    unit: dict[str, object] = {
        "id": "test-unit",
        "module": "test-module",
        "order_hint": 1,
        "title": "Unit thử",
        "summary": "Tóm tắt unit thử.",
        "domain": "python",
        "target_level": 2,
        "prereq_ids": [],
        "origin": "seed",
        "status": "active",
    }
    unit.update(overrides)
    return unit


def _write_seed(tmp_path: Path, units: object, name: str = "seed.json") -> Path:
    path = tmp_path / name
    path.write_text(json.dumps(units, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def test_real_catalog_inserts_once_and_is_idempotent(tmp_path: Path) -> None:
    session, _ = _make_session(tmp_path)

    first = load_seed(session=session)
    assert (first.inserted, first.updated, first.unchanged) == (15, 0, 0)

    created_before = {
        unit.id: unit.created_at for unit in session.scalars(select(Unit)).all()
    }
    assert len(created_before) == 15

    second = load_seed(session=session)
    assert (second.inserted, second.updated, second.unchanged) == (0, 0, 15)

    units = session.scalars(select(Unit)).all()
    assert len(units) == 15
    assert {unit.id: unit.created_at for unit in units} == created_before

    functions = session.get(Unit, "py-functions")
    assert functions is not None
    assert functions.prereq_ids == ["py-control-flow"]
    assert functions.target_level == 2
    assert functions.origin == "seed"
    assert functions.status == "active"


def test_real_seed_file_parses_as_list(tmp_path: Path) -> None:
    data = json.loads(DEFAULT_SEED_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, list)
    assert len(data) == 15


def test_update_existing_seed_unit_keeps_created_at(tmp_path: Path) -> None:
    session, _ = _make_session(tmp_path)
    load_seed(session=session)
    original = session.get(Unit, "py-setup")
    assert original is not None
    created_at = original.created_at

    data = json.loads(DEFAULT_SEED_PATH.read_text(encoding="utf-8"))
    data[0]["title"] = "Tiêu đề đã sửa"
    edited_path = _write_seed(tmp_path, data)

    report = load_seed(path=edited_path, session=session)
    assert (report.inserted, report.updated, report.unchanged) == (0, 1, 14)

    session.expire_all()
    updated = session.get(Unit, "py-setup")
    assert updated is not None
    assert updated.title == "Tiêu đề đã sửa"
    assert updated.created_at == created_at

    again = load_seed(path=edited_path, session=session)
    assert (again.inserted, again.updated, again.unchanged) == (0, 0, 15)


def test_keeps_units_not_in_seed_file(tmp_path: Path) -> None:
    session, _ = _make_session(tmp_path)
    session.add(
        Unit(
            id="ai-extra",
            module="other",
            order_hint=1,
            title="Unit AI",
            summary="Không có trong file seed.",
            domain="python",
            target_level=2,
            prereq_ids=[],
            origin="ai",
            status="proposed",
        )
    )
    session.commit()

    report = load_seed(session=session)
    assert (report.inserted, report.updated, report.unchanged) == (15, 0, 0)
    session.expire_all()
    extra = session.get(Unit, "ai-extra")
    assert extra is not None
    assert extra.title == "Unit AI"
    assert len(session.scalars(select(Unit)).all()) == 16


def test_conflict_with_ai_unit_rolls_back_everything(tmp_path: Path) -> None:
    session, _ = _make_session(tmp_path)
    session.add(
        Unit(
            id="py-setup",
            module="ai-module",
            order_hint=1,
            title="AI unit",
            summary="Trùng id với seed.",
            domain="python",
            target_level=2,
            prereq_ids=[],
            origin="ai",
            status="active",
        )
    )
    session.commit()

    with pytest.raises(SeedError) as exc_info:
        load_seed(session=session)
    assert any("py-setup" in err and "xung đột" in err for err in exc_info.value.errors)

    session.expire_all()
    remaining = session.scalars(select(Unit)).all()
    assert [unit.id for unit in remaining] == ["py-setup"]
    assert remaining[0].origin == "ai"
    assert remaining[0].title == "AI unit"


def test_invalid_file_is_all_or_nothing(tmp_path: Path) -> None:
    session, _ = _make_session(tmp_path)
    path = _write_seed(
        tmp_path,
        [
            _unit(id="valid-unit", order_hint=1),
            _unit(id="bad-unit", order_hint=2, prereq_ids=["missing-id"]),
        ],
    )

    with pytest.raises(SeedError) as exc_info:
        load_seed(path=path, session=session)
    assert any("missing-id" in err for err in exc_info.value.errors)
    assert session.scalars(select(Unit)).all() == []


@pytest.mark.parametrize(
    ("units", "needle"),
    [
        (
            [
                _unit(id="cyc-a", order_hint=1, prereq_ids=["cyc-b"]),
                _unit(id="cyc-b", order_hint=2, prereq_ids=["cyc-a"]),
            ],
            "vòng lặp",
        ),
        (
            [_unit(id="dup-id", order_hint=1), _unit(id="dup-id", order_hint=2)],
            "trùng",
        ),
        ([_unit(id="self-ref", prereq_ids=["self-ref"])], "tự trỏ"),
        ([_unit(id="Bad_ID")], "slug"),
        ([_unit(id="bad-level", target_level=4)], "target_level"),
        ([_unit(id="bad-order", order_hint=0)], "order_hint"),
        ([_unit(id="bad-origin", origin="manual")], "origin"),
        ([_unit(id="bad-ai-origin", origin="ai")], "origin"),
        ([_unit(id="bad-origin-type", origin=[])], "origin"),
        ([_unit(id="bad-status", status="draft")], "status"),
        ([_unit(id="bad-status-type", status={})], "status"),
        ([_unit(id="bad-prereq-type", prereq_ids="py-setup")], "prereq_ids"),
        ([_unit(id="dup-prereq", prereq_ids=["a", "a"])], "trùng lặp"),
    ],
)
def test_invalid_units_are_rejected(
    tmp_path: Path, units: list[dict[str, object]], needle: str
) -> None:
    session, _ = _make_session(tmp_path)
    path = _write_seed(tmp_path, units)
    with pytest.raises(SeedError) as exc_info:
        load_seed(path=path, session=session)
    assert any(needle in err for err in exc_info.value.errors), exc_info.value.errors
    assert session.scalars(select(Unit)).all() == []


def test_invalid_shape_and_missing_or_extra_fields(tmp_path: Path) -> None:
    session, _ = _make_session(tmp_path)

    path = _write_seed(tmp_path, {"units": []}, name="object.json")
    with pytest.raises(SeedError):
        load_seed(path=path, session=session)

    broken = tmp_path / "broken.json"
    broken.write_text("{không phải json", encoding="utf-8")
    with pytest.raises(SeedError) as exc_info:
        load_seed(path=broken, session=session)
    assert any("JSON" in err for err in exc_info.value.errors)

    missing = _unit(id="missing-field")
    del missing["summary"]
    with pytest.raises(SeedError) as exc_info:
        load_seed(path=_write_seed(tmp_path, [missing], name="missing.json"), session=session)
    assert any("summary" in err for err in exc_info.value.errors)

    extra = _unit(id="extra-field", unknown="x")
    with pytest.raises(SeedError) as exc_info:
        load_seed(path=_write_seed(tmp_path, [extra], name="extra.json"), session=session)
    assert any("unknown" in err for err in exc_info.value.errors)


def test_cycle_with_existing_db_unit_is_detected(tmp_path: Path) -> None:
    session, _ = _make_session(tmp_path)
    session.add(
        Unit(
            id="db-a",
            module="m",
            order_hint=1,
            title="DB A",
            summary="Có sẵn trong DB.",
            domain="python",
            target_level=2,
            prereq_ids=["file-b"],
            origin="seed",
            status="active",
        )
    )
    session.commit()

    path = _write_seed(
        tmp_path,
        [_unit(id="file-b", prereq_ids=["db-a"])],
    )
    with pytest.raises(SeedError) as exc_info:
        load_seed(path=path, session=session)
    assert any("vòng lặp" in err for err in exc_info.value.errors)

    session.expire_all()
    assert [unit.id for unit in session.scalars(select(Unit)).all()] == ["db-a"]


def _run_cli_seed(db_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    return subprocess.run(
        [sys.executable, "-m", "app.services.seed", *args],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


def test_cli_seed_idempotent_and_reports_errors(tmp_path: Path) -> None:
    db_path = tmp_path / "cli.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    migrate = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )
    assert migrate.returncode == 0, migrate.stderr

    first = _run_cli_seed(db_path)
    assert first.returncode == 0, first.stderr
    assert "inserted=15 updated=0 unchanged=0" in first.stdout

    second = _run_cli_seed(db_path)
    assert second.returncode == 0, second.stderr
    assert "inserted=0 updated=0 unchanged=15" in second.stdout

    with sqlite3.connect(db_path) as conn:
        assert conn.execute("select count(*) from units").fetchone()[0] == 15

    bad_path = _write_seed(tmp_path, [_unit(id="bad", prereq_ids=["missing"])], name="bad.json")
    bad = _run_cli_seed(db_path, "--file", str(bad_path))
    assert bad.returncode != 0
    assert "missing" in bad.stderr
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("select count(*) from units").fetchone()[0] == 15
