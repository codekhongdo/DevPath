import os
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Base, Unit

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _run_alembic(db_path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


def _tables(db_path: Path) -> set[str]:
    with sqlite3.connect(db_path) as conn:
        return {row[0] for row in conn.execute("select name from sqlite_master where type='table'")}


def test_units_migration_from_baseline_upgrade_downgrade(tmp_path: Path) -> None:
    db_path = tmp_path / "units.db"

    baseline = _run_alembic(db_path, "upgrade", "05bd0f443177")
    assert baseline.returncode == 0, baseline.stderr
    assert "units" not in _tables(db_path)

    upgrade = _run_alembic(db_path, "upgrade", "head")
    assert upgrade.returncode == 0, upgrade.stderr
    assert "units" in _tables(db_path)

    with sqlite3.connect(db_path) as conn:
        columns = {row[1]: row for row in conn.execute("pragma table_info(units)")}
    assert set(columns) == {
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
        "created_at",
    }
    assert columns["id"][5] == 1  # pk
    assert all(col[3] == 1 for col in columns.values())  # mọi cột NOT NULL
    assert columns["origin"][4] == "'seed'"
    assert columns["status"][4] == "'active'"

    drift = _run_alembic(db_path, "check")
    assert drift.returncode == 0, drift.stderr

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "insert into units (id, module, order_hint, title, summary, domain, target_level,"
            " prereq_ids, created_at) values (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("py-a", "python-foundations", 1, "A", "Tóm tắt", "python", 2, '["py-b"]', "2026-12-22"),
        )
        plain = conn.execute("select origin, status, prereq_ids from units where id='py-a'").fetchone()
        assert plain == ("seed", "active", '["py-b"]')

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "insert into units (id, module, order_hint, title, summary, domain, target_level,"
                " prereq_ids, created_at) values"
                " ('py-b', 'python-foundations', 2, 'B', 'x', 'python', 4, '[]', '2026-12-22')",
            )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "insert into units (id, module, order_hint, title, summary, domain, target_level,"
                " prereq_ids, created_at) values"
                " ('py-c', 'python-foundations', 3, 'C', 'x', 'python', 0, '[]', '2026-12-22')",
            )

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "insert into units (id, module, order_hint, title, summary, domain, target_level,"
                " prereq_ids, origin, created_at) values"
                " ('py-d', 'python-foundations', 4, 'D', 'x', 'python', 2, '[]', 'other', '2026-12-22')",
            )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "insert into units (id, module, order_hint, title, summary, domain, target_level,"
                " prereq_ids, status, created_at) values"
                " ('py-e', 'python-foundations', 5, 'E', 'x', 'python', 2, '[]', 'archived', '2026-12-22')",
            )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "insert into units (id, module, order_hint, summary, domain, target_level,"
                " prereq_ids, created_at) values"
                " ('py-f', 'python-foundations', 6, 'x', 'python', 2, '[]', '2026-12-22')",
            )
        conn.rollback()

    downgrade = _run_alembic(db_path, "downgrade", "-1")
    assert downgrade.returncode == 0, downgrade.stderr
    assert "units" not in _tables(db_path)

    reupgrade = _run_alembic(db_path, "upgrade", "head")
    assert reupgrade.returncode == 0, reupgrade.stderr
    assert "units" in _tables(db_path)


def test_unit_model_roundtrip(tmp_path: Path) -> None:
    engine = create_engine(f"sqlite:///{(tmp_path / 'model.db').as_posix()}")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        session.add(
            Unit(
                id="py-a",
                module="python-foundations",
                order_hint=1,
                title="Unit A",
                summary="Tóm tắt A",
                domain="python",
                target_level=2,
                prereq_ids=["py-b"],
            )
        )
        session.add(
            Unit(
                id="py-b",
                module="python-foundations",
                order_hint=2,
                title="Unit B",
                summary="Tóm tắt B",
                domain="python",
                target_level=1,
            )
        )
        session.commit()

    with Session(engine) as session:
        unit = session.get(Unit, "py-a")
        assert unit is not None
        assert unit.prereq_ids == ["py-b"]
        assert unit.origin == "seed"
        assert unit.status == "active"
        assert isinstance(unit.created_at, datetime)
        assert unit.created_at.tzinfo is None

        unit_b = session.get(Unit, "py-b")
        assert unit_b is not None
        assert unit_b.prereq_ids == []
        assert unit_b.created_at.tzinfo is None
