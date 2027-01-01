# Current State

- Cập nhật: 2027-01-01 — M4 ✅ đã nghiệm thu; M5 🔄 đang làm — M5-F1 ✅, M5-F2 ✅, M5-F3 ✅, M5-F4 ✅; M5-F5 chưa làm.
- Milestone đã nghiệm thu: **M0 — Nền móng & scaffold repo** ✅; **M1 — Catalog unit & seed** ✅; **M2 — Bằng chứng & trạng thái unit** ✅; **M3 — UI shell desktop** ✅; **M4 — Session khung + Probe + Learn tĩnh + lưu nháp** ✅
- Milestone hiện tại: **M5** — M5-F1 ✅; M5-F2 ✅; M5-F3 ✅; M5-F4 ✅; M5-F5 chưa làm
- Spec: `docs/spec/M1.md`, `docs/spec/M2.md`, `docs/spec/M3.md`, `docs/spec/M4.md` ✅ hoàn tất; `docs/spec/M5.md` 🔄 đang làm (Q1–Q6 chốt A; M5-F1 ✅, M5-F2 ✅, M5-F3 ✅, M5-F4 ✅)
- Việc kế tiếp: khi người dùng yêu cầu → làm M5-F5 (kiểm chứng Playwright 1280×800 + reviewer + README/system-design)
- Đang làm: không
- Chờ người dùng: yêu cầu làm M5-F5
- Lưu ý cấu hình cho người dùng: `.env` đã điền `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` và gọi thử LLM thật thành công (2027-01-01); agent không đọc/in secret
- Blocker: không
- Test/Review gần nhất: M5-F4 — frontend `npm test` 52 passed (5 file), `npm run lint` 0 lỗi/0 cảnh báo, `npm run build` OK; tester PASS toàn bộ checklist (8 test độc lập, đã dọn `.tmp-tests/`); reviewer PASS không lỗi chặn (đã áp dụng góp ý: giữ cảnh báo lỗi lưu nháp M4 khi ở Prove, parse `graded` thiếu `criteria` thành lỗi, tránh keepalive song song khi rời bước, thêm 4 test); đã sửa `.session-list { list-style: disc; }` theo test UI người dùng
- Ghi chú để lại sau M5: backtick markdown thô trong Learn tĩnh từ M4; key `criterionStatements` có thể đổi sang `${task.id}:${criterion.id}`; `.session-column` căn giữa (`margin: 0 auto`) dưới header 1040px
