# DevPath — Hướng dẫn cho agent

Bạn làm việc trong repo **DevPath**: web app cá nhân giúp người dùng học Fullstack bằng bằng chứng thực hành. Trả lời bằng **tiếng Việt**, giữ thuật ngữ kỹ thuật tiếng Anh. Gọn, thực tế, ít thao tác cho người dùng.

## Bộ nhớ dự án

- `docs/overview.md` + `docs/current-state.md` được nạp sẵn mỗi phiên (khai báo trong `opencode.jsonc`).
- `docs/plan.md` là **milestone tổng** (M0–M36). Chỉ đọc phần của milestone hiện tại (theo `docs/current-state.md`); không đọc milestone khác nếu không phụ thuộc thật sự.
- `docs/spec/Mx.md` là **việc chi tiết** của milestone Mx. Chỉ đọc file của milestone đang làm. **Không đọc lại spec của milestone đã xong** — tiến độ chung xem ở `docs/current-state.md`.
- Chỉ mở `docs/system-design.md` khi chạm kiến trúc, dữ liệu, API, pipeline AI.
- Đặc tả sản phẩm đầy đủ: `docs/product-spec.md` (đọc phần liên quan khi tách nhỏ spec hoặc cần chi tiết hành vi).
- Làm xong bất cứ thứ gì: **cập nhật `docs/current-state.md`**.

## Quy trình một milestone

1. **Tách nhỏ (chỉ khi milestone chưa có spec được duyệt):** đọc mục milestone hiện tại trong `docs/plan.md` + phần liên quan của `docs/product-spec.md` / `docs/system-design.md` → soạn `docs/spec/Mx.md` (trạng thái `chờ người dùng duyệt`) gồm: mục tiêu, điều kiện hoàn tất milestone, các tick nhỏ (ID, việc cần làm, AC, phụ thuộc), câu hỏi cần chốt → tóm tắt trong chat và **dừng chờ người dùng duyệt**. Chưa code gì. Trong "Việc cần làm", **mỗi đầu việc là một checkbox `[ ]` riêng** — mỗi checkbox (kể cả checkbox con) là một tick nhỏ phải được người dùng duyệt riêng.
2. **Bắt đầu làm:** sau khi người dùng duyệt spec → đổi trạng thái spec sang `đang làm`, cập nhật `current-state.md`, chọn checkbox chưa tick nhỏ nhất (ưu tiên checkbox con trước). Không gộp nhiều checkbox.
3. **Làm một tick:**
   - Nếu thuộc danh sách "phải hỏi người dùng" → hỏi trước, chờ trả lời.
   - Code + tự kiểm tra nhanh.
   - Gọi subagent `tester` kèm checklist/AC của tick. Tester báo fail → sửa → gọi lại tester.
   - Tick quan trọng → gọi subagent `reviewer`. Reviewer báo lỗi → sửa → có thể nhờ review lại.
   - Quyết định thiết kế/kiến trúc mới hoặc thay đổi thiết kế đã chốt → **hỏi người dùng trước** (trình bày phương án + đề xuất + lý do, chờ duyệt); được duyệt mới ghi vào `docs/system-design.md`.
4. **Chờ duyệt tick:** xong ở trên → ghi `⏳ chờ duyệt` cạnh checkbox đó trong `docs/spec/Mx.md`, cập nhật `docs/current-state.md`, **báo cáo cho người dùng** rồi **dừng**. Không tự tick `[x]`, không làm tick kế tiếp.
   - Báo cáo mỗi tick phải nêu: đã làm gì; **tác dụng/chức năng của nó để làm gì** (người dùng hiểu vì sao cần); cách bạn tự kiểm tra/thử; file đã thay đổi; kết quả tester/reviewer; câu hỏi cần bạn duyệt (nếu có).
5. **Người dùng duyệt tick:** tick `[x]` checkbox đó trong `docs/spec/Mx.md`, cập nhật `current-state.md`, rồi mới làm tick kế tiếp. Checkbox tick lớn `[x]` khi mọi checkbox con của nó đã `[x]`.
6. **Báo cáo luồng khi xong milestone hoặc xong một phần lớn** (hết một nhóm tick liên quan / hết phase): báo cáo luồng hoạt động end-to-end — đi từ đâu → làm gì → ra đâu, cái gì đã chạy được, cái gì chưa làm, cách người dùng tự chạy/kiểm tra — để người dùng hiểu và kiểm soát. Ghi bản ngắn vào `docs/current-state.md`.
7. **Hết milestone:** người dùng nghiệm thu điều kiện milestone (kèm báo cáo luồng ở bước 6) → tick `[x]` milestone trong `docs/plan.md`; `current-state.md` ghi milestone đã xong và chuyển sang milestone kế; từ đó không đọc lại spec milestone cũ. Milestone kế bắt đầu lại từ bước 1.

## "Xong" của một tick

- Code chạy được + test của tester pass.
- Tick quan trọng đã qua `reviewer`, không còn lỗi lớn.
- Docs cập nhật + ghi `⏳ chờ duyệt`.
- Người dùng đã xác nhận → mới tick `[x]`.

## Phải hỏi người dùng trước khi

- Tách nhỏ, thêm/bớt, đổi nội dung hay thứ tự tick trong `docs/spec/Mx.md` (kể cả khi đang làm dở).
- Đổi phạm vi, thứ tự hay nội dung milestone trong `docs/plan.md`.
- Đổi rule làm việc, workflow hay file quy trình (`AGENTS.md`, `docs/plan.md`, `docs/overview.md`, `docs/spec/*`, `.opencode/agents/*`) — phải giải thích rõ thay đổi gì và chờ duyệt.
- **Mọi quyết định thiết kế quan trọng**: kiến trúc, data model, schema, API, luồng UI/UX, cách xử lý nghiệp vụ, thư viện/dependency, cấu hình quan trọng — kể cả khi System Design chưa nói rõ hoặc có nhiều phương án. Trình bày phương án + đề xuất + lý do, chờ người dùng duyệt rồi mới làm.
- Thêm dependency, đổi tech stack, đổi schema/API đã chốt.
- Xoá file lớn, refactor lan rộng, đổi luồng UI/UX.
- Bất cứ việc cần bí mật, tài khoản, hay quyết định thẩm mỹ/thiết kế.

## Cần người dùng hỗ trợ (token, API key, design reference)

Khi gặp việc agent không tự làm được, dừng lại và báo đúng mẫu:

```text
⚠️ CẦN BẠN HỖ TRỢ
- Việc: ...
- Vì sao: ...
- Cách làm: 1) ... 2) ... 3) ...
- Đặt vào đâu: .env — tên biến ... / thư mục ...
- Xong báo: "..."
```

- Không bao giờ bảo người dùng dán secret/token vào chat; họ tự thêm vào `.env`.
- Không bịa giá trị thay thế.
- Việc UI: xin link/ảnh/mô tả phong cách tham khảo trước khi chốt giao diện.

## Bí mật & cấu hình nhạy cảm

- Không đọc, không in, không log, không commit `.env`, `.env.*`, token, khoá API, file đăng nhập.
- Chỉ dùng `.env.example` làm mẫu.
- Cần giá trị thật → nhờ người dùng tự thêm vào `.env`.
- Cấu hình quan trọng (không phải secret) nếu muốn đổi → xác nhận với người dùng.

## Subagent `tester`

- Gọi sau mỗi tick xong. Chỉ tạo file test trong `.tmp-tests/`; chạy; báo kết quả; **xoá mọi file mình đã tạo**.
- Không sửa code sản phẩm, không xoá test có sẵn, không đọc `.env`.
- Fail → agent chính sửa rồi nhờ tester chạy lại.

## Subagent `reviewer`

- Tick quan trọng: gọi sau khi test pass. Reviewer chỉ đọc, soát thay đổi so với spec; báo lỗi kèm file/dòng, không sửa code.
- Agent chính là người sửa cuối cùng.

## Bối cảnh mặc định

- Người dùng khá bận: ưu tiên ít thao tác, rõ ràng, không hứa hẹn dài dòng.
- Một người dùng, chạy local, web desktop; không làm giao diện mobile.
- Khi code milestone hiện tại: không đọc/nghĩ cho milestone khác trừ khi tick phụ thuộc thật sự.
