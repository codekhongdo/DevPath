# Current State

- Cập nhật: 2026-12-31 — M4 ✅ đã nghiệm thu; M5 🔄 đang làm — M5-F1 ✅ đã duyệt; M5-F2..F5 chưa làm (chờ người dùng yêu cầu làm M5-F2).
- Milestone đã nghiệm thu: **M0 — Nền móng & scaffold repo** ✅; **M1 — Catalog unit & seed** ✅; **M2 — Bằng chứng & trạng thái unit** ✅; **M3 — UI shell desktop** ✅; **M4 — Session khung + Probe + Learn tĩnh + lưu nháp** ✅
- Milestone hiện tại: **M5** — M5-F1 ✅; M5-F2..F5 chưa làm
- Spec: `docs/spec/M1.md`, `docs/spec/M2.md`, `docs/spec/M3.md`, `docs/spec/M4.md` ✅ hoàn tất; `docs/spec/M5.md` 🔄 đang làm (Q1–Q6 chốt A; M5-F1 ✅)
- Việc kế tiếp: khi người dùng yêu cầu → làm M5-F2 (pipeline `prove_tasks` + `grading` + kiểm trích dẫn + suy bậc)
- Đang làm: không
- Chờ người dùng: yêu cầu làm M5-F2
- Lưu ý cấu hình cho người dùng: từ M5-F3/F5 (gọi AI thật) cần tự điền `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` vào `.env` ở thư mục gốc (theo mẫu `.env.example`); agent không đọc/in secret — sẽ nhắc lại kèm hướng dẫn khi tới bước đó
- Blocker: không
- Test/Review gần nhất: M5-F1 — backend pytest 136 passed (1 warning Starlette có sẵn; +16 test `test_ai_client.py`); tester PASS (17 kiểm chứng độc lập: thiếu env/message tên biến, retry 1 lần timeout/network/500/429/JSON hỏng/schema sai, 401 không retry, không lộ secret, code fence; dọn `.tmp-tests/`); reviewer PASS không lỗi chặn (đã sửa góp ý: test không dính env OS, `PromptTemplate` khung, validate scheme `LLM_BASE_URL`, `json.JSONDecoder.raw_decode`, message lỗi cố định, không retry 3xx, generic `JsonCompletion[T]`, bỏ httpx dev deps, thêm test choices rỗng/HTML/lời dẫn)
