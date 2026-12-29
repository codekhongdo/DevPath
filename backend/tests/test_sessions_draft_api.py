from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.db import get_db
from app.main import app
from app.models import Attempt, Base, Debt, SessionDraft, Unit, UnitEvidence, utcnow

DEFAULT_STATE = {
    "stage": "probe",
    "probe_answer": "",
    "learn_note": "",
    "probe_done": False,
    "learn_done": False,
}
DRAFT_FIELDS = set(DEFAULT_STATE) | {"updated_at"}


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


def _add_unit(session: Session, unit_id: str = "u1") -> None:
    session.add(
        Unit(
            id=unit_id,
            module="mod-a",
            order_hint=1,
            title="Unit thử",
            summary="Tóm tắt",
            domain="python",
            target_level=2,
            prereq_ids=[],
            origin="seed",
            status="active",
        )
    )
    session.commit()


def _state(**overrides) -> dict:
    return {**DEFAULT_STATE, **overrides}


def _count(session_factory: sessionmaker[Session], model) -> int:
    with session_factory() as session:
        return session.scalar(select(func.count()).select_from(model)) or 0


def test_get_draft_default_does_not_create_row(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)

    response = client.get("/api/sessions/u1/draft")
    assert response.status_code == 200
    data = response.json()
    assert set(data) == DRAFT_FIELDS
    assert data == {**DEFAULT_STATE, "updated_at": None}
    assert _count(session_factory, SessionDraft) == 0


def test_get_draft_unit_not_found(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, _ = api
    response = client.get("/api/sessions/khong-co/draft")
    assert response.status_code == 404
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "unit_not_found"
    assert "khong-co" in body["error"]["message"]


def test_put_draft_creates_then_get_returns_same(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)

    state = _state(
        stage="learn",
        probe_answer="Môi trường ảo tách thư viện theo project.",
        learn_note="Ghi chú: dùng venv.",
        probe_done=True,
    )
    put = client.put("/api/sessions/u1/draft", json=state)
    assert put.status_code == 200
    saved = put.json()
    assert set(saved) == DRAFT_FIELDS
    assert {k: saved[k] for k in DEFAULT_STATE} == state
    assert saved["updated_at"] is not None

    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(SessionDraft)) == 1
        row = session.get(SessionDraft, "u1")
        assert row is not None
        assert row.state_json == state
        assert row.updated_at is not None

    fetched = client.get("/api/sessions/u1/draft")
    assert fetched.status_code == 200
    assert fetched.json() == saved


def test_put_draft_updates_existing_and_changes_updated_at(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)

    first_state = _state(probe_answer="Lần đầu", probe_done=True, stage="learn")
    first = client.put("/api/sessions/u1/draft", json=first_state).json()

    second_state = _state(
        probe_answer="Lần đầu",
        learn_note="Đã học xong",
        probe_done=True,
        learn_done=True,
        stage="prove",
    )
    second = client.put("/api/sessions/u1/draft", json=second_state).json()
    assert {k: second[k] for k in DEFAULT_STATE} == second_state
    assert second["updated_at"] > first["updated_at"]
    assert _count(session_factory, SessionDraft) == 1

    # PUT thay toàn bộ state (last-write-wins), kể cả quay lại mặc định.
    third = client.put("/api/sessions/u1/draft", json=DEFAULT_STATE).json()
    assert {k: third[k] for k in DEFAULT_STATE} == DEFAULT_STATE
    assert third["updated_at"] > second["updated_at"]
    assert _count(session_factory, SessionDraft) == 1

    with session_factory() as session:
        row = session.get(SessionDraft, "u1")
        assert row is not None
        assert row.state_json == DEFAULT_STATE


def test_put_draft_accepts_all_stages(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    with api[1]() as session:
        _add_unit(session)
    for stage in ("probe", "learn", "prove", "commit"):
        response = client.put("/api/sessions/u1/draft", json=_state(stage=stage))
        assert response.status_code == 200
        assert response.json()["stage"] == stage


@pytest.mark.parametrize(
    "payload",
    [
        {**DEFAULT_STATE, "stage": "khac"},
        {k: v for k, v in DEFAULT_STATE.items() if k != "learn_note"},
        {**DEFAULT_STATE, "extra": 1},
        {**DEFAULT_STATE, "probe_answer": 123},
        {**DEFAULT_STATE, "probe_done": "true"},
        {**DEFAULT_STATE, "probe_done": 1},
        {**DEFAULT_STATE, "learn_note": None},
        [],
        "probe",
    ],
)
def test_put_draft_invalid_body_returns_422_and_keeps_old_draft(
    api: tuple[TestClient, sessionmaker[Session]],
    payload,
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)

    old_state = _state(probe_answer="Nội dung cũ", probe_done=True, stage="learn")
    assert client.put("/api/sessions/u1/draft", json=old_state).status_code == 200
    before = client.get("/api/sessions/u1/draft").json()

    response = client.put("/api/sessions/u1/draft", json=payload)
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "invalid_draft"
    assert body["error"]["message"]
    assert isinstance(body["error"]["detail"], list) and body["error"]["detail"]

    after = client.get("/api/sessions/u1/draft").json()
    assert after == before
    with session_factory() as session:
        row = session.get(SessionDraft, "u1")
        assert row is not None
        assert row.state_json == old_state


def test_put_draft_invalid_json_returns_422(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)

    response = client.put(
        "/api/sessions/u1/draft",
        content="{khong phai json",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "invalid_draft"
    assert body["error"]["detail"][0]["type"] == "json_invalid"
    assert _count(session_factory, SessionDraft) == 0


def test_put_draft_unit_not_found_does_not_write(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    response = client.put("/api/sessions/khong-co/draft", json=DEFAULT_STATE)
    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "unit_not_found"
    assert _count(session_factory, SessionDraft) == 0

    invalid = client.put("/api/sessions/khong-co/draft", json={"stage": "sai"})
    assert invalid.status_code == 404
    assert invalid.json()["error"]["code"] == "unit_not_found"


def test_draft_operations_do_not_create_evidence_attempts_or_debts(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)

    assert client.get("/api/sessions/u1/draft").status_code == 200
    state = _state(
        probe_answer="Trả lời probe",
        learn_note="Ghi chú learn",
        probe_done=True,
        learn_done=True,
        stage="commit",
    )
    assert client.put("/api/sessions/u1/draft", json=state).status_code == 200
    assert client.get("/api/sessions/u1/draft").status_code == 200

    assert _count(session_factory, Attempt) == 0
    assert _count(session_factory, UnitEvidence) == 0
    assert _count(session_factory, Debt) == 0
    assert _count(session_factory, SessionDraft) == 1


@pytest.mark.parametrize(
    "stored_state",
    [
        {"step": "learn"},
        {"stage": "probe"},
        {
            **DEFAULT_STATE,
            "probe_done": 1,
        },
        "not-a-dict",
    ],
)
def test_get_draft_with_invalid_stored_row_returns_default_and_keeps_row(
    api: tuple[TestClient, sessionmaker[Session]],
    stored_state,
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)
        session.add(
            SessionDraft(
                unit_id="u1",
                state_json=stored_state,
                updated_at=utcnow(),
            )
        )
        session.commit()

    response = client.get("/api/sessions/u1/draft")
    assert response.status_code == 200
    assert response.json() == {**DEFAULT_STATE, "updated_at": None}
    with session_factory() as session:
        row = session.get(SessionDraft, "u1")
        assert row is not None
        assert row.state_json == stored_state

    # PUT hợp lệ sau đó ghi đè state cũ, không thêm dòng.
    fresh = _state(learn_note="Đã ghi đè", stage="learn")
    assert client.put("/api/sessions/u1/draft", json=fresh).status_code == 200
    fetched = client.get("/api/sessions/u1/draft").json()
    assert {k: fetched[k] for k in DEFAULT_STATE} == fresh
    assert _count(session_factory, SessionDraft) == 1


def test_put_draft_updated_at_strictly_increases_even_with_same_clock(
    api: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from datetime import datetime

    import app.routers.sessions as sessions_router

    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)

    fixed = datetime(2026, 1, 1, 12, 0, 0)
    monkeypatch.setattr(sessions_router, "utcnow", lambda: fixed)

    first = client.put("/api/sessions/u1/draft", json=_state(probe_answer="a")).json()
    second = client.put("/api/sessions/u1/draft", json=_state(probe_answer="b")).json()
    third = client.put("/api/sessions/u1/draft", json=_state(probe_answer="c")).json()
    assert first["updated_at"] == "2026-01-01T12:00:00"
    assert second["updated_at"] == "2026-01-01T12:00:00.000001"
    assert third["updated_at"] == "2026-01-01T12:00:00.000002"
    assert _count(session_factory, SessionDraft) == 1


def test_draft_persists_across_new_client_requests(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)

    state = _state(learn_note="Còn nguyên sau khi mở lại", learn_done=True, stage="prove")
    assert client.put("/api/sessions/u1/draft", json=state).status_code == 200

    # Mở lại bằng TestClient mới, DB session mới.
    reopened = TestClient(app)
    fetched = reopened.get("/api/sessions/u1/draft")
    assert fetched.status_code == 200
    assert {k: fetched.json()[k] for k in DEFAULT_STATE} == state
