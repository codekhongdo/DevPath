"""Test pipeline `grading`: map tiêu chí, kiểm trích dẫn, chấm lại 1 lần, suy bậc."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.ai import client as client_module
from app.ai.errors import LlmCallError
from app.ai.pipelines import grading as pipeline
from app.ai.prompts import grading as prompt_mod
from app.config import Settings

SECRET = "sk-grading-secret-888"

TASKS: list[dict[str, Any]] = [
    {
        "id": "t1",
        "kind": "explain",
        "prompt": "Giải thích tác dụng của venv.",
        "criteria": [
            {"id": "t1-c1", "level": 1, "statement": "Nêu tác dụng của venv"},
            {"id": "t1-c2", "level": 2, "statement": "Nêu cách tạo venv"},
        ],
    },
    {
        "id": "t2",
        "kind": "write_snippet",
        "prompt": "Viết lệnh tạo venv.",
        "criteria": [
            {"id": "t2-c1", "level": 2, "statement": "Viết đúng lệnh tạo venv"}
        ],
    },
]

ANSWERS = {
    "t1": "Venv giúp tách môi trường.\n\nTạo bằng python -m venv .venv.",
    "t2": "python -m venv .venv",
}

CATALOG = [
    pipeline.CatalogUnitRef(id="py-setup", title="Môi trường ảo"),
    pipeline.CatalogUnitRef(id="py-syntax", title="Kiểu dữ liệu"),
    pipeline.CatalogUnitRef(id="py-functions", title="Hàm"),
]


def entry(
    task_id: str,
    criterion_id: str,
    met: bool,
    quote: str = "",
    note: str = "ổn",
) -> dict[str, Any]:
    return {
        "task_id": task_id,
        "criterion_id": criterion_id,
        "met": met,
        "evidence_quote": quote,
        "note": note,
    }


def make_output(
    entries: list[dict[str, Any]],
    *,
    missing: list[str] | None = None,
    blockers: list[str] | None = None,
) -> pipeline.GradingOutput:
    return pipeline.GradingOutput.model_validate(
        {
            "criteria": entries,
            "missing_points": missing or [],
            "suggested_blocker_unit_ids": blockers or [],
        }
    )


def all_valid_output(**kwargs: Any) -> pipeline.GradingOutput:
    return make_output(
        [
            entry("t1", "t1-c1", True, "Venv giúp tách môi trường."),
            entry("t1", "t1-c2", True, "Tạo bằng python -m venv .venv."),
            entry("t2", "t2-c1", True, "python -m venv .venv"),
        ],
        **kwargs,
    )


class FakeGradingCompleter:
    def __init__(self, responses: list[Any]) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def __call__(self, prompt: str, schema: type, **kwargs: Any):
        index = len(self.calls)
        self.calls.append({"prompt": prompt, "schema": schema, **kwargs})
        item = self.responses[min(index, len(self.responses) - 1)]
        if isinstance(item, Exception):
            raise item
        return client_module.JsonCompletion(
            data=item,
            model=kwargs.get("model") or "fake-model",
            prompt_version=kwargs.get("prompt_version"),
        )


def install_fake(monkeypatch: pytest.MonkeyPatch, fake: FakeGradingCompleter) -> None:
    monkeypatch.setattr(pipeline, "complete_json", fake)


def run_grade(monkeypatch, responses: list[Any], **kwargs: Any):
    fake = FakeGradingCompleter(responses)
    install_fake(monkeypatch, fake)
    target_level = kwargs.pop("target_level", 2)
    result = pipeline.grade_submission(
        TASKS,
        ANSWERS,
        current_unit_id="py-setup",
        catalog_units=CATALOG,
        target_level=target_level,
        settings=Settings(
            _env_file=None,
            llm_base_url="https://llm.example/v1",
            llm_api_key=SECRET,
            llm_model="main-model",
        ),
        **kwargs,
    )
    return result, fake


def test_all_verified_awards_target_and_filters_blockers(monkeypatch):
    output = all_valid_output(
        missing=["  Thiếu ví dụ  ", "", "Thiếu ví dụ"],
        blockers=["py-syntax", "ghost", "py-setup", "py-syntax", " py-functions "],
    )
    result, fake = run_grade(monkeypatch, [output])

    assert len(fake.calls) == 1
    call = fake.calls[0]
    assert call["schema"] is pipeline.GradingOutput
    assert call["system"] == prompt_mod.SYSTEM_PROMPT
    assert call["prompt_version"] == prompt_mod.PROMPT_VERSION
    assert "Giải thích tác dụng của venv." in call["prompt"]
    assert "python -m venv .venv" in call["prompt"]
    assert "py-syntax: Kiểu dữ liệu" in call["prompt"]
    assert "py-setup: Môi trường ảo" not in call["prompt"]
    assert SECRET not in call["prompt"]

    assert result.model == "fake-model"
    assert result.prompt_version == prompt_mod.PROMPT_VERSION
    assert result.level_awarded == 2
    assert result.unverifiable is False
    assert result.missing_points == ["Thiếu ví dụ"]
    assert result.suggested_blocker_unit_ids == ["py-syntax", "py-functions"]
    assert result.criteria == [
        {
            "task_id": "t1",
            "criterion_id": "t1-c1",
            "level": 1,
            "met": True,
            "evidence_quote": "Venv giúp tách môi trường.",
            "note": "ổn",
            "status": "verified",
        },
        {
            "task_id": "t1",
            "criterion_id": "t1-c2",
            "level": 2,
            "met": True,
            "evidence_quote": "Tạo bằng python -m venv .venv.",
            "note": "ổn",
            "status": "verified",
        },
        {
            "task_id": "t2",
            "criterion_id": "t2-c1",
            "level": 2,
            "met": True,
            "evidence_quote": "python -m venv .venv",
            "note": "ổn",
            "status": "verified",
        },
    ]


def test_quote_with_different_whitespace_and_surrounding_quotes_is_verified():
    assert pipeline.verify_quote(
        '"Tạo bằng   python -m venv\n.venv."',
        "Venv giúp tách môi trường.\n\nTạo bằng python -m venv .venv.",
    )
    assert pipeline.verify_quote("“python   -m venv”", "dùng python -m venv .venv")
    assert pipeline.verify_quote("'hello'", "hello world")
    assert not pipeline.verify_quote("", "hello world")
    assert not pipeline.verify_quote("   ", "hello world")
    assert not pipeline.verify_quote('""', "hello world")
    assert not pipeline.verify_quote("HELLO", "hello world")


def test_fabricated_quote_triggers_one_regrade_then_verified(monkeypatch):
    first = make_output(
        [
            entry("t1", "t1-c1", True, "Venv giúp tách môi trường."),
            entry("t1", "t1-c2", True, "đoạn bịa không có trong bài"),
            entry("t2", "t2-c1", True, "python -m venv .venv"),
        ]
    )
    second = all_valid_output()
    result, fake = run_grade(monkeypatch, [first, second])

    assert len(fake.calls) == 2
    assert "t1-c2" in fake.calls[1]["prompt"]
    assert "không có trong câu trả lời" in fake.calls[1]["prompt"]
    assert result.unverifiable is False
    assert result.level_awarded == 2
    assert all(item["status"] == "verified" for item in result.criteria)


def test_fabricated_quote_twice_becomes_unverifiable_and_not_counted(monkeypatch):
    bad = make_output(
        [
            entry("t1", "t1-c1", True, "Venv giúp tách môi trường."),
            entry("t1", "t1-c2", True, "đoạn bịa không có trong bài"),
            entry("t2", "t2-c1", False, ""),
        ]
    )
    result, fake = run_grade(monkeypatch, [bad, bad])

    assert len(fake.calls) == 2
    by_id = {item["criterion_id"]: item for item in result.criteria}
    assert by_id["t1-c1"]["met"] is True
    assert by_id["t1-c1"]["status"] == "verified"
    assert by_id["t1-c2"]["met"] is False
    assert by_id["t1-c2"]["status"] == "unverifiable"
    assert by_id["t1-c2"]["evidence_quote"] == ""
    assert by_id["t2-c1"]["met"] is False
    assert by_id["t2-c1"]["status"] == "verified"
    assert result.unverifiable is True
    assert result.level_awarded == 1


def test_missing_quote_triggers_regrade_and_then_unverifiable(monkeypatch):
    bad = make_output(
        [
            entry("t1", "t1-c1", True, "Venv giúp tách môi trường."),
            entry("t1", "t1-c2", True, "   "),
            entry("t2", "t2-c1", False, ""),
        ]
    )
    result, fake = run_grade(monkeypatch, [bad, bad])

    assert len(fake.calls) == 2
    assert "thiếu evidence_quote" in fake.calls[1]["prompt"]
    by_id = {item["criterion_id"]: item for item in result.criteria}
    assert by_id["t1-c2"]["met"] is False
    assert by_id["t1-c2"]["status"] == "unverifiable"
    assert result.level_awarded == 1
    assert result.unverifiable is True


def test_quote_must_belong_to_the_same_task(monkeypatch):
    cross_task = make_output(
        [
            entry("t1", "t1-c1", True, "Venv giúp tách môi trường."),
            entry("t1", "t1-c2", True, "Tạo bằng python -m venv .venv."),
            entry("t2", "t2-c1", True, "Venv giúp tách môi trường."),
        ]
    )
    result, fake = run_grade(monkeypatch, [cross_task, cross_task])

    assert len(fake.calls) == 2
    by_id = {item["criterion_id"]: item for item in result.criteria}
    assert by_id["t2-c1"]["met"] is False
    assert by_id["t2-c1"]["status"] == "unverifiable"
    assert result.level_awarded == 1
    assert result.unverifiable is True


def test_no_criterion_met_awards_zero_and_no_regrade(monkeypatch):
    none_met = make_output(
        [
            entry("t1", "t1-c1", False, "trích dẫn bịa", note="chưa nêu"),
            entry("t1", "t1-c2", False, ""),
            entry("t2", "t2-c1", False, ""),
        ],
        missing=["Cần nêu tác dụng của venv"],
    )
    result, fake = run_grade(monkeypatch, [none_met])

    assert len(fake.calls) == 1
    assert result.level_awarded == 0
    assert result.unverifiable is False
    assert result.missing_points == ["Cần nêu tác dụng của venv"]
    assert all(item["met"] is False for item in result.criteria)
    # Trích dẫn không xác minh của tiêu chí met=false không được giữ lại.
    assert all(item["evidence_quote"] == "" for item in result.criteria)


@pytest.mark.parametrize(
    ("criteria", "target_level", "expected"),
    [
        (
            [
                {"level": 1, "met": True, "status": "verified"},
                {"level": 2, "met": True, "status": "verified"},
                {"level": 3, "met": True, "status": "verified"},
            ],
            3,
            3,
        ),
        (
            [
                {"level": 1, "met": True, "status": "verified"},
                {"level": 2, "met": True, "status": "unverifiable"},
                {"level": 3, "met": True, "status": "verified"},
            ],
            3,
            1,
        ),
        (
            [
                {"level": 1, "met": False, "status": "verified"},
                {"level": 2, "met": True, "status": "verified"},
            ],
            2,
            0,
        ),
        (
            [
                {"level": 1, "met": True, "status": "verified"},
                {"level": 2, "met": True, "status": "verified"},
                {"level": 3, "met": False, "status": "verified"},
            ],
            3,
            2,
        ),
        (
            [{"level": 1, "met": True, "status": "verified"}],
            3,
            1,
        ),
        ([], 2, 0),
    ],
)
def test_derive_level_awarded_is_deterministic(criteria, target_level, expected):
    assert pipeline.derive_level_awarded(criteria, target_level) == expected


def test_derive_level_awarded_rejects_invalid_target_level():
    with pytest.raises(ValueError):
        pipeline.derive_level_awarded([], 4)


@pytest.mark.parametrize(
    "entries",
    [
        # thiếu t1-c2
        [
            entry("t1", "t1-c1", True, "Venv giúp tách môi trường."),
            entry("t2", "t2-c1", True, "python -m venv .venv"),
        ],
        # tiêu chí lạ
        [
            entry("t1", "t1-c1", True, "Venv giúp tách môi trường."),
            entry("t1", "t1-c2", True, "Tạo bằng python -m venv .venv."),
            entry("t2", "t2-c1", True, "python -m venv .venv"),
            entry("t9", "c9", False, ""),
        ],
        # trùng tiêu chí
        [
            entry("t1", "t1-c1", True, "Venv giúp tách môi trường."),
            entry("t1", "t1-c1", True, "Venv giúp tách môi trường."),
            entry("t1", "t1-c2", True, "Tạo bằng python -m venv .venv."),
            entry("t2", "t2-c1", True, "python -m venv .venv"),
        ],
        # thiếu task_id
        [
            entry("", "t1-c1", True, "Venv giúp tách môi trường."),
            entry("t1", "t1-c2", True, "Tạo bằng python -m venv .venv."),
            entry("t2", "t2-c1", True, "python -m venv .venv"),
        ],
    ],
)
def test_structurally_invalid_output_raises_ai_error(monkeypatch, entries):
    output = make_output(entries)
    fake = FakeGradingCompleter([output])
    install_fake(monkeypatch, fake)

    with pytest.raises(LlmCallError) as exc_info:
        pipeline.grade_submission(
            TASKS,
            ANSWERS,
            current_unit_id="py-setup",
            catalog_units=CATALOG,
            target_level=2,
        )

    err = exc_info.value
    assert err.code == "ai_error"
    assert err.status_code == 502
    assert err.detail == {"reason": "invalid_output", "pipeline": "grading"}
    assert SECRET not in err.message
    assert len(fake.calls) == 1


def test_second_call_structurally_invalid_raises_ai_error(monkeypatch):
    first = make_output(
        [
            entry("t1", "t1-c1", True, "Venv giúp tách môi trường."),
            entry("t1", "t1-c2", True, "đoạn bịa"),
            entry("t2", "t2-c1", True, "python -m venv .venv"),
        ]
    )
    second = make_output(
        [
            entry("t1", "t1-c1", True, "Venv giúp tách môi trường."),
            entry("t2", "t2-c1", True, "python -m venv .venv"),
        ]
    )
    fake = FakeGradingCompleter([first, second])
    install_fake(monkeypatch, fake)

    with pytest.raises(LlmCallError) as exc_info:
        pipeline.grade_submission(
            TASKS,
            ANSWERS,
            current_unit_id="py-setup",
            catalog_units=CATALOG,
            target_level=2,
        )

    assert "thiếu kết quả chấm" in exc_info.value.message
    assert len(fake.calls) == 2


@pytest.mark.parametrize(
    ("answers", "match"),
    [
        ({"t1": ANSWERS["t1"]}, "thiếu câu trả lời"),
        ({"t1": "   ", "t2": ANSWERS["t2"]}, "không được rỗng"),
        ({**ANSWERS, "t9": "lạ"}, "không tồn tại"),
        ({"t1": 123, "t2": ANSWERS["t2"]}, "không được rỗng"),
    ],
)
def test_invalid_answers_are_rejected_before_calling_ai(monkeypatch, answers, match):
    fake = FakeGradingCompleter([all_valid_output()])
    install_fake(monkeypatch, fake)

    with pytest.raises(pipeline.InvalidSubmissionError, match=match):
        pipeline.grade_submission(
            TASKS,
            answers,
            current_unit_id="py-setup",
            catalog_units=CATALOG,
            target_level=2,
        )

    assert fake.calls == []


def test_target_level_none_is_inferred_from_tasks(monkeypatch):
    result, _ = run_grade(monkeypatch, [all_valid_output()], target_level=None)
    assert result.level_awarded == 2


def test_invalid_tasks_rejected_before_calling_ai(monkeypatch):
    fake = FakeGradingCompleter([all_valid_output()])
    install_fake(monkeypatch, fake)
    bad_tasks = [
        {
            "id": "t1",
            "kind": "explain",
            "prompt": "x",
            "criteria": [{"id": "c1", "level": 1, "statement": "x"}],
        }
    ]

    with pytest.raises(ValueError, match="bậc: 2"):
        pipeline.grade_submission(
            bad_tasks,
            {"t1": "câu trả lời"},
            current_unit_id="py-setup",
            catalog_units=CATALOG,
            target_level=2,
        )

    assert fake.calls == []


def test_ai_cannot_add_level_awarded_or_extra_fields():
    payload = {
        "criteria": [entry("t1", "t1-c1", True, "x")],
        "missing_points": [],
        "suggested_blocker_unit_ids": [],
        "level_awarded": 3,
    }
    with pytest.raises(ValidationError):
        pipeline.GradingOutput.model_validate(payload)

    bad_criterion = {
        "criteria": [
            {**entry("t1", "t1-c1", True, "x"), "level": 3},
        ],
        "missing_points": [],
        "suggested_blocker_unit_ids": [],
    }
    with pytest.raises(ValidationError):
        pipeline.GradingOutput.model_validate(bad_criterion)


def test_filter_suggested_blockers_unit_function():
    assert pipeline.filter_suggested_blockers(
        ["a", "b", "a", "current", "ghost", "", "  b  "],
        {"a", "b", "current"},
        "current",
    ) == ["a", "b"]


def test_prompt_constants_have_version():
    assert prompt_mod.PROMPT_VERSION
    assert prompt_mod.PROMPT_TEMPLATE.version == prompt_mod.PROMPT_VERSION
    assert prompt_mod.PROMPT_TEMPLATE.system == prompt_mod.SYSTEM_PROMPT
