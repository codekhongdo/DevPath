"""Đọc và validate nội dung tĩnh Probe + Learn của Session từ file seed JSON.

Nội dung chỉ đọc (read-only), tách khỏi catalog unit để M9 có thể thay bằng
`material_packs` mà không đụng schema DB. Cấu trúc file: object theo `unit_id`:
    {
      "<unit_id>": {
        "probe_question": "câu hỏi kích hoạt",
        "learn": {
          "why": "vì sao học",
          "key_points": ["3-5 ý chính"],
          "self_questions": ["1-2 câu hỏi tự trả lời"]
        }
      }
    }
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any
from collections.abc import Iterable

DEFAULT_SESSION_CONTENT_PATH = (
    Path(__file__).resolve().parents[2] / "seeds" / "session_content.json"
)
DEFAULT_CATALOG_PATH = Path(__file__).resolve().parents[2] / "seeds" / "catalog_units.json"
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
ITEM_FIELDS = {"probe_question", "learn"}
LEARN_FIELDS = {"why", "key_points", "self_questions"}
MIN_KEY_POINTS = 3
MAX_KEY_POINTS = 5
MIN_SELF_QUESTIONS = 1
MAX_SELF_QUESTIONS = 2


class SessionContentError(ValueError):
    """Lỗi validate nội dung Session — chứa danh sách thông báo rõ từng chỗ sai."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("\n".join(errors))


@dataclass(frozen=True)
class LearnContent:
    why: str
    key_points: tuple[str, ...]
    self_questions: tuple[str, ...]


@dataclass(frozen=True)
class SessionContent:
    probe_question: str
    learn: LearnContent


def _is_non_empty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _parse_string_list(
    value: Any, field: str, where: str, minimum: int, maximum: int, errors: list[str]
) -> tuple[str, ...] | None:
    if not isinstance(value, list):
        errors.append(f"{where}: {field} phải là list chuỗi")
        return None
    if not (minimum <= len(value) <= maximum):
        errors.append(
            f"{where}: {field} phải có từ {minimum} đến {maximum} phần tử (hiện {len(value)})"
        )
        return None
    if not all(_is_non_empty_str(item) for item in value):
        errors.append(f"{where}: {field} chỉ được chứa chuỗi không rỗng")
        return None
    return tuple(item.strip() for item in value)


def _parse_item(unit_id: str, item: Any) -> tuple[SessionContent | None, list[str]]:
    where = f"unit '{unit_id}'"
    errors: list[str] = []
    if not isinstance(item, dict):
        return None, [f"{where}: phải là object"]

    missing = ITEM_FIELDS - set(item)
    if missing:
        errors.append(f"{where}: thiếu trường {', '.join(sorted(missing))}")
    extra = set(item) - ITEM_FIELDS
    if extra:
        errors.append(f"{where}: trường lạ {', '.join(sorted(extra))}")
    if missing or extra:
        return None, errors

    probe_question = item["probe_question"]
    if not _is_non_empty_str(probe_question):
        errors.append(f"{where}: probe_question phải là chuỗi không rỗng")

    learn_raw = item["learn"]
    why: str | None = None
    key_points: tuple[str, ...] | None = None
    self_questions: tuple[str, ...] | None = None
    if not isinstance(learn_raw, dict):
        errors.append(f"{where}: learn phải là object")
    else:
        learn_missing = LEARN_FIELDS - set(learn_raw)
        if learn_missing:
            errors.append(f"{where}: learn thiếu trường {', '.join(sorted(learn_missing))}")
        learn_extra = set(learn_raw) - LEARN_FIELDS
        if learn_extra:
            errors.append(f"{where}: learn có trường lạ {', '.join(sorted(learn_extra))}")
        if not learn_missing and not learn_extra:
            if not _is_non_empty_str(learn_raw["why"]):
                errors.append(f"{where}: learn.why phải là chuỗi không rỗng")
            else:
                why = learn_raw["why"].strip()
            key_points = _parse_string_list(
                learn_raw["key_points"],
                "learn.key_points",
                where,
                MIN_KEY_POINTS,
                MAX_KEY_POINTS,
                errors,
            )
            self_questions = _parse_string_list(
                learn_raw["self_questions"],
                "learn.self_questions",
                where,
                MIN_SELF_QUESTIONS,
                MAX_SELF_QUESTIONS,
                errors,
            )

    if errors:
        return None, errors
    assert why is not None and key_points is not None and self_questions is not None
    return (
        SessionContent(
            probe_question=probe_question.strip(),
            learn=LearnContent(
                why=why,
                key_points=key_points,
                self_questions=self_questions,
            ),
        ),
        [],
    )


def _parse(raw: Any) -> tuple[dict[str, SessionContent], list[str]]:
    errors: list[str] = []
    if not isinstance(raw, dict):
        return {}, ["file nội dung session phải là JSON object theo unit_id"]
    content: dict[str, SessionContent] = {}
    for unit_id, item in raw.items():
        if not isinstance(unit_id, str) or not SLUG_RE.fullmatch(unit_id):
            errors.append(f"unit_id '{unit_id}' phải là slug hợp lệ (a-z, 0-9, dấu '-')")
            continue
        parsed, item_errors = _parse_item(unit_id, item)
        if item_errors:
            errors.extend(item_errors)
        elif parsed is not None:
            content[unit_id] = parsed
    return content, errors


def load_session_content(
    path: Path | None = None,
    expected_unit_ids: Iterable[str] | None = None,
) -> dict[str, SessionContent]:
    """Validate rồi trả nội dung Session theo unit_id. Lỗi bất kỳ → SessionContentError."""
    content_path = path or DEFAULT_SESSION_CONTENT_PATH
    try:
        raw = json.loads(content_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SessionContentError(
            [f"không đọc được file nội dung session {content_path}: {exc}"]
        ) from exc
    except json.JSONDecodeError as exc:
        raise SessionContentError(
            [f"file nội dung session {content_path} không phải JSON hợp lệ: {exc}"]
        ) from exc

    content, errors = _parse(raw)
    if expected_unit_ids is not None:
        expected = set(expected_unit_ids)
        # So theo key có trong file để unit sai nội dung không bị báo thêm là "thiếu".
        file_ids = set(raw) if isinstance(raw, dict) else set()
        missing = sorted(expected - file_ids)
        extra = sorted(file_ids - expected)
        if missing:
            errors.append(
                "thiếu nội dung session cho unit: "
                + ", ".join(missing)
            )
        if extra:
            errors.append(
                "nội dung session có unit không thuộc catalog: "
                + ", ".join(extra)
            )
    if errors:
        raise SessionContentError(errors)
    return content


def _load_catalog_unit_ids(path: Path | None = None) -> list[str]:
    catalog_path = path or DEFAULT_CATALOG_PATH
    try:
        raw = json.loads(catalog_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SessionContentError(
            [f"không đọc được file catalog {catalog_path}: {exc}"]
        ) from exc
    except json.JSONDecodeError as exc:
        raise SessionContentError(
            [f"file catalog {catalog_path} không phải JSON hợp lệ: {exc}"]
        ) from exc
    if not isinstance(raw, list):
        raise SessionContentError(["file catalog phải là JSON array các unit"])
    unit_ids: list[str] = []
    errors: list[str] = []
    for index, item in enumerate(raw):
        unit_id = item.get("id") if isinstance(item, dict) else None
        if not isinstance(unit_id, str) or not SLUG_RE.fullmatch(unit_id):
            errors.append(f"catalog[{index}]: thiếu hoặc sai id unit")
        else:
            unit_ids.append(unit_id)
    if errors:
        raise SessionContentError(errors)
    return unit_ids


@lru_cache(maxsize=1)
def get_session_content() -> dict[str, SessionContent]:
    """Nội dung seed mặc định, validate đủ mọi unit trong catalog (cache lần đọc đầu)."""
    return load_session_content(expected_unit_ids=_load_catalog_unit_ids())
