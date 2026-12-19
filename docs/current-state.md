# Current State

- Cập nhật: 2026-12-19 — viết lại `docs/plan.md` chi tiết hơn (M0–M36, chia chặng nhỏ); cập nhật `docs/spec/M0.md` bản 3 (thêm bước venv; mỗi đầu việc nhỏ có checkbox riêng); bổ sung rule báo cáo tác dụng mỗi tick, báo cáo luồng khi xong milestone/phần lớn, hỏi trước mọi quyết định thiết kế quan trọng.
- Milestone hiện tại: **M0 — Nền móng & scaffold repo**
- Spec milestone: `docs/spec/M0.md` (bản 3) — ✅ **đã duyệt** (2026-12-19).
- Tick đang làm: chưa bắt đầu tick nào (spec vừa duyệt, chờ bắt đầu M0-F2a).
- Milestone đã xong: chưa có.
- Đã xong gần đây:
  - M0-F1: `docs/system-design.md`.
  - M0-F3: `README.md`, `AGENTS.md`, `opencode.jsonc`, `docs/*`, `docs/spec/M0.md`, `.opencode/agents/*`, `.gitignore`, `.env.example`.
  - Workflow: `docs/plan.md` chỉ còn milestone tổng M0–M36; việc chi tiết theo milestone ở `docs/spec/Mx.md`; duyệt spec trước khi code, duyệt từng tick trước khi tick `[x]`; milestone xong không đọc lại spec cũ.
- Đang chờ / cần người dùng:
  - Bắt đầu làm tick đầu tiên của M0-F2a khi người dùng báo.
  - Duyệt System Design (M0-F4) khi chạy thử skeleton.
  - Khi tới phần cần: tự thêm `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `GITHUB_TOKEN` (và tuỳ chọn `SEARCH_API_KEY`) vào `.env`.
- Quyết định mới: plan chia nhỏ còn 37 milestone (M0–M36) theo 6 phase để spec mỗi milestone gọn, dễ tách tick; backend dùng venv riêng; mỗi tick xong báo cáo tác dụng/chức năng; xong milestone/phần lớn báo cáo luồng end-to-end; mọi quyết định thiết kế quan trọng phải hỏi người dùng trước.
- Test/Review gần nhất: chưa có code để test/review.
- Việc kế tiếp: làm checkbox đầu tiên của **M0-F2a** (tạo `backend/` + `pyproject.toml`) → ghi ⏳ chờ duyệt và báo cáo rồi dừng.
