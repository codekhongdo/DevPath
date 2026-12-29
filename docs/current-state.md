# Current State

- Cập nhật: 2026-12-29 — xong M4-F2 (API nháp `GET/PUT /api/sessions/{unit_id}/draft`), đang ⏳ chờ người dùng duyệt.
- Milestone đã nghiệm thu: **M0 — Nền móng & scaffold repo** ✅; **M1 — Catalog unit & seed** ✅; **M2 — Bằng chứng & trạng thái unit** ✅; **M3 — UI shell desktop** ✅
- Milestone hiện tại: **M4** — M4-F1 ✅; M4-F2 ⏳ chờ duyệt; M4-F3–F4 chưa làm
- Spec: `docs/spec/M1.md`, `docs/spec/M2.md`, `docs/spec/M3.md` ✅ hoàn tất; `docs/spec/M4.md` 🔄 đang làm (Q1–Q5 chốt A)
- Việc kế tiếp: người dùng duyệt M4-F2 → làm M4-F3 (UI Session: stepper + Probe + Learn + autosave)
- Đang làm: không
- Chờ người dùng: duyệt tick M4-F2
- Blocker: không
- Test/Review gần nhất: M4-F2 — backend pytest 120 passed (1 warning Starlette có sẵn); tester PASS (120 + 9 test kiểm chứng độc lập, đã xoá `.tmp-tests/`); reviewer PASS sau khi sửa (GET row state cũ/sai schema → default không ghi/xoá; `updated_at` tăng nghiêm ngặt; bắt IntegrityError; thu hẹp catch JSON)
