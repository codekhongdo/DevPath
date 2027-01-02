# Current State

- Cập nhật: 2027-01-02 — **M5 ✅ đã nghiệm thu** (M5-F1–F5 ✅); bước kế tiếp: M6 — chờ người dùng duyệt spec M6 trước khi code
- Milestone đã nghiệm thu: **M0 — Nền móng & scaffold repo** ✅; **M1 — Catalog unit & seed** ✅; **M2 — Bằng chứng & trạng thái unit** ✅; **M3 — UI shell desktop** ✅; **M4 — Session khung + Probe + Learn tĩnh + lưu nháp** ✅; **M5 — AI client + Prove text sinh đề & chấm rubric** ✅
- Milestone hiện tại: **M6 — Commit + ghi evidence + trần 2 lần thử** (🔄 chốt thiết kế — chưa code)
- Spec: `docs/spec/M1.md`–`M5.md` ✅ hoàn tất; `docs/spec/M6.md` 📝 đang soạn, chờ người dùng duyệt
- Việc kế tiếp: người dùng duyệt spec M6 → bắt đầu tick đầu tiên của M6
- Đang làm: soạn spec M6
- Chờ người dùng: duyệt spec M6
- Lưu ý cấu hình cho người dùng: `.env` đã điền `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` và gọi thử LLM thật thành công (2027-01-01); agent không đọc/in secret. Muốn thử kịch bản thiếu cấu hình: tạm xoá/để trống biến trong `.env` rồi khởi động lại backend (ghi đè env bằng chuỗi rỗng không có tác dụng do pydantic-settings vẫn đọc `.env`).
- Blocker: không
- Test/Review gần nhất: M5 — backend `pytest -q` 204 passed (1 warning Starlette sẵn có), frontend `npm test` 56 passed (6 file), `npm run lint` 0 lỗi/0 cảnh báo, `npm run build` OK; tester PASS 10/10 mục checklist Playwright 1280×800 với LLM stub local + DB tạm (đã dọn `.tmp-tests/`, dừng mọi process); reviewer PASS toàn M5 không lỗi chặn; người dùng đã review UI 1280×800 `py-functions` Learn + Prove (code nhiều dòng) và duyệt M5-F5 + M5 ngày 2027-01-02
- Ghi chú để lại sau M5: M6/M17 cần quyết attempt `unverifiable` có tính vào trần 3 lần thử không; bảng `detours` chưa có trong migration hiện tại (tạo khi làm M17)
