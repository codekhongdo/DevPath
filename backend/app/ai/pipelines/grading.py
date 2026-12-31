"""Pipeline `grading`: chấm từng tiêu chí, server tự kiểm trích dẫn + suy bậc.

- Gọi `complete_json` tối đa 2 lượt: lượt 2 chỉ khi có tiêu chí `met=true` mà
  trích dẫn thiếu/không có thật trong câu trả lời của đúng task (Q4).
- Sau lượt 2, tiêu chí vẫn lỗi trích dẫn -> `met=false`, `status="unverifiable"`,
  không tính vào bậc.
- `level_awarded` suy tất định phía server theo Q6 (không tin AI).
- `suggested_blocker_unit_ids` chỉ giữ unit active được phép, bỏ unit hiện tại.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict

from app.ai.client import JsonCompletion, complete_json
from app.ai.errors import LlmCallError
from app.ai.pipelines.prove_tasks import validate_tasks_payload
from app.ai.prompts import grading as prompt
from app.config import Settings

VALID_LEVELS = (1, 2, 3)


class InvalidSubmissionError(ValueError):
    """Câu trả lời nộp thiếu/rỗng/sai task — router map thành 422 invalid_submission."""


_QUOTE_PAIRS = (
    ('"', '"'),
    ("'", "'"),
    ("“", "”"),
    ("‘", "’"),
    ("`", "`"),
)


class GradingCriterionOut(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    criterion_id: str
    task_id: str
    met: bool
    evidence_quote: str = ""
    note: str = ""


class GradingOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    criteria: list[GradingCriterionOut]
    missing_points: list[str]
    suggested_blocker_unit_ids: list[str]


@dataclass(frozen=True)
class CatalogUnitRef:
    id: str
    title: str


@dataclass(frozen=True)
class GradingResult:
    criteria: list[dict[str, Any]]
    level_awarded: int
    missing_points: list[str]
    suggested_blocker_unit_ids: list[str]
    unverifiable: bool
    model: str
    prompt_version: str


def normalize_whitespace(text: str) -> str:
    """Gộp mọi khoảng trắng/xuống dòng liên tiếp thành 1 space và strip."""
    if not isinstance(text, str):
        return ""
    return re.sub(r"\s+", " ", text).strip()


def normalize_quote(quote: str) -> str:
    """Chuẩn hoá trích dẫn: bỏ khoảng trắng thừa và cắt ngoặc kép bao quanh."""
    text = normalize_whitespace(quote)
    changed = True
    while changed and len(text) >= 2:
        changed = False
        for left, right in _QUOTE_PAIRS:
            if text.startswith(left) and text.endswith(right):
                text = text[len(left) : len(text) - len(right)].strip()
                changed = True
                break
    return normalize_whitespace(text)


def verify_quote(quote: str, answer: str) -> bool:
    """Trích dẫn (sau chuẩn hoá) có là chuỗi con thật trong câu trả lời không."""
    normalized_quote = normalize_quote(quote)
    if not normalized_quote:
        return False
    return normalized_quote in normalize_whitespace(answer)


def derive_level_awarded(
    criteria: list[dict[str, Any]], target_level: int
) -> int:
    """Q6: bậc cao nhất L mà mọi tiêu chí level ≤ L đều met=true và verified."""
    if isinstance(target_level, bool) or target_level not in VALID_LEVELS:
        raise ValueError("target_level phải là 1, 2 hoặc 3.")
    awarded = 0
    for level in range(1, target_level + 1):
        at_level = [item for item in criteria if item.get("level") == level]
        relevant = [
            item
            for item in criteria
            if isinstance(item.get("level"), int)
            and not isinstance(item.get("level"), bool)
            and item["level"] <= level
        ]
        if (
            at_level
            and relevant
            and all(
                item.get("met") is True and item.get("status") == "verified"
                for item in relevant
            )
        ):
            awarded = level
        else:
            break
    return awarded


def filter_suggested_blockers(
    ids: list[str],
    allowed_ids: set[str] | list[str],
    current_unit_id: str,
) -> list[str]:
    """Lọc gợi ý blocker: chỉ còn unit active được phép, bỏ unit hiện tại, khử trùng."""
    allowed = set(allowed_ids)
    allowed.discard(current_unit_id)
    result: list[str] = []
    seen: set[str] = set()
    for raw in ids:
        if not isinstance(raw, str):
            continue
        unit_id = raw.strip()
        if not unit_id or unit_id in seen or unit_id not in allowed:
            continue
        seen.add(unit_id)
        result.append(unit_id)
    return result


def validate_grading_output(
    output: GradingOutput, tasks: list[dict[str, Any]]
) -> None:
    """Validate output AI khớp đúng bộ tiêu chí của tasks; sai -> ValueError."""
    if not isinstance(output, GradingOutput):
        raise ValueError("output không đúng schema GradingOutput.")
    expected: dict[tuple[str, str], int] = {}
    for task in tasks:
        for criterion in task["criteria"]:
            expected[(task["id"], criterion["id"])] = criterion["level"]

    seen: set[tuple[str, str]] = set()
    for item in output.criteria:
        task_id = item.task_id.strip() if isinstance(item.task_id, str) else ""
        criterion_id = (
            item.criterion_id.strip() if isinstance(item.criterion_id, str) else ""
        )
        if not task_id or not criterion_id:
            raise ValueError("có tiêu chí chấm thiếu task_id hoặc criterion_id.")
        pair = (task_id, criterion_id)
        if pair not in expected:
            raise ValueError(
                f"tiêu chí chấm không thuộc đề: task '{task_id}', criterion '{criterion_id}'."
            )
        if pair in seen:
            raise ValueError(
                f"tiêu chí bị chấm trùng: task '{task_id}', criterion '{criterion_id}'."
            )
        if not isinstance(item.met, bool):
            raise ValueError(
                f"met của tiêu chí '{criterion_id}' phải là true/false."
            )
        seen.add(pair)

    missing = sorted(set(expected) - seen)
    if missing:
        names = ", ".join(f"{task_id}/{criterion_id}" for task_id, criterion_id in missing)
        raise ValueError(f"thiếu kết quả chấm cho tiêu chí: {names}.")


def _evaluate_once(
    output: GradingOutput,
    tasks: list[dict[str, Any]],
    answers: dict[str, str],
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Ghép kết quả chấm với tiêu chí + kiểm trích dẫn từng tiêu chí.

    Trả về (criteria_result, failures). Tiêu chí met=true có trích dẫn không
    xác minh được bị đánh unverifiable/met=false và ghi vào failures để chấm lại.
    """
    by_pair = {
        (item.task_id.strip(), item.criterion_id.strip()): item
        for item in output.criteria
    }
    results: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []

    for task in tasks:
        task_id = task["id"]
        answer = answers[task_id]
        for criterion in task["criteria"]:
            criterion_id = criterion["id"]
            item = by_pair[(task_id, criterion_id)]
            note = item.note.strip() if isinstance(item.note, str) else ""
            quote = item.evidence_quote.strip() if isinstance(item.evidence_quote, str) else ""
            verified = verify_quote(quote, answer)

            if item.met:
                if verified:
                    met = True
                    status = "verified"
                    evidence_quote = quote
                else:
                    reason = (
                        "thiếu evidence_quote"
                        if not normalize_quote(quote)
                        else "evidence_quote không có trong câu trả lời của đúng task"
                    )
                    met = False
                    status = "unverifiable"
                    evidence_quote = ""
                    failures.append(
                        {
                            "task_id": task_id,
                            "criterion_id": criterion_id,
                            "reason": reason,
                        }
                    )
            else:
                met = False
                status = "verified"
                evidence_quote = quote if verified else ""

            results.append(
                {
                    "task_id": task_id,
                    "criterion_id": criterion_id,
                    "level": criterion["level"],
                    "met": met,
                    "evidence_quote": evidence_quote,
                    "note": note,
                    "status": status,
                }
            )
    return results, failures


def _clean_string_list(items: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, str):
            continue
        text = item.strip()
        if text and text not in seen:
            seen.add(text)
            result.append(text)
    return result


def _validate_answers(tasks: list[dict[str, Any]], answers: dict[str, str]) -> None:
    if not isinstance(answers, dict):
        raise InvalidSubmissionError(
            "answers phải là object map task_id -> câu trả lời."
        )
    task_ids = {task["id"] for task in tasks}
    missing = sorted(task_ids - set(answers))
    extra = sorted(set(answers) - task_ids)
    if missing:
        raise InvalidSubmissionError(
            "thiếu câu trả lời cho task: " + ", ".join(missing) + "."
        )
    if extra:
        raise InvalidSubmissionError(
            "có câu trả lời cho task không tồn tại: " + ", ".join(extra) + "."
        )
    for task_id in sorted(task_ids):
        value = answers[task_id]
        if not isinstance(value, str) or not value.strip():
            raise InvalidSubmissionError(
                f"câu trả lời cho task '{task_id}' không được rỗng."
            )


def _call_grading_ai(
    *,
    tasks: list[dict[str, Any]],
    answers: dict[str, str],
    current_unit_id: str,
    catalog_units: list[CatalogUnitRef],
    feedback: list[dict[str, str]] | None,
    settings: Settings | None,
    transport: httpx.BaseTransport | None,
    model: str | None,
) -> JsonCompletion[GradingOutput]:
    prompt_catalog = [
        {"id": unit.id, "title": unit.title}
        for unit in catalog_units
        if unit.id != current_unit_id
    ]
    user_prompt = prompt.build_prompt(
        tasks=tasks,
        answers=answers,
        current_unit_id=current_unit_id,
        catalog_units=prompt_catalog,
        feedback=feedback,
    )
    completion = complete_json(
        user_prompt,
        GradingOutput,
        system=prompt.SYSTEM_PROMPT,
        model=model,
        prompt_version=prompt.PROMPT_VERSION,
        settings=settings,
        transport=transport,
    )
    if not isinstance(completion.data, GradingOutput):
        raise LlmCallError(
            "AI trả về kết quả chấm không đúng schema.",
            detail={"reason": "invalid_output", "pipeline": "grading"},
        )
    try:
        validate_grading_output(completion.data, tasks)
    except ValueError as exc:
        raise LlmCallError(
            f"AI trả về kết quả chấm không hợp lệ: {exc}",
            detail={"reason": "invalid_output", "pipeline": "grading"},
        ) from None
    return completion


def grade_submission(
    tasks: list[dict[str, Any]],
    answers: dict[str, str],
    *,
    current_unit_id: str,
    catalog_units: list[CatalogUnitRef],
    target_level: int | None = None,
    settings: Settings | None = None,
    transport: httpx.BaseTransport | None = None,
    model: str | None = None,
) -> GradingResult:
    """Chấm bài Prove: validate input, gọi AI (chấm lại tối đa 1 lần), suy bậc.

    `catalog_units` phải chỉ gồm unit active do caller lọc từ DB/catalog
    (`status='active'`); pipeline không tự truy vấn DB.
    """
    if not isinstance(current_unit_id, str) or not current_unit_id.strip():
        raise ValueError("current_unit_id không được rỗng.")
    normalized_tasks = validate_tasks_payload(tasks, target_level)
    effective_target = (
        target_level
        if target_level is not None
        else max(c["level"] for task in normalized_tasks for c in task["criteria"])
    )
    _validate_answers(normalized_tasks, answers)

    completion = _call_grading_ai(
        tasks=normalized_tasks,
        answers=answers,
        current_unit_id=current_unit_id,
        catalog_units=catalog_units,
        feedback=None,
        settings=settings,
        transport=transport,
        model=model,
    )
    results, failures = _evaluate_once(completion.data, normalized_tasks, answers)

    if failures:
        completion = _call_grading_ai(
            tasks=normalized_tasks,
            answers=answers,
            current_unit_id=current_unit_id,
            catalog_units=catalog_units,
            feedback=failures,
            settings=settings,
            transport=transport,
            model=model,
        )
        results, _ = _evaluate_once(completion.data, normalized_tasks, answers)

    level_awarded = derive_level_awarded(results, effective_target)
    allowed_ids = {unit.id for unit in catalog_units}
    suggested = filter_suggested_blockers(
        completion.data.suggested_blocker_unit_ids,
        allowed_ids,
        current_unit_id,
    )
    return GradingResult(
        criteria=results,
        level_awarded=level_awarded,
        missing_points=_clean_string_list(completion.data.missing_points),
        suggested_blocker_unit_ids=suggested,
        unverifiable=any(item["status"] == "unverifiable" for item in results),
        model=completion.model,
        prompt_version=completion.prompt_version or prompt.PROMPT_VERSION,
    )
