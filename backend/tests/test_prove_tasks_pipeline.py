"""Test pipeline `prove_tasks`: schema, validate chặt, phủ đủ bậc, lỗi rõ."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.ai import client as client_module
from app.ai.errors import LlmCallError
from app.ai.pipelines import prove_tasks as pipeline
from app.ai.prompts import prove_tasks as prompt_mod
from app.config import Settings
from app.services.session_content import LearnContent

SECRET = "sk-prove-secret-999"

LEARN = LearnContent(
    why="Môi trường ảo giúp tách dependency giữa các project.",
    key_points=("Tạo venv bằng python -m venv .venv", "Kích hoạt venv", "Không commit .venv"),
    self_questions=("Làm sao biết đang dùng Python của venv?",),
)


def make_unit(target_level: int = 2) -> pipeline.UnitContext:
    return pipeline.UnitContext(
        id="py-setup",
        title="Môi trường ảo",
        summary="Tạo và dùng virtual environment cho project Python.",
        domain="python",
        target_level=target_level,
        module="python-basics",
    )


def task_payload(
    task_id: str,
    kind: str = "explain",
    criteria: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "id": task_id,
        "kind": kind,
        "prompt": f"Đề cho {task_id}",
        "criteria": criteria
        if criteria is not None
        else [{"id": f"{task_id}-c1", "level": 1, "statement": "Nêu ý chính"}],
    }


def valid_payload(target_level: int = 2) -> dict[str, Any]:
    tasks = [
        task_payload(
            "t1",
            "explain",
            [
                {"id": "t1-c1", "level": 1, "statement": "Nêu tác dụng của venv"},
                {"id": "t1-c2", "level": 2, "statement": "Nêu cách tạo và kích hoạt venv"},
            ],
        )
    ]
    if target_level == 3:
        tasks[0]["criteria"].append(
            {"id": "t1-c3", "level": 3, "statement": "Chẩn đoán lỗi khi cài nhầm Python"}
        )
    return {"tasks": tasks}


class FakeCompleter:
    def __init__(self, data: Any = None, *, error: Exception | None = None) -> None:
        self.data = data
        self.error = error
        self.calls: list[dict[str, Any]] = []

    def __call__(self, prompt: str, schema: type, **kwargs: Any):
        self.calls.append({"prompt": prompt, "schema": schema, **kwargs})
        if self.error is not None:
            raise self.error
        data = self.data() if callable(self.data) else self.data
        return client_module.JsonCompletion(
            data=data,
            model=kwargs.get("model") or "fake-model",
            prompt_version=kwargs.get("prompt_version"),
        )


def install_fake(monkeypatch: pytest.MonkeyPatch, fake: FakeCompleter) -> None:
    monkeypatch.setattr(pipeline, "complete_json", fake)


def test_generate_returns_validated_tasks_and_metadata(monkeypatch):
    raw = pipeline.ProveTasksOutput.model_validate(
        {
            "tasks": [
                {
                    "id": " t1 ",
                    "kind": "explain",
                    "prompt": " Giải thích tác dụng của venv. ",
                    "criteria": [
                        {"id": " t1-c1 ", "level": 1, "statement": " Nêu tác dụng. "}
                    ],
                },
                {
                    "id": "t2",
                    "kind": "write_snippet",
                    "prompt": "Viết lệnh tạo venv.",
                    "criteria": [
                        {"id": "t2-c1", "level": 2, "statement": "Viết đúng lệnh."}
                    ],
                },
            ]
        }
    )
    fake = FakeCompleter(raw)
    install_fake(monkeypatch, fake)

    result = pipeline.generate_prove_tasks(
        make_unit(2),
        LEARN,
        attempt_no=2,
        settings=Settings(
            _env_file=None,
            llm_base_url="https://llm.example/v1",
            llm_api_key=SECRET,
            llm_model="main-model",
        ),
    )

    assert result.model == "fake-model"
    assert result.prompt_version == prompt_mod.PROMPT_VERSION
    assert result.tasks == [
        {
            "id": "t1",
            "kind": "explain",
            "prompt": "Giải thích tác dụng của venv.",
            "criteria": [{"id": "t1-c1", "level": 1, "statement": "Nêu tác dụng."}],
        },
        {
            "id": "t2",
            "kind": "write_snippet",
            "prompt": "Viết lệnh tạo venv.",
            "criteria": [{"id": "t2-c1", "level": 2, "statement": "Viết đúng lệnh."}],
        },
    ]
    assert len(fake.calls) == 1
    call = fake.calls[0]
    assert call["schema"] is pipeline.ProveTasksOutput
    assert call["system"] == prompt_mod.SYSTEM_PROMPT
    assert call["prompt_version"] == prompt_mod.PROMPT_VERSION
    assert "Môi trường ảo" in call["prompt"]
    assert "Tạo venv bằng python -m venv .venv" in call["prompt"]
    assert "attempt_no" in call["prompt"] and "2" in call["prompt"]
    assert SECRET not in call["prompt"]


def test_single_task_target_level_1_is_accepted(monkeypatch):
    raw = pipeline.ProveTasksOutput.model_validate(
        {
            "tasks": [
                task_payload(
                    "t1",
                    "explain",
                    [{"id": "t1-c1", "level": 1, "statement": "Nêu tác dụng."}],
                )
            ]
        }
    )
    install_fake(monkeypatch, FakeCompleter(raw))

    result = pipeline.generate_prove_tasks(make_unit(1), LEARN, attempt_no=1)

    assert len(result.tasks) == 1
    assert result.tasks[0]["criteria"][0]["level"] == 1


def test_missing_criterion_for_any_level_is_rejected(monkeypatch):
    payload = {
        "tasks": [
            task_payload(
                "t1",
                "explain",
                [
                    {"id": "t1-c1", "level": 1, "statement": "Bậc 1"},
                    {"id": "t1-c3", "level": 3, "statement": "Bậc 3"},
                ],
            )
        ]
    }
    raw = pipeline.ProveTasksOutput.model_validate(payload)
    fake = FakeCompleter(raw)
    install_fake(monkeypatch, fake)

    with pytest.raises(LlmCallError) as exc_info:
        pipeline.generate_prove_tasks(make_unit(3), LEARN, attempt_no=1)

    err = exc_info.value
    assert err.code == "ai_error"
    assert err.status_code == 502
    assert "bậc: 2" in err.message
    assert err.detail == {"reason": "invalid_output", "pipeline": "prove_tasks"}
    assert SECRET not in err.message
    assert len(fake.calls) == 1


def test_missing_level_3_for_target_3_is_rejected():
    raw = pipeline.ProveTasksOutput.model_validate(valid_payload(2))
    with pytest.raises(ValueError, match="bậc: 3"):
        pipeline.validate_prove_tasks(raw, 3)


@pytest.mark.parametrize(
    "payload",
    [
        {"tasks": []},
        {"tasks": [task_payload(f"t{i}") for i in range(4)]},
        {
            "tasks": [
                task_payload(
                    "t1",
                    criteria=[
                        {"id": f"c{i}", "level": 1, "statement": "x"} for i in range(5)
                    ],
                )
            ]
        },
        {
            "tasks": [
                task_payload(
                    "t1",
                    criteria=[{"id": "c1", "level": 4, "statement": "x"}],
                )
            ]
        },
        {"tasks": [task_payload("t1", kind="unknown")]},
        {"tasks": [task_payload("t1")], "extra": "không được phép"},
    ],
)
def test_schema_rejects_wrong_count_kind_level_or_extra(payload):
    with pytest.raises(ValidationError):
        pipeline.ProveTasksOutput.model_validate(payload)


@pytest.mark.parametrize(
    ("payload", "match"),
    [
        (
            {
                "tasks": [
                    task_payload("t1"),
                    task_payload("t1"),
                ]
            },
            "task id bị trùng",
        ),
        (
            {
                "tasks": [
                    task_payload(
                        "t1",
                        criteria=[
                            {"id": "c1", "level": 1, "statement": "x"},
                            {"id": "c1", "level": 2, "statement": "y"},
                        ],
                    )
                ]
            },
            "criterion id bị trùng",
        ),
        (
            {
                "tasks": [
                    task_payload(
                        "t1",
                        criteria=[
                            {"id": "c1", "level": 1, "statement": "x"},
                            {"id": "c2", "level": 2, "statement": "y"},
                        ],
                    ),
                    task_payload(
                        "t2",
                        criteria=[
                            {"id": "c2", "level": 1, "statement": "z"},
                            {"id": "c3", "level": 2, "statement": "w"},
                        ],
                    ),
                ]
            },
            "criterion id bị trùng",
        ),
        (
            {
                "tasks": [
                    {
                        "id": "t1",
                        "kind": "explain",
                        "prompt": "   ",
                        "criteria": [{"id": "c1", "level": 1, "statement": "x"}],
                    }
                ]
            },
            "thiếu prompt",
        ),
        (
            {
                "tasks": [
                    task_payload(
                        "t1",
                        criteria=[{"id": "c1", "level": 1, "statement": "  "}],
                    )
                ]
            },
            "thiếu statement",
        ),
        (
            {
                "tasks": [
                    task_payload(
                        "t1",
                        criteria=[{"id": "c1", "level": 3, "statement": "x"}],
                    )
                ]
            },
            "ngoài khoảng 1..2",
        ),
    ],
)
def test_semantic_validation_rejects_duplicate_ids_empty_text_or_out_of_range_level(
    payload, match
):
    raw = pipeline.ProveTasksOutput.model_validate(payload)
    with pytest.raises(ValueError, match=match):
        pipeline.validate_prove_tasks(raw, 2)


def test_pipeline_wraps_semantic_validation_error_as_ai_error(monkeypatch):
    raw = pipeline.ProveTasksOutput.model_validate(
        {
            "tasks": [
                task_payload(
                    "t1",
                    criteria=[
                        {"id": "c1", "level": 1, "statement": "x"},
                        {"id": "c1", "level": 2, "statement": "y"},
                    ],
                )
            ]
        }
    )
    install_fake(monkeypatch, FakeCompleter(raw))

    with pytest.raises(LlmCallError) as exc_info:
        pipeline.generate_prove_tasks(make_unit(2), LEARN, attempt_no=1)

    assert "criterion id bị trùng" in exc_info.value.message
    assert exc_info.value.detail["pipeline"] == "prove_tasks"


@pytest.mark.parametrize(
    ("unit_overrides", "attempt_no", "learn", "match"),
    [
        ({"target_level": 4}, 1, LEARN, "target_level"),
        ({"title": "  "}, 1, LEARN, "title"),
        ({}, 0, LEARN, "attempt_no"),
        ({}, 1, LearnContent(why="", key_points=("a",), self_questions=("q",)), "why"),
        ({}, 1, LearnContent(why="w", key_points=(), self_questions=("q",)), "key_points"),
    ],
)
def test_invalid_inputs_are_rejected_before_calling_ai(
    monkeypatch, unit_overrides, attempt_no, learn, match
):
    fake = FakeCompleter(pipeline.ProveTasksOutput.model_validate(valid_payload()))
    install_fake(monkeypatch, fake)
    unit = make_unit()
    unit = pipeline.UnitContext(**{**unit.__dict__, **unit_overrides})

    with pytest.raises(ValueError, match=match):
        pipeline.generate_prove_tasks(unit, learn, attempt_no=attempt_no)

    assert fake.calls == []


def test_accepts_upper_bound_three_tasks_with_four_criteria(monkeypatch):
    payload = {
        "tasks": [
            task_payload(
                "t1",
                "explain",
                [
                    {"id": "t1-c1", "level": 1, "statement": "a"},
                    {"id": "t1-c2", "level": 1, "statement": "b"},
                    {"id": "t1-c3", "level": 2, "statement": "c"},
                    {"id": "t1-c4", "level": 2, "statement": "d"},
                ],
            ),
            task_payload(
                "t2",
                "read_code",
                [
                    {"id": "t2-c1", "level": 1, "statement": "e"},
                    {"id": "t2-c2", "level": 2, "statement": "f"},
                ],
            ),
            task_payload(
                "t3",
                "write_snippet",
                [{"id": "t3-c1", "level": 2, "statement": "g"}],
            ),
        ]
    }
    raw = pipeline.ProveTasksOutput.model_validate(payload)
    install_fake(monkeypatch, FakeCompleter(raw))

    result = pipeline.generate_prove_tasks(make_unit(2), LEARN, attempt_no=1)

    assert [task["id"] for task in result.tasks] == ["t1", "t2", "t3"]
    assert len(result.tasks[0]["criteria"]) == 4


def test_prompt_constants_have_version():
    assert prompt_mod.PROMPT_VERSION
    assert prompt_mod.PROMPT_TEMPLATE.version == prompt_mod.PROMPT_VERSION
    assert prompt_mod.PROMPT_TEMPLATE.system == prompt_mod.SYSTEM_PROMPT


def test_validate_tasks_payload_accepts_valid_and_rejects_missing_coverage():
    valid = pipeline.validate_tasks_payload(valid_payload(2)["tasks"], 2)
    assert valid[0]["id"] == "t1"

    bad = [
        task_payload(
            "t1",
            criteria=[{"id": "c1", "level": 1, "statement": "x"}],
        )
    ]
    with pytest.raises(ValueError, match="bậc: 2"):
        pipeline.validate_tasks_payload(bad, 2)
    with pytest.raises(ValueError):
        pipeline.validate_tasks_payload([], 2)
