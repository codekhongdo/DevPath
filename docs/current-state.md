# Current State

- Cập nhật: 2027-01-01 — M4 ✅ đã nghiệm thu; M5 🔄 đang làm — M5-F1 ✅, M5-F2 ✅, M5-F3 ✅; M5-F4..F5 chưa làm.
- Milestone đã nghiệm thu: **M0 — Nền móng & scaffold repo** ✅; **M1 — Catalog unit & seed** ✅; **M2 — Bằng chứng & trạng thái unit** ✅; **M3 — UI shell desktop** ✅; **M4 — Session khung + Probe + Learn tĩnh + lưu nháp** ✅
- Milestone hiện tại: **M5** — M5-F1 ✅; M5-F2 ✅; M5-F3 ✅; M5-F4..F5 chưa làm
- Spec: `docs/spec/M1.md`, `docs/spec/M2.md`, `docs/spec/M3.md`, `docs/spec/M4.md` ✅ hoàn tất; `docs/spec/M5.md` 🔄 đang làm (Q1–Q6 chốt A; M5-F1 ✅, M5-F2 ✅, M5-F3 ✅)
- Việc kế tiếp: khi người dùng yêu cầu → làm M5-F4 (UI Prove trong Session theo `docs/ui_design/design.md`)
- Đang làm: không
- Chờ người dùng: yêu cầu làm M5-F4
- Lưu ý cấu hình cho người dùng: `.env` đã điền `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` và gọi thử LLM thật thành công (2027-01-01); agent không đọc/in secret
- Blocker: không
- Test/Review gần nhất: M5-F3 — backend pytest 204 passed (1 warning Starlette có sẵn; +15 test `test_prove_api.py`); tester PASS toàn bộ checklist (11 test độc lập, đã dọn `.tmp-tests/`); reviewer PASS không lỗi chặn (đã áp dụng góp ý: chống race autosave/submit, chạy AI chấm trong threadpool, bọc lỗi `ValueError`, thêm test biên)
