"""Lỗi của tầng AI (cấu hình / gọi LLM / output không hợp lệ)."""

from typing import Any


class AiError(Exception):
    """Lỗi AI có mã lỗi + HTTP status để router map sang response chung."""

    code = "ai_error"
    status_code = 502

    def __init__(self, message: str, detail: Any | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail


class LlmNotConfigured(AiError):
    """Thiếu biến môi trường bắt buộc để gọi LLM."""

    code = "llm_not_configured"
    status_code = 503


class LlmCallError(AiError):
    """Gọi LLM thất bại hoặc output không hợp lệ sau khi đã retry."""

    code = "ai_error"
    status_code = 502
