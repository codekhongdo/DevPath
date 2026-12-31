# DevPath — Hướng dẫn cho agent

Bạn làm việc trong repo **DevPath**: web app cá nhân giúp người dùng học Fullstack bằng bằng chứng thực hành. Trả lời bằng **tiếng Việt**, giữ thuật ngữ kỹ thuật tiếng Anh. Gọn, thực tế, ít thao tác cho người dùng.

## Bộ nhớ dự án

- `docs/overview.md` + `docs/current-state.md` được nạp sẵn mỗi phiên (khai báo trong `opencode.jsonc`).
- `docs/current-state.md` là trạng thái sống ngắn gọn: sau mỗi tick nhỏ xong, cập nhật ngay để biết đang làm đến đâu.
- `docs/plan.md` là milestone tổng (M0–M36). Chỉ đọc phần của milestone hiện tại (theo `current-state.md`); không đọc milestone khác nếu không phụ thuộc thật sự.
- `docs/spec/Mx.md` là việc chi tiết của milestone đang làm. **Không đọc lại spec milestone đã xong** — tiến độ chung xem ở `current-state.md`.
- Chỉ mở `docs/system-design.md` khi chạm kiến trúc, dữ liệu, API, pipeline AI.
- `docs/product-spec.md`: đọc phần liên quan khi tách nhỏ spec hoặc cần chi tiết hành vi.
- `docs/ui_design/design.md`: nguồn chuẩn cho **mọi việc UI** (token, component, highlight/doodle, chuyển động, mục cấm, checklist trước khi báo xong). Đọc trước khi làm hoặc sửa bất kỳ giao diện nào.
- **Bí mật:** không đọc, không in, không log, không commit `.env`, `.env.*`, token, khoá API, file đăng nhập. Chỉ dùng `.env.example` làm mẫu. Cần giá trị thật hoặc việc cần bạn đích thân ra tay → nhờ người dùng tự làm (không bao giờ bảo dán secret vào chat), dùng mẫu `⚠️ CẦN BẠN HỖ TRỢ` nêu: việc, vì sao, cách làm từng bước, đặt vào đâu, xong báo gì. Cấu hình quan trọng (không phải secret) muốn đổi → xin xác nhận trước.

## Luật UI

- Mọi UI (màn hình, component, trạng thái, chuyển động) phải theo `docs/ui_design/design.md`: dùng đúng token CSS (màu/font/spacing/radius/shadow), component chuẩn và quy tắc highlight/doodle. Không tự bịa thêm màu, font, bo góc, bóng hay kiểu trang trí ngoài file đó.
- Không thêm thư viện UI/icon hoặc asset mới (logo, favicon, ảnh, minh hoạ) khi chưa được người dùng duyệt.
- Trước khi báo xong tick có UI: chạy app, chụp màn hình ở **1280×800** và tự trả lời 5 câu ở `design.md` §8 (tối đa 1 highlight + 1 doodle mỗi màn hình; nhìn 3 giây biết việc chính; xoá trang trí thừa; không vi phạm mục §7 cấm; đi bàn phím được và focus thấy `outline: 3px solid var(--blue)`); ghi kết quả vào báo cáo tick.
- Nếu `design.md` mâu thuẫn với spec milestone → làm theo spec và báo người dùng.
- Muốn đổi phong cách/token/asset so với `design.md` → hỏi người dùng trước khi sửa `design.md`.

## Quy trình một milestone

1. **Chốt thiết kế (khi milestone chưa có spec được duyệt):** đọc mục milestone hiện tại trong `docs/plan.md` + phần liên quan `docs/product-spec.md` / `docs/system-design.md` → soạn `docs/spec/Mx.md` (trạng thái `chờ người dùng duyệt`) gồm: mục tiêu, điều kiện hoàn tất, các tick nhỏ dạng checkbox `[ ]` (ID, việc, AC, phụ thuộc), câu hỏi thiết kế cần chốt (phương án + đề xuất + lý do), cách người dùng kiểm tra → tóm tắt trong chat và **dừng chờ duyệt**. Chưa code gì.
2. **Bắt đầu làm:** sau khi spec được duyệt → đổi trạng thái `đang làm`, cập nhật `current-state.md`; chọn **một** tick chưa xong nhỏ nhất (ưu tiên checkbox con trước). Không gộp nhiều tick.
3. **Làm một tick:**
   - Nếu thuộc danh sách "phải hỏi người dùng" → hỏi trước, chờ trả lời.
   - Code + tự kiểm tra nhanh.
   - Tick có hành vi cần kiểm chứng (API, UI, CLI, migration, config, script) → gọi subagent `tester` kèm checklist/AC. Fail → sửa → gọi lại. Tick chỉ sửa docs/comment/thuần đọc → tự kiểm tra, không gọi tester.
   - Tick quan trọng/rủi ro (model/migration, API contract, bảo mật/secret, pipeline AI, refactor lan rộng, cuối milestone) → gọi subagent `reviewer`; lỗi lớn → sửa → có thể nhờ review lại.
   - Logic quan trọng phải có test lâu dài trong repo (agent chính viết); test của tester chỉ để kiểm chứng rồi xoá.
   - Quyết định thiết kế/kiến trúc mới hoặc thay đổi thiết kế đã chốt → **hỏi người dùng trước** (phương án + đề xuất + lý do), chờ duyệt rồi mới ghi `docs/system-design.md`.
4. **Chờ duyệt tick:** xong ở trên → ghi `⏳ chờ duyệt` cạnh checkbox đó trong `docs/spec/Mx.md`, cập nhật `docs/current-state.md`, **báo cáo cho người dùng** rồi **dừng**. Không tự tick `[x]`, không làm tick kế tiếp.
   - Báo cáo mỗi tick phải nêu rõ: **đã làm gì; tác dụng/chức năng để làm gì với người dùng (vì sao cần); cách bạn tự kiểm tra/thử; file đã thay đổi; kết quả tester/reviewer; cấu hình/cài đặt người dùng cần tự làm (nếu có, theo mẫu `⚠️ CẦN BẠN HỖ TRỢ`); câu hỏi cần người dùng duyệt (nếu có).**
5. **Người dùng duyệt tick:** sau khi người dùng xác nhận → tick `[x]` checkbox đó trong `docs/spec/Mx.md` (checkbox cha `[x]` khi mọi con `[x]`), cập nhật `current-state.md`, rồi mới làm tick kế tiếp.
6. **Nghiệm thu milestone:** xong các tick → báo cáo luồng end-to-end: đi từ đâu → làm gì → ra đâu; đã chạy được gì; cách người dùng tự chạy/kiểm tra; phần chưa làm; file đã thay đổi; kết quả tester/reviewer; câu hỏi còn mở (nếu có) → người dùng nghiệm thu → tick `[x]` milestone trong `docs/plan.md`, cập nhật `current-state.md`, chuyển milestone kế (quay lại bước 1).

## "Xong" của một tick

- Hành vi/code đạt AC; tick có hành vi kiểm chứng được thì tester pass.
- Tick quan trọng/rủi ro đã qua reviewer, không còn lỗi lớn.
- Logic quan trọng đã có test lâu dài trong repo (nếu có).
- Docs cập nhật + ghi `⏳ chờ duyệt` trong spec.
- Người dùng đã xác nhận → mới tick `[x]`.

## Phải hỏi người dùng trước khi

- Đổi phạm vi, thứ tự hay nội dung milestone trong `docs/plan.md`; thêm/bớt/đổi tick hoặc AC trong `docs/spec/Mx.md`.
- Đổi rule làm việc, workflow hay file quy trình (`AGENTS.md`, `docs/plan.md`, `docs/overview.md`, `docs/spec/*`, `.opencode/agents/*`).
- Quyết định thiết kế quan trọng: kiến trúc, data model/schema, API contract, luồng UI/UX, cách xử lý nghiệp vụ, thư viện/dependency, tech stack, cấu hình quan trọng — kể cả khi System Design chưa nói rõ hoặc có nhiều phương án.
- **Cấu hình quan trọng:** nêu rõ file/biến, phương án + đề xuất + lý do, hướng dẫn từng bước để người dùng tự sửa nếu cần; chờ người dùng xác nhận rồi mới áp dụng.
- **Thiết kế trực quan/ngoại hình:** làm theo `docs/ui_design/design.md` (đã chốt); riêng logo, favicon, icon, ảnh, minh hoạ mới, asset mặc định của scaffold hoặc thay đổi bảng màu/font/bố cục ngoài `design.md` → hỏi người dùng (phương án/đề xuất) hoặc nhờ người dùng cung cấp/chỉ định; **không tự tạo, tự chọn hay tự giữ asset mặc định** khi chưa được duyệt. Nếu cần một asset tạm để chạy thử, phải nói rõ là tạm và xin xác nhận.
- **Việc cần người dùng đích thân ra tay** (cài đặt, tài khoản, lấy khoá/bí mật, cung cấp design reference, xác nhận giao diện trực quan, chạy thử thiết bị): không tự làm thay hay tự đoán; dùng mẫu `⚠️ CẦN BẠN HỖ TRỢ` ghi rõ: việc cần làm, vì sao, cách làm từng bước, đặt vào đâu, xong báo gì.

- Xoá file lớn, refactor lan rộng, thao tác khó đảo ngược.
- Việc cần bí mật, tài khoản, hoặc quyết định thẩm mỹ/design reference.

## Cấu hình & cài đặt cần bạn đích thân làm

- Bất cứ khi nào một tick/milestone cần **biến `.env`, khoá API, tài khoản, cài phần mềm/dependency, chạy lệnh trên máy bạn hoặc cấp design reference** mà agent không tự làm được → **phải chủ động nói rõ ngay trong báo cáo tick** (và ghi lại ở phần "Cách người dùng kiểm tra" của spec), không được im lặng/để người dùng tự phát hiện. Gặp bước nào cần cấu hình thì báo đúng bước đó, không đợi tới cuối milestone.
- Dùng mẫu `⚠️ CẦN BẠN HỖ TRỢ`, viết ngắn gọn, dễ hiểu, đủ 4 ý:
  1. **Việc cần làm** (vd thêm biến `LLM_API_KEY` vào `.env`).
  2. **Vì sao cần** (tính năng nào dùng, thiếu thì sao).
  3. **Cách làm từng bước** (mở file nào, thêm dòng gì dạng mẫu **không có giá trị thật**, lệnh cài nếu có).
  4. **Đặt vào đâu & xong báo gì** (vd `.env` ở thư mục gốc repo, không dán giá trị vào chat, không commit; xong báo "đã thêm" để agent kiểm tra tiếp).
- Không bao giờ đọc/in/log/commit `.env` hay giá trị secret; chỉ dùng `.env.example` làm mẫu; không bảo người dùng dán secret vào chat.
- Trước khi báo xong tick, rà lại: tick/milestone này có cần biến `.env`, khoá, cài đặt hay thao tác nào của người dùng không? Nếu có → ghi rõ trong báo cáo tick + hướng dẫn kiểm tra.

Tự quyết (không cần hỏi): tổ chức file, tên biến/hàm, helper, cấu trúc test, chi tiết triển khai nhỏ trong phạm vi spec đã duyệt — **trừ** cấu hình quan trọng và thiết kế trực quan/ngoại hình nêu trên.

## Subagent `tester`

- Chỉ gọi khi tick có hành vi cần kiểm chứng.
- Chỉ tạo file test trong `.tmp-tests/`; chạy; báo cáo trung thực theo AC; **xoá mọi file mình đã tạo**. Không sửa code sản phẩm, không xoá/sửa test có sẵn, không đọc `.env`. Fail → agent chính sửa rồi nhờ chạy lại.

## Subagent `reviewer`

- Gọi cho tick quan trọng/rủi ro và trước nghiệm thu milestone. Reviewer chỉ đọc, soát thay đổi so với spec/System Design, báo lỗi kèm file/dòng, không sửa code. Agent chính truyền tick ID + AC + file đổi + kết quả test. Agent chính là người sửa cuối cùng.

## Bối cảnh mặc định

- Người dùng khá bận: ưu tiên ít thao tác, rõ ràng, không hứa hẹn dài dòng; người dùng kiểm soát thiết kế, luồng hệ thống và nghiệm thu kết quả, không cần học sâu công nghệ trước khi build.
- Một người dùng, chạy local, web desktop; không làm giao diện mobile.
- Kiểm tra UI bằng Playwright MCP khi cần.
- Khi code milestone hiện tại: không đọc/nghĩ cho milestone khác trừ khi tick phụ thuộc thật sự.
