"""Prompt sinh đề Prove (`prove_tasks`) — tiếng Việt, trả JSON đúng schema."""

from __future__ import annotations

from string import Template

from app.ai.prompts import PromptTemplate

PROMPT_VERSION = "prove_tasks.v1"

SYSTEM_PROMPT = (
    "Bạn là người soạn đề kiểm tra năng lực lập trình cho một ứng dụng học cá nhân. "
    "Chỉ trả về đúng một JSON object hợp lệ theo schema được yêu cầu; "
    "không thêm chữ giải thích ngoài JSON, không thêm trường ngoài schema."
)

USER_TEMPLATE = Template(
    """Hãy soạn đề Prove cho unit sau.

Thông tin unit:
- id: $unit_id
- module: $module
- domain: $domain
- title: $title
- summary: $summary
- target_level: $target_level (1 = Giải thích, 2 = Tái tạo, 3 = Chẩn đoán)
- Lần làm thử (attempt_no): $attempt_no

Brief Learn tĩnh của unit (ngữ cảnh để ra đề đúng nội dung đã học):
- Vì sao học: $learn_why
- Ý chính:
$learn_key_points
- Câu hỏi tự trả lời:
$learn_self_questions

Yêu cầu:
1. Tạo từ 1 đến 3 task bằng tiếng Việt (giữ thuật ngữ kỹ thuật tiếng Anh). Mỗi task có:
   - id: chuỗi duy nhất trong đề (ví dụ "t1").
   - kind: một trong "explain" (hiểu tác dụng/vấn đề), "read_code" (đọc hiểu đoạn code), "write_snippet" (viết đoạn ngắn dùng 1–3 cú pháp trọng tâm).
   - prompt: đề bài rõ ràng, đủ để người học trả lời bằng chữ.
   - criteria: từ 1 đến 4 tiêu chí chấm, mỗi tiêu chí gồm:
       * id: chuỗi duy nhất trong toàn bộ đề (ví dụ "t1-c1").
       * level: số nguyên từ 1 đến $target_level.
       * statement: mô tả cụ thể điều người học cần làm được để đạt tiêu chí.
2. Nếu có nhiều hơn 1 task, nên dùng các loại task khác nhau cho phù hợp target_level.
3. Mỗi bậc từ 1 đến $target_level BẮT BUỘC có ít nhất 1 tiêu chí trong toàn bộ đề.
4. Không tự cho điểm, không thêm trường khác ngoài schema.

Trả về đúng JSON theo dạng:
{
  "tasks": [
    {
      "id": "t1",
      "kind": "explain",
      "prompt": "...",
      "criteria": [
        {"id": "t1-c1", "level": 1, "statement": "..."}
      ]
    }
  ]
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
    unit_id: str,
    module: str,
    domain: str,
    title: str,
    summary: str,
    target_level: int,
    attempt_no: int,
    learn_why: str,
    learn_key_points: list[str] | tuple[str, ...],
    learn_self_questions: list[str] | tuple[str, ...],
) -> str:
    """Dựng prompt user từ thông tin unit + brief Learn tĩnh."""
    key_points = "\n".join(f"  - {item}" for item in learn_key_points)
    self_questions = "\n".join(f"  - {item}" for item in learn_self_questions)
    return USER_TEMPLATE.substitute(
        unit_id=unit_id,
        module=module,
        domain=domain,
        title=title,
        summary=summary,
        target_level=target_level,
        attempt_no=attempt_no,
        learn_why=learn_why,
        learn_key_points=key_points,
        learn_self_questions=self_questions,
    )
