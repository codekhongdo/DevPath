# Current State

- Cập nhật: 2026-12-31 — M4 ✅ đã nghiệm thu; M5 🔄 đang làm — M5-F1 ✅, M5-F2 ✅; M5-F3..F5 chưa làm (chờ người dùng yêu cầu làm M5-F3).
- Milestone đã nghiệm thu: **M0 — Nền móng & scaffold repo** ✅; **M1 — Catalog unit & seed** ✅; **M2 — Bằng chứng & trạng thái unit** ✅; **M3 — UI shell desktop** ✅; **M4 — Session khung + Probe + Learn tĩnh + lưu nháp** ✅
- Milestone hiện tại: **M5** — M5-F1 ✅; M5-F2 ✅; M5-F3..F5 chưa làm
- Spec: `docs/spec/M1.md`, `docs/spec/M2.md`, `docs/spec/M3.md`, `docs/spec/M4.md` ✅ hoàn tất; `docs/spec/M5.md` 🔄 đang làm (Q1–Q6 chốt A; M5-F1 ✅, M5-F2 ✅)
- Việc kế tiếp: khi người dùng yêu cầu → làm M5-F3 (API Prove: `GET /prove`, `POST prove/start`, `PUT answers`, `POST prove/submit`)
- Đang làm: không
- Chờ người dùng: yêu cầu làm M5-F3
- Lưu ý cấu hình cho người dùng: từ M5-F3/F5 (gọi AI thật) cần tự điền `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` vào `.env` ở thư mục gốc (theo mẫu `.env.example`); agent không đọc/in secret — sẽ nhắc lại kèm hướng dẫn khi tới bước đó
- Blocker: không
- Test/Review gần nhất: M5-F2 — backend pytest 189 passed (1 warning Starlette có sẵn; +53 test `test_prove_tasks_pipeline.py` + `test_grading_pipeline.py`); tester PASS (61/61 kiểm chứng độc lập: validate output/đủ bậc 1..target_level, trích dẫn đúng task kể cả lệch khoảng trắng/ngoặc kép, regrade tối đa 1 lần kèm feedback, `unverifiable` không tính bậc, suy `level_awarded` Q6, lọc blocker active, không lộ secret; dọn `.tmp-tests/`); reviewer PASS không lỗi chặn (đã áp dụng góp ý nhỏ: `InvalidSubmissionError` cho lỗi answers, đồng nhất `detail.pipeline`, ghi rõ `catalog_units` phải là unit active, thêm test biên 3 task/4 tiêu chí, `target_level=None`, quote rỗng). Ghi chú còn lại: validate nghiệp vụ của pipeline không nằm trong vòng retry của `complete_json` (chỉ Pydantic schema được retry; trích dẫn lỗi có regrade riêng theo Q4)
