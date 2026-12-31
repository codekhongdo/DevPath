# Current State

- Cập nhật: 2026-12-31 — M4 ✅ đã nghiệm thu; M5 🔄 đang làm — spec `docs/spec/M5.md` đã duyệt (Q1–Q6 = A), bắt đầu M5-F1.
- Milestone đã nghiệm thu: **M0 — Nền móng & scaffold repo** ✅; **M1 — Catalog unit & seed** ✅; **M2 — Bằng chứng & trạng thái unit** ✅; **M3 — UI shell desktop** ✅; **M4 — Session khung + Probe + Learn tĩnh + lưu nháp** ✅
- Milestone hiện tại: **M5** — M5-F1 🔄 đang làm; M5-F2..F5 chưa làm
- Spec: `docs/spec/M1.md`, `docs/spec/M2.md`, `docs/spec/M3.md`, `docs/spec/M4.md` ✅ hoàn tất; `docs/spec/M5.md` 🔄 đang làm (Q1–Q6 chốt A)
- Việc kế tiếp: làm M5-F1 (AI client `complete_json` + config/error) → báo cáo ⏳ chờ duyệt
- Đang làm: M5-F1
- Chờ người dùng: không
- Blocker: không
- Test/Review gần nhất: M4-F4 — frontend npm test 39 passed (4 file), lint sạch, build pass; backend pytest 120 passed (1 warning Starlette có sẵn); tester PASS (Playwright 1280×800 `/session/py-setup` + `/session/py-functions` + `/session/khong-co`, Probe→Learn→Prove, F5 giữ dữ liệu, stepper gating, bàn phím/focus, 5 câu design §8; API 15/15; `attempts`/`unit_evidence`/`debts` = 0; dọn sạch `.tmp-tests/`); reviewer PASS toàn M4 (đã sửa: tắt refetchOnWindowFocus/Reconnect, nhận 404 cả unit/draft, gate ErrorState bằng `!data`, thêm test focus không mất chữ); README cập nhật M4; `docs/system-design.md` đã bổ sung ghi chú M4 (`session_content.json`, schema nháp 5 field, API `probe`/`learn`, UI Session) theo xác nhận người dùng
