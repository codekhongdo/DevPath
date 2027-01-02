from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.ai.client import JsonCompletion
from app.ai.errors import LlmCallError
from app.ai.pipelines import grading as grading_pipeline
from app.ai.pipelines.grading import GradingCriterionOut, GradingOutput
from app.ai.pipelines.prove_tasks import ProveTasksResult
from app.config import Settings
from app.db import get_db
from app.main import app
from app.models import (
    Attempt,
    Base,
    Debt,
    SessionDraft,
    Unit,
    UnitEvidence,
)
from app.routers import prove as prove_router
from app.services.session_content import LearnContent, SessionContent

TASKS = [
    {
        "id": "t1",
        "kind": "explain",
        "prompt": "Giải thích tác dụng và vấn đề của đoạn code.",
        "criteria": [
            {"id": "c1", "level": 1, "statement": "Nêu được tác dụng."},
            {"id": "c2", "level": 2, "statement": "Chỉ ra được vấn đề."},
        ],
    },
    {
        "id": "t2",
        "kind": "read_code",
        "prompt": "Đọc code và chỉ ra lỗi.",
        "criteria": [
            {"id": "c3", "level": 2, "statement": "Chỉ đúng lỗi."},
        ],
    },
]

ANSWERS = {
    "t1": "Tác dụng là kiểm tra dữ liệu. Vấn đề là thiếu null check.",
    "t2": "Lỗi ở dòng 3 do biến chưa khởi tạo.",
}

CONTENT = {
    "u1": SessionContent(
        probe_question="Bạn biết gì?",
        learn=LearnContent(
            why="Vì cần kiểm tra dữ liệu.",
            key_points=("Điểm 1", "Điểm 2", "Điểm 3"),
            self_questions=("Câu hỏi?",),
        ),
    )
}


def _fake_settings() -> Settings:
    return Settings(
        _env_file=None,
        llm_base_url="http://fake-llm.local/v1",
        llm_api_key="test-key",
        llm_model="fake-model",
    )


def _empty_settings() -> Settings:
    return Settings(
        _env_file=None,
        llm_base_url=None,
        llm_api_key=None,
        llm_model=None,
    )


@pytest.fixture
def api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    engine = create_engine(
        f"sqlite:///{(tmp_path / 'prove.db').as_posix()}",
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
    app.dependency_overrides[prove_router.get_ai_settings] = _fake_settings
    monkeypatch.setattr(prove_router, "get_session_content", lambda: CONTENT)
    try:
        yield TestClient(app), testing_session
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(prove_router.get_ai_settings, None)
        engine.dispose()


def _add_unit(
    session: Session,
    unit_id: str = "u1",
    *,
    status: str = "active",
    target_level: int = 2,
) -> None:
    session.add(
        Unit(
            id=unit_id,
            module="mod-a",
            order_hint=1,
            title=f"Unit {unit_id}",
            summary="Tóm tắt",
            domain="python",
            target_level=target_level,
            prereq_ids=[],
            origin="seed",
            status=status,
        )
    )
    session.commit()


def _count(session_factory: sessionmaker[Session], model) -> int:
    with session_factory() as session:
        return session.scalar(select(func.count()).select_from(model)) or 0


class _GeneratorSpy:
    def __init__(self) -> None:
        self.calls: list[int] = []
        self.error: Exception | None = None

    def __call__(self, unit, learn, *, attempt_no, settings=None, **kwargs):
        self.calls.append(attempt_no)
        if self.error is not None:
            raise self.error
        return ProveTasksResult(
            tasks=TASKS,
            model="fake-model",
            prompt_version="prove-v1",
        )


@pytest.fixture
def generator(monkeypatch: pytest.MonkeyPatch) -> _GeneratorSpy:
    spy = _GeneratorSpy()
    monkeypatch.setattr(prove_router, "generate_prove_tasks", spy)
    return spy


def _submit_body(attempt_id: int, answers: dict[str, str] | None = None) -> dict:
    return {"attempt_id": attempt_id, "answers": answers if answers is not None else ANSWERS}


def _grading_completion(
    *,
    bad_quote: bool = False,
    suggested: list[str] | None = None,
) -> JsonCompletion[GradingOutput]:
    t1_quote = "Tác dụng là kiểm tra dữ liệu."
    t2_quote = "Lỗi ở dòng 3"
    c2_quote = "Vấn đề là thiếu null check."
    if bad_quote:
        c2_quote = "câu không hề có trong bài"
    output = GradingOutput(
        criteria=[
            GradingCriterionOut(
                criterion_id="c1",
                task_id="t1",
                met=True,
                evidence_quote=t1_quote,
                note="Đủ ý bậc 1.",
            ),
            GradingCriterionOut(
                criterion_id="c2",
                task_id="t1",
                met=True,
                evidence_quote=c2_quote,
                note="Đủ ý bậc 2.",
            ),
            GradingCriterionOut(
                criterion_id="c3",
                task_id="t2",
                met=True,
                evidence_quote=t2_quote,
                note="Chỉ đúng lỗi.",
            ),
        ],
        missing_points=["Chưa nêu cách sửa."],
        suggested_blocker_unit_ids=suggested if suggested is not None else ["u2", "u1", "u3"],
    )
    return JsonCompletion(data=output, model="fake-model", prompt_version="grading-v1")


@pytest.fixture
def fake_grading(monkeypatch: pytest.MonkeyPatch):
    state = {"calls": 0, "error": None, "bad_quote": False}

    def fake_complete_json(*args, **kwargs):
        state["calls"] += 1
        if state["error"] is not None:
            raise state["error"]
        return _grading_completion(bad_quote=state["bad_quote"])

    monkeypatch.setattr(grading_pipeline, "complete_json", fake_complete_json)
    return state


def _get_attempt(client: TestClient, unit_id: str = "u1"):
    response = client.get(f"/api/sessions/{unit_id}/prove")
    assert response.status_code == 200
    return response.json()["attempt"]


def _start(client: TestClient, unit_id: str = "u1") -> dict:
    response = client.post(f"/api/sessions/{unit_id}/prove/start")
    assert response.status_code == 200, response.text
    return response.json()["attempt"]


def test_get_without_attempt_returns_null(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)

    response = client.get("/api/sessions/u1/prove")
    assert response.status_code == 200
    assert response.json() == {"attempt": None}


def test_get_unknown_unit_returns_404(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    response = client.get("/api/sessions/missing/prove")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "unit_not_found"


def test_start_creates_in_progress_attempt_and_resumes_without_ai(
    api: tuple[TestClient, sessionmaker[Session]], generator: _GeneratorSpy
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)

    first = _start(client)
    assert first["attempt_no"] == 1
    assert first["status"] == "in_progress"
    assert first["answers"] == {}
    assert first["result"] == {"model": "fake-model", "prompt_version": "prove-v1"}
    assert first["graded_at"] is None
    assert first["tasks"][0]["id"] == "t1"
    assert first["tasks"][0]["criteria"][0] == {
        "id": "c1",
        "level": 1,
        "statement": "Nêu được tác dụng.",
    }
    assert generator.calls == [1]
    assert _count(session_factory, Attempt) == 1

    saved = client.put(
        f"/api/sessions/u1/prove/{first['id']}/answers",
        json={"answers": {"t1": "bài đang làm dở"}},
    )
    assert saved.status_code == 200

    second = _start(client)
    assert second["id"] == first["id"]
    assert second["attempt_no"] == 1
    assert second["answers"] == {"t1": "bài đang làm dở"}
    assert generator.calls == [1]
    assert _count(session_factory, Attempt) == 1

    current = _get_attempt(client)
    assert current["id"] == first["id"]
    assert current["tasks"] == TASKS
    assert current["answers"] == {"t1": "bài đang làm dở"}


def test_start_unknown_unit_and_missing_env(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = api
    response = client.post("/api/sessions/missing/prove/start")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "unit_not_found"

    with session_factory() as session:
        _add_unit(session)
    app.dependency_overrides[prove_router.get_ai_settings] = _empty_settings

    response = client.post("/api/sessions/u1/prove/start")
    assert response.status_code == 503
    error = response.json()["error"]
    assert error["code"] == "llm_not_configured"
    assert "LLM_BASE_URL" in error["message"]
    assert "LLM_API_KEY" in error["message"]
    assert "LLM_MODEL" in error["message"]
    assert error["detail"]["missing_env"] == [
        "LLM_BASE_URL",
        "LLM_API_KEY",
        "LLM_MODEL",
    ]
    assert _count(session_factory, Attempt) == 0


def test_start_ai_error_returns_502_and_creates_nothing(
    api: tuple[TestClient, sessionmaker[Session]], generator: _GeneratorSpy
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)
    generator.error = LlmCallError("AI lỗi thử nghiệm.", detail={"reason": "timeout"})

    response = client.post("/api/sessions/u1/prove/start")
    assert response.status_code == 502
    error = response.json()["error"]
    assert error["code"] == "ai_error"
    assert error["detail"] == {"reason": "timeout"}
    assert _count(session_factory, Attempt) == 0


def test_put_answers_saves_and_validates(
    api: tuple[TestClient, sessionmaker[Session]], generator: _GeneratorSpy
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)
    attempt = _start(client)
    attempt_id = attempt["id"]

    response = client.put(
        f"/api/sessions/u1/prove/{attempt_id}/answers",
        json={"answers": {"t1": "Bài làm dở"}},
    )
    assert response.status_code == 200
    assert response.json() == {"saved": True}
    assert _get_attempt(client)["answers"] == {"t1": "Bài làm dở"}
    assert _get_attempt(client)["status"] == "in_progress"

    unknown = client.put(
        f"/api/sessions/u1/prove/{attempt_id}/answers",
        json={"answers": {"ghost": "x"}},
    )
    assert unknown.status_code == 422
    assert unknown.json()["error"]["code"] == "invalid_submission"

    bad_body = client.put(
        f"/api/sessions/u1/prove/{attempt_id}/answers",
        json={"answers": {"t1": 123}},
    )
    assert bad_body.status_code == 422
    assert bad_body.json()["error"]["code"] == "invalid_submission"

    extra_field = client.put(
        f"/api/sessions/u1/prove/{attempt_id}/answers",
        json={"answers": {}, "other": 1},
    )
    assert extra_field.status_code == 422
    assert extra_field.json()["error"]["code"] == "invalid_submission"

    missing_attempt = client.put(
        "/api/sessions/u1/prove/999/answers",
        json={"answers": {}},
    )
    assert missing_attempt.status_code == 404
    assert missing_attempt.json()["error"]["code"] == "attempt_not_found"

    non_numeric_attempt = client.put(
        "/api/sessions/u1/prove/abc/answers",
        json={"answers": {}},
    )
    assert non_numeric_attempt.status_code == 404
    assert non_numeric_attempt.json()["error"]["code"] == "attempt_not_found"

    unknown_unit = client.put(
        "/api/sessions/missing/prove/999/answers",
        json={"answers": {}},
    )
    assert unknown_unit.status_code == 404
    assert unknown_unit.json()["error"]["code"] == "unit_not_found"


def test_start_missing_session_content_returns_500_and_creates_nothing(
    api: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)
    monkeypatch.setattr(prove_router, "get_session_content", lambda: {})

    response = client.post("/api/sessions/u1/prove/start")
    assert response.status_code == 500
    error = response.json()["error"]
    assert error["code"] == "session_content_invalid"
    assert _count(session_factory, Attempt) == 0


def test_put_answers_rejects_non_prove_and_graded_attempts(
    api: tuple[TestClient, sessionmaker[Session]],
    generator: _GeneratorSpy,
    fake_grading,
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)
        other = Attempt(
            unit_id="u1",
            kind="diagnostic",
            attempt_no=1,
            status="in_progress",
            tasks_json=[],
            answers_json={},
        )
        session.add(other)
        session.commit()
        other_id = other.id
    attempt = _start(client)
    attempt_id = attempt["id"]

    diagnostic = client.put(
        f"/api/sessions/u1/prove/{other_id}/answers",
        json={"answers": {}},
    )
    assert diagnostic.status_code == 404
    assert diagnostic.json()["error"]["code"] == "attempt_not_found"

    submit = client.post(f"/api/sessions/u1/prove/submit", json=_submit_body(attempt_id))
    assert submit.status_code == 200

    graded = client.put(
        f"/api/sessions/u1/prove/{attempt_id}/answers",
        json={"answers": {"t1": "sửa sau khi chấm"}},
    )
    assert graded.status_code == 409
    assert graded.json()["error"]["code"] == "attempt_not_in_progress"


def test_submit_grades_persists_result_and_blocks_resubmit(
    api: tuple[TestClient, sessionmaker[Session]],
    generator: _GeneratorSpy,
    fake_grading,
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session, "u1")
        _add_unit(session, "u2")
        _add_unit(session, "u3", status="proposed")
        session.add(
            SessionDraft(
                unit_id="u1",
                state_json={
                    "stage": "prove",
                    "probe_answer": "a",
                    "learn_note": "b",
                    "probe_done": True,
                    "learn_done": True,
                },
            )
        )
        session.commit()
    attempt = _start(client)
    attempt_id = attempt["id"]

    response = client.post(
        "/api/sessions/u1/prove/submit",
        json=_submit_body(attempt_id),
    )
    assert response.status_code == 200, response.text
    body = response.json()["attempt"]
    assert body["status"] == "graded"
    assert body["graded_at"] is not None
    assert body["answers"] == ANSWERS
    result = body["result"]
    assert result["level_awarded"] == 2
    assert result["unverifiable"] is False
    assert result["missing_points"] == ["Chưa nêu cách sửa."]
    assert result["suggested_blocker_unit_ids"] == ["u2"]
    assert result["model"] == "fake-model"
    assert result["prompt_version"] == "grading-v1"
    assert len(result["criteria"]) == 3
    assert {item["status"] for item in result["criteria"]} == {"verified"}
    assert all(item["met"] is True for item in result["criteria"])
    assert set(result["criteria"][0]) == {
        "task_id",
        "criterion_id",
        "level",
        "met",
        "evidence_quote",
        "note",
        "status",
    }
    assert fake_grading["calls"] == 1

    with session_factory() as session:
        row = session.scalar(select(Attempt).where(Attempt.id == attempt_id))
        assert row.status == "graded"
        assert row.graded_at is not None
        assert row.answers_json == ANSWERS
        assert row.result_json["level_awarded"] == 2
    assert _count(session_factory, UnitEvidence) == 0
    assert _count(session_factory, Debt) == 0

    again = client.post(
        "/api/sessions/u1/prove/submit",
        json=_submit_body(attempt_id),
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "attempt_not_in_progress"

    current = _get_attempt(client)
    assert current["id"] == attempt_id
    assert current["status"] == "graded"
    assert current["result"]["level_awarded"] == 2

    with session_factory() as session:
        draft = session.get(SessionDraft, "u1")
        assert draft.state_json == {
            "stage": "prove",
            "probe_answer": "a",
            "learn_note": "b",
            "probe_done": True,
            "learn_done": True,
        }


def test_start_after_graded_increments_attempt_no(
    api: tuple[TestClient, sessionmaker[Session]],
    generator: _GeneratorSpy,
    fake_grading,
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)
    first = _start(client)
    assert client.post(
        "/api/sessions/u1/prove/submit", json=_submit_body(first["id"])
    ).status_code == 200

    second = _start(client)
    assert second["id"] != first["id"]
    assert second["attempt_no"] == 2
    assert second["status"] == "in_progress"
    assert generator.calls == [1, 2]
    assert _get_attempt(client)["id"] == second["id"]


def test_submit_invalid_submission_returns_422_without_ai_or_db_change(
    api: tuple[TestClient, sessionmaker[Session]],
    generator: _GeneratorSpy,
    fake_grading,
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)
    attempt = _start(client)
    attempt_id = attempt["id"]
    client.put(
        f"/api/sessions/u1/prove/{attempt_id}/answers",
        json={"answers": {"t1": "bài cũ"}},
    )

    missing = client.post(
        "/api/sessions/u1/prove/submit",
        json=_submit_body(attempt_id, {"t1": "chỉ có t1"}),
    )
    assert missing.status_code == 422
    assert missing.json()["error"]["code"] == "invalid_submission"

    empty = client.post(
        "/api/sessions/u1/prove/submit",
        json=_submit_body(attempt_id, {"t1": "có", "t2": "   "}),
    )
    assert empty.status_code == 422
    assert empty.json()["error"]["code"] == "invalid_submission"

    extra = client.post(
        "/api/sessions/u1/prove/submit",
        json=_submit_body(attempt_id, {"t1": "a", "t2": "b", "t9": "c"}),
    )
    assert extra.status_code == 422
    assert extra.json()["error"]["code"] == "invalid_submission"

    bad_type = client.post(
        "/api/sessions/u1/prove/submit",
        json={"attempt_id": "1", "answers": ANSWERS},
    )
    assert bad_type.status_code == 422
    assert bad_type.json()["error"]["code"] == "invalid_submission"

    bad_json = client.post(
        "/api/sessions/u1/prove/submit",
        content=b"not json",
        headers={"content-type": "application/json"},
    )
    assert bad_json.status_code == 422
    assert bad_json.json()["error"]["code"] == "invalid_submission"

    assert fake_grading["calls"] == 0
    current = _get_attempt(client)
    assert current["status"] == "in_progress"
    assert current["answers"] == {"t1": "bài cũ"}
    assert current["result"] == {"model": "fake-model", "prompt_version": "prove-v1"}


def test_submit_ai_error_keeps_in_progress_and_old_answers(
    api: tuple[TestClient, sessionmaker[Session]],
    generator: _GeneratorSpy,
    fake_grading,
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)
    attempt = _start(client)
    attempt_id = attempt["id"]
    client.put(
        f"/api/sessions/u1/prove/{attempt_id}/answers",
        json={"answers": {"t1": "bài cũ"}},
    )
    fake_grading["error"] = LlmCallError(
        "AI chấm lỗi.", detail={"reason": "invalid_output", "pipeline": "grading"}
    )

    response = client.post(
        "/api/sessions/u1/prove/submit",
        json=_submit_body(attempt_id),
    )
    assert response.status_code == 502
    error = response.json()["error"]
    assert error["code"] == "ai_error"
    assert error["detail"]["pipeline"] == "grading"

    current = _get_attempt(client)
    assert current["status"] == "in_progress"
    assert current["answers"] == {"t1": "bài cũ"}
    assert current["graded_at"] is None
    assert current["result"] == {"model": "fake-model", "prompt_version": "prove-v1"}


def test_submit_missing_env_returns_503_and_keeps_state(
    api: tuple[TestClient, sessionmaker[Session]],
    generator: _GeneratorSpy,
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)
    attempt = _start(client)
    attempt_id = attempt["id"]
    client.put(
        f"/api/sessions/u1/prove/{attempt_id}/answers",
        json={"answers": {"t1": "bài cũ"}},
    )
    app.dependency_overrides[prove_router.get_ai_settings] = _empty_settings

    missing_env = client.post(
        "/api/sessions/u1/prove/submit",
        json=_submit_body(attempt_id),
    )
    assert missing_env.status_code == 503
    error = missing_env.json()["error"]
    assert error["code"] == "llm_not_configured"
    assert "LLM_API_KEY" in error["message"]
    current = _get_attempt(client)
    assert current["status"] == "in_progress"
    assert current["answers"] == {"t1": "bài cũ"}
    assert current["graded_at"] is None


def test_submit_fake_quote_marks_unverifiable_after_regrade(
    api: tuple[TestClient, sessionmaker[Session]],
    generator: _GeneratorSpy,
    fake_grading,
) -> None:
    client, session_factory = api
    with session_factory() as session:
        _add_unit(session)
    attempt = _start(client)
    fake_grading["bad_quote"] = True

    response = client.post(
        "/api/sessions/u1/prove/submit",
        json=_submit_body(attempt["id"]),
    )
    assert response.status_code == 200, response.text
    body = response.json()["attempt"]
    assert body["status"] == "graded"
    result = body["result"]
    assert result["unverifiable"] is True
    assert result["level_awarded"] == 1
    assert fake_grading["calls"] == 2
    criteria = {item["criterion_id"]: item for item in result["criteria"]}
    assert criteria["c1"]["status"] == "verified"
    assert criteria["c1"]["met"] is True
    assert criteria["c2"]["status"] == "unverifiable"
    assert criteria["c2"]["met"] is False
    assert criteria["c2"]["evidence_quote"] == ""
    assert criteria["c3"]["status"] == "verified"
    assert criteria["c3"]["met"] is True


def test_submit_unknown_unit_and_attempt_errors(
    api: tuple[TestClient, sessionmaker[Session]],
    generator: _GeneratorSpy,
    fake_grading,
) -> None:
    client, _ = api
    response = client.post(
        "/api/sessions/missing/prove/submit",
        json=_submit_body(1),
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "unit_not_found"

    _, session_factory = api
    with session_factory() as session:
        _add_unit(session, "u1")
        _add_unit(session, "u2")
    unknown = client.post(
        "/api/sessions/u1/prove/submit",
        json=_submit_body(999),
    )
    assert unknown.status_code == 404
    assert unknown.json()["error"]["code"] == "attempt_not_found"

    with session_factory() as session:
        other = Attempt(
            unit_id="u2",
            kind="prove",
            attempt_no=1,
            status="in_progress",
            tasks_json=TASKS,
            answers_json={},
        )
        session.add(other)
        session.commit()
        other_id = other.id
    cross_unit = client.post(
        "/api/sessions/u1/prove/submit",
        json=_submit_body(other_id),
    )
    assert cross_unit.status_code == 404
    assert cross_unit.json()["error"]["code"] == "attempt_not_found"

    with session_factory() as session:
        diagnostic = Attempt(
            unit_id="u1",
            kind="diagnostic",
            attempt_no=1,
            status="in_progress",
            tasks_json=TASKS,
            answers_json={},
        )
        session.add(diagnostic)
        session.commit()
        diagnostic_id = diagnostic.id
    wrong_kind = client.post(
        "/api/sessions/u1/prove/submit",
        json=_submit_body(diagnostic_id),
    )
    assert wrong_kind.status_code == 404
    assert wrong_kind.json()["error"]["code"] == "attempt_not_found"
    assert fake_grading["calls"] == 0
