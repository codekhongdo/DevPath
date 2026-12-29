# Current State

- Cập nhật: 2026-12-29 — M4-F1 ✅ đã duyệt; bắt đầu M4-F2 (API nháp `GET/PUT /api/sessions/{unit_id}/draft`).
- Milestone đã nghiệm thu: **M0 — Nền móng & scaffold repo** ✅; **M1 — Catalog unit & seed** ✅; **M2 — Bằng chứng & trạng thái unit** ✅; **M3 — UI shell desktop** ✅
- Milestone hiện tại: **M4** — M4-F1 ✅; đang làm M4-F2; M4-F3–F4 chưa làm
- Spec: `docs/spec/M1.md`, `docs/spec/M2.md`, `docs/spec/M3.md` ✅ hoàn tất; `docs/spec/M4.md` 🔄 đang làm (Q1–Q5 chốt A)
- Việc kế tiếp: làm M4-F2 → tester/reviewer → báo cáo chờ duyệt
- Đang làm: M4-F2
- Chờ người dùng: duyệt tick M4-F2 sau khi báo cáo
- Blocker: không
- Test/Review gần nhất: M4-F1 — backend pytest 97 passed (1 warning Starlette có sẵn); tester PASS toàn bộ AC (kể cả 500 mapping + validation coverage sau sửa reviewer); reviewer PASS; không migration, `GET /api/units` giữ nguyên field cũ
