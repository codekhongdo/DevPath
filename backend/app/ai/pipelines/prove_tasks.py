"""Pipeline `prove_tasks`: sinh 1–3 task Prove text từ unit + brief Learn tĩnh.

Không ghi DB. Gọi `complete_json`, validate chặt output (id không trùng, mỗi task
1–4 tiêu chí, level 1..target_level, phủ đủ mọi bậc 1..target_level) rồi trả
kèm `model` + `prompt_version`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.ai.client import complete_json
from app.ai.errors import LlmCallError
from app.ai.prompts import prove_tasks as prompt
from app.config import Settings
from app.services.session_content import LearnContent

TaskKind = Literal["explain", "read_code", "write_snippet"]
VALID_LEVELS = (1, 2, 3)
MIN_TASKS = 1
MAX_TASKS = 3
MIN_CRITERIA = 1
MAX_CRITERIA = 4


class CriterionModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    id: str
    level: int = Field(ge=1, le=3)
    statement: str


class TaskModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    id: str
    kind: TaskKind
    prompt: str
    criteria: list[CriterionModel] = Field(min_length=MIN_CRITERIA, max_length=MAX_CRITERIA)


class ProveTasksOutput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    tasks: list[TaskModel] = Field(min_length=MIN_TASKS, max_length=MAX_TASKS)


@dataclass(frozen=True)
class UnitContext:
    id: str
    title: str
    summary: str
    domain: str
    target_level: int
    module: str


@dataclass(frozen=True)
class ProveTasksResult:
    tasks: list[dict[str, Any]]
    model: str
    prompt_version: str


def _non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_task_models(
    tasks: list[TaskModel], target_level: int
) -> list[dict[str, Any]]:
    """Validate nghiệp vụ danh sách task; lỗi -> ValueError rõ ràng.

    Trả về tasks đã chuẩn hoá (strip chuỗi) để lưu `tasks_json`.
    """
    if isinstance(target_level, bool) or target_level not in VALID_LEVELS:
        raise ValueError("target_level phải là 1, 2 hoặc 3.")
    if not (MIN_TASKS <= len(tasks) <= MAX_TASKS):
        raise ValueError(f"đề phải có từ {MIN_TASKS} đến {MAX_TASKS} task.")

    seen_task_ids: set[str] = set()
    seen_criterion_ids: set[str] = set()
    levels: set[int] = set()
    normalized: list[dict[str, Any]] = []

    for task in tasks:
        task_id = task.id.strip() if isinstance(task.id, str) else ""
        if not task_id:
            raise ValueError("task id không được rỗng.")
        if task_id in seen_task_ids:
            raise ValueError(f"task id bị trùng: '{task_id}'.")
        seen_task_ids.add(task_id)

        if task.kind not in ("explain", "read_code", "write_snippet"):
            raise ValueError(f"task '{task_id}' có kind không hợp lệ: '{task.kind}'.")
        if not _non_empty_str(task.prompt):
            raise ValueError(f"task '{task_id}' thiếu prompt.")
        if not (MIN_CRITERIA <= len(task.criteria) <= MAX_CRITERIA):
            raise ValueError(
                f"task '{task_id}' phải có từ {MIN_CRITERIA} đến {MAX_CRITERIA} tiêu chí."
            )

        criteria_out: list[dict[str, Any]] = []
        for criterion in task.criteria:
            criterion_id = criterion.id.strip() if isinstance(criterion.id, str) else ""
            if not criterion_id:
                raise ValueError(f"task '{task_id}' có tiêu chí thiếu id.")
            if criterion_id in seen_criterion_ids:
                raise ValueError(f"criterion id bị trùng: '{criterion_id}'.")
            seen_criterion_ids.add(criterion_id)

            level = criterion.level
            if isinstance(level, bool) or not isinstance(level, int):
                raise ValueError(
                    f"tiêu chí '{criterion_id}' có level không phải số nguyên."
                )
            if not (1 <= level <= target_level):
                raise ValueError(
                    f"tiêu chí '{criterion_id}' có level {level} ngoài khoảng 1..{target_level}."
                )
            if not _non_empty_str(criterion.statement):
                raise ValueError(f"tiêu chí '{criterion_id}' thiếu statement.")
            levels.add(level)
            criteria_out.append(
                {
                    "id": criterion_id,
                    "level": level,
                    "statement": criterion.statement.strip(),
                }
            )

        normalized.append(
            {
                "id": task_id,
                "kind": task.kind,
                "prompt": task.prompt.strip(),
                "criteria": criteria_out,
            }
        )

    missing_levels = sorted(set(range(1, target_level + 1)) - levels)
    if missing_levels:
        raise ValueError(
            "đề thiếu tiêu chí cho bậc: "
            + ", ".join(str(level) for level in missing_levels)
            + f" (mỗi bậc 1..{target_level} phải có ít nhất 1 tiêu chí)."
        )
    return normalized


def validate_prove_tasks(
    output: ProveTasksOutput, target_level: int
) -> list[dict[str, Any]]:
    """Validate output AI của `prove_tasks`."""
    if not isinstance(output, ProveTasksOutput):
        raise ValueError("output không đúng schema ProveTasksOutput.")
    return validate_task_models(output.tasks, target_level)


def validate_tasks_payload(
    tasks: list[Any], target_level: int | None = None
) -> list[dict[str, Any]]:
    """Validate `tasks_json` đã lưu (hoặc input pipeline grading)."""
    if not isinstance(tasks, list) or not tasks:
        raise ValueError("tasks phải là danh sách không rỗng.")
    models = [TaskModel.model_validate(item) for item in tasks]
    if target_level is None:
        levels = [c.level for task in models for c in task.criteria]
        if not levels:
            raise ValueError("tasks không có tiêu chí nào.")
        target_level = max(levels)
    return validate_task_models(models, target_level)


def _validate_inputs(unit: UnitContext, learn: LearnContent, attempt_no: int) -> None:
    if isinstance(unit.target_level, bool) or unit.target_level not in VALID_LEVELS:
        raise ValueError("unit.target_level phải là 1, 2 hoặc 3.")
    for field in ("id", "title", "summary", "domain", "module"):
        if not _non_empty_str(getattr(unit, field)):
            raise ValueError(f"unit.{field} không được rỗng.")
    if isinstance(attempt_no, bool) or not isinstance(attempt_no, int) or attempt_no < 1:
        raise ValueError("attempt_no phải là số nguyên dương.")
    if not _non_empty_str(learn.why):
        raise ValueError("brief Learn thiếu why.")
    if not learn.key_points:
        raise ValueError("brief Learn thiếu key_points.")
    if not learn.self_questions:
        raise ValueError("brief Learn thiếu self_questions.")


def generate_prove_tasks(
    unit: UnitContext,
    learn: LearnContent,
    *,
    attempt_no: int,
    settings: Settings | None = None,
    transport: httpx.BaseTransport | None = None,
    model: str | None = None,
) -> ProveTasksResult:
    """Sinh đề Prove từ unit + brief Learn; output sai -> LlmCallError (ai_error)."""
    _validate_inputs(unit, learn, attempt_no)
    user_prompt = prompt.build_prompt(
        unit_id=unit.id,
        module=unit.module,
        domain=unit.domain,
        title=unit.title,
        summary=unit.summary,
        target_level=unit.target_level,
        attempt_no=attempt_no,
        learn_why=learn.why,
        learn_key_points=learn.key_points,
        learn_self_questions=learn.self_questions,
    )
    completion = complete_json(
        user_prompt,
        ProveTasksOutput,
        system=prompt.SYSTEM_PROMPT,
        model=model,
        prompt_version=prompt.PROMPT_VERSION,
        settings=settings,
        transport=transport,
    )
    try:
        tasks = validate_prove_tasks(completion.data, unit.target_level)
    except ValueError as exc:
        raise LlmCallError(
            f"AI trả về đề Prove không hợp lệ: {exc}",
            detail={"reason": "invalid_output", "pipeline": "prove_tasks"},
        ) from None
    return ProveTasksResult(
        tasks=tasks,
        model=completion.model,
        prompt_version=completion.prompt_version or prompt.PROMPT_VERSION,
    )
