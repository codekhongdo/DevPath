# DevPath — Overview

> File này + `docs/current-state.md` được OpenCode nạp sẵn mỗi phiên. Giữ ngắn, chỉ nội dung bền.
>
> Quy trình: `docs/plan.md` chỉ giữ milestone tổng. Khi bắt đầu milestone Mx, agent soạn `docs/spec/Mx.md` (tách nhỏ đầu việc) để người dùng duyệt rồi mới code; xong mỗi tick nhỏ cũng chờ người dùng duyệt. Milestone xong thì không đọc lại spec cũ.

## DevPath là gì

Web app **cá nhân, một người dùng, web desktop, chạy local**: dùng AI quản lý và cá nhân hóa hành trình học trở thành Fullstack Developer. Không phải nền tảng khóa học — DevPath:

1. Ghi nhận năng lực từ **bằng chứng hành vi thật** (không phải cảm giác "hiểu" hay code có AI viết).
2. Sinh roadmap theo hiện trạng, cửa sổ hữu hạn, có diff kèm lý do.
3. Giao đúng một việc chính mỗi lần mở (Today), học theo unit nhẹ, kiểm tra có tiêu chí + căn cứ.
4. Chặn lạc đường: lỗ hổng chặn → detour ≤ 1 tầng, ≤ 3 micro-task; lỗ hổng nhẹ → ghi nợ.
5. Cửa ải cuối module: project thật (AI dùng tự do) — chấm chất lượng sản phẩm + **vấn đáp**; đạt thì ghi năng lực + project vào CV.

## Đích & phạm vi MVP

- **Đích 6–12 tháng:** Python/FastAPI + PostgreSQL/SQLAlchemy/Alembic + Auth + JS/TypeScript + React + Docker/CI-CD/deploy; DSA theo mốc NeetCode.
- **Trong MVP:** onboarding (GitHub + chẩn đoán) → Today → Session `Probe → Learn → Prove → Commit` → nợ/detour → roadmap tự sinh → project gate + vấn đáp → Settings + xuất dữ liệu.
- **Ngoài MVP:** mobile, đa người dùng, lịch ôn kiểm tra trễ/timer, tự tìm video kèm timestamp, dịch nguyên văn tài liệu, 10 dạng bài, Oral Defense từng unit, mini-project nhiều file.

## Quy ước sản phẩm (bất biến)

- Thang bằng chứng 3 bậc: **Giải thích → Tái tạo → Chẩn đoán**; chỉ ghi từ hành vi quan sát được; không tự tụt bậc, không lịch kiểm tra lại; tiến bộ đo bằng bằng chứng, không bằng thời gian.
- GitHub & tự khai chỉ là **giả thuyết**.
- Prove nhẹ: hiểu tác dụng/vấn đề + đọc hiểu code + đoạn ngắn với 1–3 syntax trọng tâm; không bắt lỗi cú pháp vụn; trần 2 lần thử, lần 3 buộc đổi cách.
- Project: AI hỗ trợ tự do, không cần khai báo; đánh giá = chất lượng sản phẩm + vấn đáp.
- Không timer, không ngân sách thời gian; học lúc nào cũng được.
- Bí mật (`.env`) không bao giờ vào repo, DB, log, hay chat.

## Kiến trúc tóm tắt

- **Frontend:** React + TypeScript + Vite + Tailwind CSS (SPA desktop, 3 tab Today · Roadmap · Projects + Settings).
- **Backend:** Python/FastAPI + SQLAlchemy 2 + **SQLite** local + Alembic.
- **AI:** backend gọi LLM API tương thích OpenAI (cấu hình qua `.env`), output JSON có schema; frontend không giữ khoá.
- **Chạy local:** 1 tiến trình FastAPI phục vụ cả `frontend/dist`.
- Chi tiết: `docs/system-design.md`.

## Bản đồ tài liệu

| File | Nội dung | Khi nào đọc |
| --- | --- | --- |
| `docs/overview.md` | File này | Luôn được nạp |
| `docs/current-state.md` | Tiến độ sống | Luôn được nạp |
| `docs/plan.md` | Milestone tổng M0–M36 theo chặng nhỏ (mục tiêu, kết quả chính, điều kiện hoàn tất, checkbox) | Mỗi đầu việc — chỉ phần milestone đang làm |
| `docs/spec/Mx.md` | Việc chi tiết của milestone Mx (tick nhỏ + AC), sinh khi bắt đầu milestone, phải được duyệt trước khi code | Chỉ khi làm milestone Mx; không đọc lại spec milestone đã xong |
| `docs/system-design.md` | Kiến trúc, stack, data model, API, pipeline AI | Khi chạm kiến trúc/dữ liệu/API |
| `docs/product-spec.md` | Đặc tả sản phẩm MVP đầy đủ | Khi cần chi tiết hành vi sản phẩm |
| `AGENTS.md` | Luật làm việc của agent | Tự nạp |

## Thứ tự đọc cho người mới

1. `docs/overview.md` (file này) → 2. `docs/current-state.md` → 3. phần milestone hiện tại của `docs/plan.md` → 4. `docs/spec/Mx.md` của milestone đang làm (nếu đã có) → 5. `docs/system-design.md` khi cần.
