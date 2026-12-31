"""Client LLM tương thích OpenAI: `complete_json` có retry tối đa 1 lần.

Không log/không trả secret. Thiếu cấu hình bắt buộc -> LlmNotConfigured.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.ai.errors import LlmCallError, LlmNotConfigured
from app.config import Settings, get_settings

REQUIRED_LLM_ENV = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
LLM_TIMEOUT = httpx.Timeout(60.0, connect=10.0)
MAX_ATTEMPTS = 2  # 1 lần gọi đầu + retry tối đa 1 lần

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class LlmConfig:
    base_url: str
    api_key: str
    model: str


@dataclass(frozen=True)
class JsonCompletion(Generic[T]):
    data: T
    model: str
    prompt_version: str | None = None


def _clean(value: str | None) -> str:
    return (value or "").strip()


def resolve_llm_config(
    settings: Settings | None = None, *, model: str | None = None
) -> LlmConfig:
    """Đọc cấu hình LLM từ settings; thiếu biến bắt buộc -> LlmNotConfigured."""
    current = settings if settings is not None else get_settings()
    values = {
        "LLM_BASE_URL": _clean(current.llm_base_url),
        "LLM_API_KEY": _clean(current.llm_api_key),
        "LLM_MODEL": _clean(current.llm_model),
    }
    missing = [name for name in REQUIRED_LLM_ENV if not values[name]]
    if missing:
        names = ", ".join(missing)
        raise LlmNotConfigured(
            f"Thiếu cấu hình LLM trong .env: {names}. "
            "Hãy thêm (các) biến này vào file .env ở thư mục gốc repo "
            "(xem mẫu .env.example) rồi khởi động lại backend.",
            detail={"missing_env": missing},
        )
    base_url = values["LLM_BASE_URL"]
    if not base_url.lower().startswith(("http://", "https://")):
        raise LlmNotConfigured(
            "LLM_BASE_URL không hợp lệ: phải bắt đầu bằng http:// hoặc https:// "
            "(ví dụ https://api.openai.com/v1). Hãy sửa trong .env rồi thử lại.",
            detail={"invalid_env": ["LLM_BASE_URL"]},
        )
    chosen_model = _clean(model) or values["LLM_MODEL"]
    return LlmConfig(
        base_url=values["LLM_BASE_URL"],
        api_key=values["LLM_API_KEY"],
        model=chosen_model,
    )


def _decode_json_content(content: str) -> Any:
    """Bóc JSON khỏi nội dung model trả về (chấp nhận bọc code fence/lời dẫn)."""
    text = content.strip()
    if text.startswith("```"):
        match = re.match(r"^```[a-zA-Z0-9_-]*\s*\n?(.*?)\n?```\s*$", text, re.DOTALL)
        if match:
            text = match.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char in "{[":
            try:
                value, _ = decoder.raw_decode(text[index:])
                return value
            except json.JSONDecodeError:
                continue
    raise ValueError("LLM trả về JSON không hợp lệ.") from None


def _extract_message_content(payload: Any) -> str:
    try:
        content = payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("Phản hồi LLM thiếu choices[0].message.content.") from exc
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Nội dung trả về từ LLM rỗng hoặc không phải chuỗi.")
    return content


def _parse_and_validate(content: str, schema: type[T]) -> T:
    raw = _decode_json_content(content)
    try:
        return schema.model_validate(raw)
    except ValidationError:
        raise ValueError("JSON của LLM không đúng schema yêu cầu.") from None


def complete_json(
    prompt: str,
    schema: type[T],
    *,
    system: str | None = None,
    model: str | None = None,
    prompt_version: str | None = None,
    settings: Settings | None = None,
    transport: httpx.BaseTransport | None = None,
    timeout: httpx.Timeout | float | None = None,
) -> JsonCompletion:
    """Gọi LLM (OpenAI-compatible) và trả JSON đã validate bằng Pydantic.

    Retry tối đa 1 lần khi timeout/mạng/HTTP 5xx/429/JSON hỏng/sai schema.
    Lỗi 4xx khác thì không retry. Không đưa secret vào message lỗi.
    """
    config = resolve_llm_config(settings, model=model)
    url = f"{config.base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {config.api_key}",
        "Content-Type": "application/json",
    }
    messages: list[dict[str, str]] = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})
    body = {"model": config.model, "messages": messages}

    last_error = "Không gọi được LLM."
    last_detail: dict[str, Any] | None = None
    effective_timeout = timeout if timeout is not None else LLM_TIMEOUT

    with httpx.Client(
        timeout=effective_timeout, transport=transport, follow_redirects=False
    ) as client:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = client.post(url, headers=headers, json=body)
            except httpx.TimeoutException:
                last_error = "LLM không phản hồi kịp (timeout)."
                last_detail = {"attempt": attempt, "reason": "timeout"}
                continue
            except httpx.HTTPError:
                last_error = "Không kết nối được tới LLM."
                last_detail = {"attempt": attempt, "reason": "network"}
                continue

            status = response.status_code
            if 300 <= status < 400:
                raise LlmCallError(
                    f"LLM trả về chuyển hướng HTTP {status} không mong đợi.",
                    detail={"reason": "http", "status": status},
                )
            if status >= 500 or status == 429:
                last_error = f"LLM trả về lỗi HTTP {status}."
                last_detail = {"attempt": attempt, "reason": "http", "status": status}
                continue
            if status >= 400:
                hint = (
                    " Kiểm tra LLM_API_KEY trong .env."
                    if status in (401, 403)
                    else ""
                )
                raise LlmCallError(
                    f"LLM từ chối yêu cầu (HTTP {status}).{hint}",
                    detail={"reason": "http", "status": status},
                )

            try:
                payload = response.json()
                content = _extract_message_content(payload)
                data = _parse_and_validate(content, schema)
            except ValueError:
                last_error = "LLM trả về nội dung không hợp lệ (JSON/schema)."
                last_detail = {"attempt": attempt, "reason": "invalid_output"}
                continue

            return JsonCompletion(
                data=data, model=config.model, prompt_version=prompt_version
            )

    raise LlmCallError(
        f"{last_error} Đã thử lại 1 lần nhưng vẫn lỗi.",
        detail=last_detail,
    )
