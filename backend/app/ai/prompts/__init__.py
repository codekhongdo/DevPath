"""Prompt templates cho các pipeline AI.

Mỗi module prompt (vd `prove_tasks.py`, `grading.py`) tạo `PromptTemplate` với:
- `version`: chuỗi version cố định (lưu kèm kết quả gọi LLM).
- `system` / `user`: template tiếng Việt, yêu cầu trả về JSON đúng schema.

Không đưa secret hoặc giá trị cấu hình bí mật vào prompt.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class PromptTemplate:
    version: str
    system: str
    user: str
