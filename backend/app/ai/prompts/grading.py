"""Prompt chấm bài Prove (`grading`) — tiếng Việt, trả JSON đúng schema."""

from __future__ import annotations

import json
from string import Template
from typing import Any

from app.ai.prompts import PromptTemplate

PROMPT_VERSION = "grading.v1"

SYSTEM_PROMPT = (
    "Bạn là người chấm bài kiểm tra năng lực lập trình. "
    "Chỉ đánh giá dựa trên bằng chứng có thật trong câu trả lời của người học; "
    "không tự suy diễn hay tự cho điểm tổng. "
    "Chỉ trả về đúng một JSON object hợp lệ theo schema được yêu cầu; "
    "không thêm chữ giải thích ngoài JSON, không thêm trường ngoài schema."
)

USER_TEMPLATE = Template(
    """Hãy chấm bài Prove sau theo từng tiêu chí.

Unit hiện tại: $current_unit_id

Đề bài (tasks + criteria):
$tasks_json

Câu trả lời của người học theo từng task:
$answers_json

Các unit active trong catalog có thể gợi ý làm blocker (chỉ được chọn id trong danh sách này, trừ unit hiện tại):
$catalog_text
$feedback_section
Quy tắc chấm:
1. Trả về ĐÚNG một mục cho mỗi tiêu chí trong đề (đúng cặp task_id + criterion_id), không thiếu, không thừa, không trùng.
2. Mỗi mục gồm: criterion_id, task_id, met (true/false), evidence_quote, note.
3. Nếu met = true: evidence_quote BẮT BUỘC là một đoạn nguyên văn (copy đúng ký tự) nằm trong câu trả lời của ĐÚNG task đó; không được bịa, không được lấy từ task khác. Nếu không có trích dẫn thật thì phải để met = false.
4. Nếu met = false: evidence_quote có thể để chuỗi rỗng.
5. note: giải thích ngắn gọn vì sao đạt/không đạt.
6. missing_points: danh sách ý còn thiếu hoặc cần cải thiện (chuỗi tiếng Việt, có thể rỗng).
7. suggested_blocker_unit_ids: danh sách id unit trong catalog ở trên (không gồm unit hiện tại) có thể giúp bù lỗ hổng; để [] nếu không có.
8. Không trả về level_awarded hay trường khác ngoài schema.

Trả về đúng JSON theo dạng:
{
  "criteria": [
    {
      "criterion_id": "t1-c1",
      "task_id": "t1",
      "met": true,
      "evidence_quote": "đoạn trích nguyên văn từ câu trả lời",
      "note": "ngắn gọn"
    }
  ],
  "missing_points": ["..."],
  "suggested_blocker_unit_ids": []
}
"""
)

PROMPT_TEMPLATE = PromptTemplate(
    version=PROMPT_VERSION,
    system=SYSTEM_PROMPT,
    user=USER_TEMPLATE.template,
)


def build_prompt(
    *,
    tasks: list[dict[str, Any]],
    answers: dict[str, str],
    current_unit_id: str,
    catalog_units: list[dict[str, str]],
    feedback: list[dict[str, str]] | None = None,
) -> str:
    """Dựng prompt user từ tasks, câu trả lời và catalog ứng viên blocker."""
    catalog_text = (
        "\n".join(f"- {item['id']}: {item['title']}" for item in catalog_units)
        if catalog_units
        else "(không có)"
    )
    feedback_section = ""
    if feedback:
        lines = [
            f"- {item['task_id']}/{item['criterion_id']}: {item['reason']}"
            for item in feedback
        ]
        feedback_section = (
            "\nLần chấm trước có trích dẫn không xác minh được. "
            "Hãy chấm lại toàn bộ và sửa các lỗi sau (nhớ copy nguyên văn từ câu trả lời của đúng task):\n"
            + "\n".join(lines)
            + "\n"
        )
    return USER_TEMPLATE.substitute(
        current_unit_id=current_unit_id,
        tasks_json=json.dumps(tasks, ensure_ascii=False, indent=2),
        answers_json=json.dumps(answers, ensure_ascii=False, indent=2),
        catalog_text=catalog_text,
        feedback_section=feedback_section,
    )
