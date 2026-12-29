from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import get_db
from app.main import app
from app.models import Attempt, Base, Debt, SessionDraft, Unit, utcnow
from app.services.progress import append_evidence
from app.services.seed import load_seed

SUMMARY_FIELDS = {
    "id",
    "module",
    "order_hint",
    "title",
    "summary",
    "domain",
    "target_level",
    "prereq_ids",
    "status",
    "current_level",
    "last_observed_at",
    "learning_status",
}


@pytest.fixture
def api(tmp_path: Path) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'api.db').as_posix()}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db() -> Iterator[Session]:
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app), testing_session
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def _add_unit(session: Session, unit_id: str, module: str, order_hint: int) -> None:
    session.add(
        Unit(
            id=unit_id,
            module=module,
            order_hint=order_hint,
            title=unit_id,
            summary="Tóm tắt",
            domain="python",
            target_level=2,
            prereq_ids=[],
            origin="seed",
            status="active",
        )
    )


def test_list_units_empty_db(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, _ = api
    response = client.get("/api/units")
    assert response.status_code == 200
    assert response.json() == []


def test_list_units_seeded_order_and_fields(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        load_seed(session=session)

    response = client.get("/api/units")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 15
    assert [unit["id"] for unit in data] == [
        "py-setup",
        "py-syntax",
        "py-control-flow",
        "py-functions",
        "py-strings",
        "py-collections",
        "py-files-json",
        "py-errors",
        "py-modules",
        "py-typing",
        "py-oop",
        "py-decorators-generators",
        "py-async",
        "py-testing",
        "py-debugging",
    ]
    assert all(set(unit) == SUMMARY_FIELDS for unit in data)
    functions = next(unit for unit in data if unit["id"] == "py-functions")
    assert functions["module"] == "python-foundations"
    assert functions["prereq_ids"] == ["py-control-flow"]
    assert functions["target_level"] == 2
    assert all(
        unit["current_level"] == 0
        and unit["last_observed_at"] is None
        and unit["learning_status"] == "not_started"
        for unit in data
    )


def test_list_units_sorted_by_module_order_id(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session, "b-2", "mod-b", 2)
        _add_unit(session, "b-1", "mod-b", 1)
        _add_unit(session, "a-2", "mod-a", 2)
        _add_unit(session, "a-1", "mod-a", 1)
        _add_unit(session, "a-1b", "mod-a", 1)
        session.commit()

    ids = [unit["id"] for unit in client.get("/api/units").json()]
    assert ids == ["a-1", "a-1b", "a-2", "b-1", "b-2"]


def test_list_units_filter_by_module(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, session_factory = api
    with session_factory() as session:
        load_seed(session=session)
        _add_unit(session, "other-1", "other-module", 1)
        session.commit()

    filtered = client.get("/api/units", params={"module": "python-foundations"})
    assert filtered.status_code == 200
    assert len(filtered.json()) == 15
    assert all(unit["module"] == "python-foundations" for unit in filtered.json())

    other = client.get("/api/units", params={"module": "other-module"})
    assert [unit["id"] for unit in other.json()] == ["other-1"]

    missing = client.get("/api/units", params={"module": "khong-co"})
    assert missing.status_code == 200
    assert missing.json() == []


def test_unit_detail_with_prereqs(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, session_factory = api
    with session_factory() as session:
        load_seed(session=session)

    response = client.get("/api/units/py-functions")
    assert response.status_code == 200
    data = response.json()
    assert set(data) == SUMMARY_FIELDS | {"prereqs", "probe", "learn"}
    assert data["id"] == "py-functions"
    assert data["current_level"] == 0
    assert data["last_observed_at"] is None
    assert data["learning_status"] == "not_started"
    assert data["prereqs"] == [
        {"id": "py-control-flow", "title": "Rẽ nhánh & vòng lặp", "target_level": 2}
    ]

    multiple = client.get("/api/units/py-files-json").json()
    assert [ref["id"] for ref in multiple["prereqs"]] == ["py-strings", "py-collections"]
    assert all({"id", "title", "target_level"} == set(ref) for ref in multiple["prereqs"])


def test_unit_detail_without_prereqs(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, session_factory = api
    with session_factory() as session:
        load_seed(session=session)

    response = client.get("/api/units/py-setup")
    assert response.status_code == 200
    assert response.json()["prereqs"] == []


def test_unit_detail_not_found(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, _ = api
    response = client.get("/api/units/khong-co")
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == "unit_not_found"
    assert "khong-co" in body["error"]["message"]


def test_list_and_detail_expose_diagnostic_placed_out(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session, "u1", "mod-a", 1)
        session.commit()
        observed = utcnow().replace(microsecond=0)
        append_evidence(
            session,
            unit_id="u1",
            level=2,
            source="diagnostic",
            rationale="Trả lời đúng câu chẩn đoán mức 2.",
            observed_at=observed,
        )
        session.commit()

    listed = client.get("/api/units").json()
    assert listed[0]["learning_status"] == "placed_out"
    assert listed[0]["current_level"] == 2
    assert listed[0]["last_observed_at"] == observed.isoformat()

    detail = client.get("/api/units/u1").json()
    assert detail["learning_status"] == "placed_out"
    assert detail["current_level"] == 2
    assert detail["last_observed_at"] == observed.isoformat()


def test_list_exposes_derived_learning_statuses(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session, "u-evidenced", "mod-a", 1)
        _add_unit(session, "u-progress", "mod-a", 2)
        _add_unit(session, "u-debt", "mod-a", 3)
        _add_unit(session, "u-proposed", "mod-a", 4)
        _add_unit(session, "u-none", "mod-a", 5)
        session.flush()
        proposed = session.get(Unit, "u-proposed")
        assert proposed is not None
        proposed.status = "proposed"
        session.flush()

        append_evidence(
            session,
            unit_id="u-evidenced",
            level=1,
            source="prove",
            rationale="Giải thích đúng khái niệm.",
        )
        session.add(SessionDraft(unit_id="u-progress", state_json={"step": "learn"}))
        session.add(Debt(unit_id="u-debt", title="Thiếu kiến thức nền", origin="manual"))
        session.commit()

    data = {unit["id"]: unit for unit in client.get("/api/units").json()}
    assert data["u-evidenced"]["learning_status"] == "evidenced"
    assert data["u-evidenced"]["current_level"] == 1
    assert data["u-progress"]["learning_status"] == "in_progress"
    assert data["u-progress"]["current_level"] == 0
    assert data["u-debt"]["learning_status"] == "debt"
    assert data["u-proposed"]["learning_status"] == "proposed"
    assert data["u-none"]["learning_status"] == "not_started"

    for unit_id, expected in (
        ("u-evidenced", "evidenced"),
        ("u-progress", "in_progress"),
        ("u-debt", "debt"),
        ("u-proposed", "proposed"),
        ("u-none", "not_started"),
    ):
        detail = client.get(f"/api/units/{unit_id}")
        assert detail.status_code == 200
        assert detail.json()["learning_status"] == expected


def test_list_exposes_in_progress_from_graded_unmet_prove(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session, "u-prove", "mod-a", 1)
        session.commit()
        session.add(
            Attempt(
                unit_id="u-prove",
                kind="prove",
                attempt_no=1,
                status="graded",
                result_json={"level_awarded": 1},
            )
        )
        session.commit()

    detail = client.get("/api/units/u-prove").json()
    assert detail["learning_status"] == "in_progress"
    assert detail["current_level"] == 0


def test_module_filter_keeps_progress_fields(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session, "a-1", "mod-a", 1)
        _add_unit(session, "b-1", "mod-b", 1)
        session.commit()
        append_evidence(
            session,
            unit_id="a-1",
            level=3,
            source="project_interview",
            rationale="Trả lời vấn đáp project đạt.",
        )
        session.commit()

    filtered = client.get("/api/units", params={"module": "mod-b"}).json()
    assert len(filtered) == 1
    assert filtered[0]["learning_status"] == "not_started"
    assert filtered[0]["current_level"] == 0

    mod_a = client.get("/api/units", params={"module": "mod-a"}).json()
    assert mod_a[0]["learning_status"] == "evidenced"
    assert mod_a[0]["current_level"] == 3


def test_health_still_works_alongside_units(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    assert client.get("/api/health").json() == {"status": "ok"}


def test_unit_detail_includes_probe_and_learn_from_seed_content(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        load_seed(session=session)
    response = client.get("/api/units/py-functions")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data["probe"], str) and data["probe"].strip()
    assert set(data["learn"]) == {"why", "key_points", "self_questions"}
    assert data["learn"]["why"].strip()
    assert 3 <= len(data["learn"]["key_points"]) <= 5
    assert 1 <= len(data["learn"]["self_questions"]) <= 2
    # Mỗi unit khác nhau phải trả đúng nội dung của unit đó.
    other = client.get("/api/units/py-oop").json()
    assert other["probe"] != data["probe"]
    assert other["learn"] != data["learn"]


def test_unit_detail_non_seed_unit_has_null_probe_and_learn(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session, "custom-unit", "mod-a", 1)
        session.commit()
    data = client.get("/api/units/custom-unit").json()
    assert data["probe"] is None
    assert data["learn"] is None


def test_list_units_stays_compact_without_probe_and_learn(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        load_seed(session=session)
    units = client.get("/api/units").json()
    assert len(units) == 15
    assert all("probe" not in unit and "learn" not in unit for unit in units)
    assert all(set(unit) == SUMMARY_FIELDS for unit in units)
