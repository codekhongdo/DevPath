from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db import get_db
from app.main import app
from app.models import Base, Unit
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
    assert set(data) == SUMMARY_FIELDS | {"prereqs"}
    assert data["id"] == "py-functions"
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


def test_health_still_works_alongside_units(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    assert client.get("/api/health").json() == {"status": "ok"}
