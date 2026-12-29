# Current State

- Cập nhật: 2026-12-29 — M4-F2 ✅ đã duyệt; bắt đầu M4-F3 (UI Session: stepper 4 bước + Probe + Learn tĩnh + ghi chú + autosave nháp).
- Milestone đã nghiệm thu: **M0 — Nền móng & scaffold repo** ✅; **M1 — Catalog unit & seed** ✅; **M2 — Bằng chứng & trạng thái unit** ✅; **M3 — UI shell desktop** ✅
- Milestone hiện tại: **M4** — M4-F1 ✅; M4-F2 ✅; đang làm M4-F3; M4-F4 chưa làm
- Spec: `docs/spec/M1.md`, `docs/spec/M2.md`, `docs/spec/M3.md` ✅ hoàn tất; `docs/spec/M4.md` 🔄 đang làm (Q1–Q5 chốt A)
- Việc kế tiếp: làm M4-F3 → tester + kiểm tra UI 1280×800 → reviewer → báo cáo chờ duyệt
- Đang làm: M4-F3
- Chờ người dùng: duyệt tick M4-F3 sau khi báo cáo
- Blocker: không
- Test/Review gần nhất: M4-F2 — backend pytest 120 passed (1 warning Starlette có sẵn); tester PASS (120 + 9 test kiểm chứng độc lập, đã xoá `.tmp-tests/`); reviewer PASS sau khi sửa (GET row state cũ/sai schema → default không ghi/xoá; `updated_at` tăng nghiêm ngặt; bắt IntegrityError; thu hẹp catch JSON)
