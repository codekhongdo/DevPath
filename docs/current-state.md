# Current State

- Cập nhật: 2026-12-30 — M4-F3 ✅ đã duyệt; chưa bắt đầu M4-F4 (chờ người dùng yêu cầu làm tiếp).
- Milestone đã nghiệm thu: **M0 — Nền móng & scaffold repo** ✅; **M1 — Catalog unit & seed** ✅; **M2 — Bằng chứng & trạng thái unit** ✅; **M3 — UI shell desktop** ✅
- Milestone hiện tại: **M4** — M4-F1 ✅; M4-F2 ✅; M4-F3 ✅; M4-F4 chưa làm
- Spec: `docs/spec/M1.md`, `docs/spec/M2.md`, `docs/spec/M3.md` ✅ hoàn tất; `docs/spec/M4.md` 🔄 đang làm (Q1–Q5 chốt A)
- Việc kế tiếp: làm M4-F4 (Playwright 1280×800 + reviewer toàn milestone + README) khi người dùng yêu cầu
- Đang làm: không
- Chờ người dùng: yêu cầu bắt đầu M4-F4
- Blocker: không
- Test/Review gần nhất: M4-F3 — frontend npm test 38 passed (4 file), lint sạch, build pass; backend pytest 120 passed (1 warning Starlette có sẵn); tester PASS (36 passed ở thời điểm kiểm tra + chạy lặp SessionPage 3 lần không flaky + 4 test API tạm, đã xoá `.tmp-tests/`); reviewer PASS (đã sửa các gợi ý: dirty-check trước khi PUT, keepalive khi rời route SPA, bỏ lặp live region/tiêu đề 404, `--fs-body` cho câu hỏi); UI tự kiểm Playwright 1280×800: Probe→Learn→Prove, F5/back giữ dữ liệu, `/session/khong-co` báo rõ, không doodle/highlight/tràn ngang
