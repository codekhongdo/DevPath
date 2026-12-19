# DevPath — Đặc tả sản phẩm MVP (bản chốt)

> Chốt từ quá trình grilling + brainstorming. Nguồn sự thật cho phạm vi, hành vi sản phẩm và giao diện. Kiến trúc kỹ thuật ở `docs/system-design.md`; thứ tự milestone ở `docs/plan.md`; việc chi tiết từng milestone ở `docs/spec/Mx.md`.

## 1. Bài toán & lý do

Người dùng tự học Fullstack, đã có nền Python OOP (~2 năm) và HTML/CSS (~2 năm, đã quên phần thực hành), đã chạm Strategy/Singleton, chưa học system design. Nỗi đau không phải thiếu lộ trình mà là **không có hệ thống nào xác nhận chắc chắn "mình thực sự biết cái này chưa"**:

- Học công nghệ A lại phát hiện thiếu nền của B (FastAPI → SQL, SQLAlchemy, Alembic, JWT), bị kéo sang kiến thức phát sinh và lạc mục tiêu.
- Hiểu khái niệm nhưng quên cú pháp, cấu hình, cách triển khai; mở lại code cũ không nhớ vì sao viết như vậy.
- Dùng AI nhiều: đọc code AI viết dễ tưởng mình hiểu, nhưng không chắc tự viết/tự sửa được.
- Tự tìm tài liệu, chọn phần học, ra bài tập tốn thời gian.

Vì vậy DevPath là **web app cá nhân một người dùng** (không đa người dùng), chức năng cốt lõi là: ghi nhận bằng chứng năng lực quan sát được → sinh lộ trình theo hiện trạng → giao việc đúng lúc → kiểm tra bằng bài tập nhẹ và project có độ khó → chặn lạc đường khi phát hiện lỗ hổng.

## 2. Mục tiêu

- Đích 6–12 tháng: tự build & deploy web app fullstack với **Python/FastAPI + PostgreSQL/SQLAlchemy/Alembic + Auth + JS/TypeScript + React + Docker/CI-CD/deploy**; DSA theo mốc NeetCode.
- Mở app lên biết ngay việc tiếp theo; học lúc nào cũng được, không bị bó theo thời gian.
- Mỗi unit học có: tài liệu đúng phần (brief tiếng Việt + nguồn), bài kiểm tra nhẹ, bằng chứng rõ từng bậc.
- Hoàn thành module bằng mini-project/project có độ khó bắt tư duy, AI được dùng tự do; project đủ tốt để vào CV; đánh giá bằng chất lượng sản phẩm + **vấn đáp**.
- Lỗ hổng nền được xử lý nhưng không kéo lộ trình vô hạn.

### Non-goals (cố tình không làm ở MVP)

- Đa người dùng, đăng ký/đăng nhập, sharing, leaderboard.
- Giao diện mobile (chỉ web desktop; cửa sổ hẹp không ưu tiên).
- Lịch kiểm tra trễ / ôn tập ngắt quãng tự động, mọi thứ theo giờ, timer, thống kê thời gian học.
- Mạng xã hội tự tìm video + timestamp; dịch nguyên văn tài liệu; AI giảng bài hoàn chỉnh làm nguồn chính.
- 10 dạng bài tập; danh mục 60–90 unit soạn sẵn đầy đủ ngay từ đầu.
- Phân tích lịch sử commit/PR/toàn bộ tài khoản GitHub.
- Khóa framework/công nghệ cho chính DevPath (thuộc System Design).

### Anti-goals (chạy được nhưng vẫn tính là thất bại)

- Người dùng được tính đạt bậc cao chỉ vì AI viết hộ code mà không giải thích được hoặc không xử lý được task đánh đố.
- Roadmap phình vô hạn: detour không khép, unit mới sinh liên tục.
- App thành nơi đọc tài liệu thụ động; không có bằng chứng nào được ghi.
- Chấm "đạt/trượt" chung chung không có tiêu chí/căn cứ; tiến bộ đo bằng số giờ hoặc số video.
- Hạ chuẩn tài liệu chỉ để có nguồn tiếng Việt.

## 3. Ràng buộc

- **Sản phẩm:** một người dùng, cá nhân; dữ liệu và cấu hình nằm trong tài khoản/máy người dùng; xuất dữ liệu được.
- **Học tập:** không lịch trình theo giờ, không nhắc ôn; bằng chứng chỉ đến từ hành vi quan sát được; GitHub và tự khai chỉ là giả thuyết.
- **AI:** model, chi phí, nơi chạy và stack là giả định mở — để System Design.
- **Vận hành:** người dùng khá bận → thao tác mỗi phiên phải gọn, mọi thứ chạy được theo đơn vị unit/project, dừng ngang được.

## 4. Hướng đã cân nhắc

| Hướng | Đánh đổi | Chọn? |
| --- | --- | --- |
| UI A — Today-first: 3 tab Today/Roadmap/Projects, mở lên là thấy việc chính, session một trang | Ít thấy bức tranh lớn ngay; bù lại nhanh, nhẹ | ✅ |
| UI B — Bản đồ + khay phiên 2 cột | Thấy kế hoạch liền nhưng nhiều quyết định mỗi lần mở, chật | ❌ |
| UI C — Sổ học: mỗi unit một trang kiểu Notion, Today chỉ là mục lục | Xem lại tốt nhưng build nặng, dễ thành đọc thụ động | ❌ |
| Roadmap cố định do ta soạn + AI chỉ cá nhân hóa | Ổn định, nhưng cứng, không theo sát hiện trạng | ❌ |
| Roadmap AI tự sinh trên catalog có ID ổn định + ràng buộc | Linh hoạt theo hiện trạng; cần ràng buộc để khỏi trôi | ✅ |
| Tài liệu: dịch nguyên văn + AI giảng làm nguồn chính | Tốn công, dễ sai thuật ngữ, cũ | ❌ |
| Tài liệu: nguồn gốc + brief tiếng Việt, fallback AI dạy từ docs | Giữ nguồn chuẩn, tiếng Việt đủ hiểu | ✅ |
| Kiểm tra trễ 3–7 ngày / ôn ngắt quãng | Bắt quên tốt nhưng tạo lịch, áp lực; người dùng bận | ❌ |
| Hồi tưởng khi quay lại (không lịch, ≤ 2 phút) | Rẻ, không chặn; không thay thế được ôn tập | ✅ |
| Project: bắt khai báo AI + phần tự viết không AI | Chắc bằng chứng nhưng gò bó, thêm thủ tục | ❌ |
| Project: độ khó bắt tư duy + chấm chất lượng + vấn đáp | Tự do dùng AI, gọn; phụ thuộc chất lượng phỏng vấn | ✅ |

## 5. Thiết kế đã chốt

### 5.1 Mô hình năng lực

- Thang 3 bậc: **Giải thích → Tái tạo → Chẩn đoán**.
- Bằng chứng chỉ ghi từ hành vi quan sát được (trả lời, viết code, sửa lỗi, bảo vệ project). Mỗi bằng chứng lưu bậc, ngày quan sát, căn cứ.
- Không tự tụt bậc, không có lịch kiểm tra lại. Tiến bộ đo bằng bằng chứng, không bằng thời gian.
- GitHub (repo được chọn) và tự khai chỉ sinh **giả thuyết** cần kiểm tra.

### 5.2 Lỗ hổng & chống lạc đường

- **Blocker**: thiếu nó thì bài hiện tại không làm được. **Nợ kiến thức**: thiếu nhưng không chặn → chỉ ghi nhận.
- Detour chỉ cho blocker: tối đa **1 tầng tiên quyết**, tối đa **2–3 micro-task**, đạt tối thiểu bậc Giải thích là quay lại lộ trình chính. AI phải hỏi trước khi vượt giới hạn.
- **Hồi tưởng khi quay lại:** "kỹ năng cũ" = unit tiên quyết (trực tiếp hoặc gián tiếp) đã có bằng chứng của unit sắp học. Mở unit đó → 1 câu warm-up ≤ 2 phút, không chặn, không tính bài kiểm tra. Không trả lời được → chỉ gợi ý thêm vào nợ.

### 5.3 Vòng học mỗi unit

`Probe → Learn → Prove → Commit`

- **Probe:** 1 câu/bài ngắn kích hoạt, không tính bằng chứng.
- **Learn:** gói học cache gồm nguồn + đúng phần cần học + brief tiếng Việt (vì sao học, 3–5 ý chính, câu hỏi tự trả lời, glossary Anh–Việt). Không dịch nguyên văn; hỏi sâu thì giải thích ngay; có panel "Hỏi AI". Ghi chú không chấm. Không theo dõi thời gian xem.
- **Prove (nhẹ):** 1 câu hiểu tác dụng/chức năng/vấn đề + 1 bài đọc hiểu code + 1 đoạn ngắn tự viết với **1–3 syntax trọng tâm**. Không bắt lỗi cú pháp vụn; tra cứu cú pháp thoải mái.
- **Chấm:** rubric tiêu chí rõ, hiện từng tiêu chí + căn cứ (đoạn/câu nào), không "đạt/trượt" chung. Bài code cần bằng chứng thực thi: test chạy trong trình duyệt cho JS/Python nhỏ; môi trường thật thì chạy local và dán output. Mọi phán quyết lưu căn cứ để chống AI tự xác nhận.
- **Trần thử:** 2 lần cả bộ Prove của unit. Lần 3 buộc đổi tài liệu/cách học, không lặp đề.
- **Commit:** ghi bậc đạt được + ngày quan sát, nợ kiến thức hình thành, quyết định việc kế tiếp.
- Bài chẩn đoán ở onboarding làm tốt thì ghi bằng chứng luôn vào unit tương ứng.

### 5.4 Tài liệu

- Thứ tự chọn nguồn: docs chính thức → video/bài viết đã kiểm chứng → nguồn tiếng Việt nếu đạt chuẩn (không hạ chuẩn vì tiếng Việt).
- Mỗi unit có gói học cache dùng lại; nguồn phải còn sống và đúng chủ đề; timestamp video chỉ ghi khi xác minh được, không thì ghi "phần X".
- Không có nguồn đạt chuẩn → AI dạy trực tiếp từ docs chính thức bằng tiếng Việt, không đưa link rác.

### 5.5 Roadmap

- **Catalog kỹ năng** có ID ổn định: miền, tiên quyết, bậc đích. Bằng chứng luôn gắn vào ID.
- AI **tự sinh roadmap theo hiện trạng** trên catalog. Mục mới ngoài catalog: nhãn "đề xuất mới", có lý do, tối đa 3 mục mỗi lần tái lập, người dùng duyệt.
- Tái lập theo mốc (cuối module hoặc thay đổi lớn về bằng chứng); giữa các mốc chỉ chèn/bỏ vài mục.
- **Cửa sổ hoạt động 10–15 unit**, phần còn lại là backlog chưa lên lịch.
- Mọi thay đổi hiển thị dạng **diff kèm lý do**.

### 5.6 Cửa ải project

- Mini-project giữa module, project cuối module; mở khi đủ unit tiên quyết.
- **AI được dùng tự do**, không cần khai báo. Đề bài thiết kế bắt tư duy: yêu cầu mở/trade-off, thay đổi qua nhiều vòng, tích hợp code cũ của người dùng, bug/edge case, ràng buộc phi chức năng.
- Đánh giá = **chất lượng sản phẩm** (đúng, test, kiến trúc, xử lý biên, bảo mật) + **vấn đáp** (3–5 câu, hỏi vì sao chọn, cách code chạy, đổi gì nếu..., bắt chỉ vào chỗ trong code). Vấn đáp là căn cứ quyết định khi code có thể do AI viết.
- Đạt → bằng chứng bậc Tái tạo/Chẩn đoán cho các unit liên quan + project vào danh sách CV. Chưa đạt → chỉ rõ chỗ yếu, bổ sung đúng chỗ, không làm lại cả project.

### 5.7 Onboarding

1. Xác nhận đích & stack (sửa được).
2. Tự khai ngắn → nhãn "giả thuyết".
3. Nối GitHub bằng token, **chỉ quét repo người dùng chọn** → rút giả thuyết.
4. Chẩn đoán 5–8 bài trải miền (giải thích, đọc code, viết code, thiết kế) + 1–2 probe từ repo.
5. Bản đồ bằng chứng ban đầu + roadmap cửa sổ đầu tiên.

### 5.8 Giao diện (Hướng A — web desktop)

Điều hướng: 3 tab `Today · Roadmap · Projects`, Settings ở góc. Onboarding chạy một lần. Session và Project là trang mở từ Today. UI tiếng Việt, giữ thuật ngữ kỹ thuật tiếng Anh; tối giản kiểu tài liệu + thẻ, chữ là chính. Chỉ thiết kế cho web desktop (không có layout mobile riêng); cửa sổ hẹp không tối ưu.

**Today**
- Thẻ việc chính duy nhất theo ưu tiên: detour/nợ thành blocker đang mở → unit kế tiếp → cửa ải project; kèm 1 câu lý do và nút "Bắt đầu".
- Thẻ warm-up hồi tưởng (1 câu ≤ 2 phút): Trả lời / Bỏ qua, đi tiếp.
- Danh sách phụ: detour đang mở, project đang chờ, nợ kiến thức (không chặn).
- Banner "Roadmap vừa thay đổi — xem diff".
- Không timer, không thống kê giờ.

**Session** (một trang, thanh tiến độ 4 bước)
- Probe → Learn → Prove → Commit. Lưu nháp giữa chừng, quay lại làm tiếp được.
- Learn: brief, nguồn + phần cần học (link tab mới), ô ghi chú, panel "Hỏi AI", nút "Đã học xong".
- Prove: ô text hoặc editor code; test trong trình duyệt cho JS/Python nhỏ; kết quả từng tiêu chí + căn cứ; lần 2 trượt → đổi cách.
- Phát hiện blocker giữa chừng → hộp thoại: vì sao cần học bù, "Học bổ sung (≤ 3 micro-task)" hoặc "Ghi nợ, tiếp tục"; vượt giới hạn → hỏi trước.
- Commit: bậc đạt được + ngày, nợ hình thành, việc kế tiếp → "Về Today".

**Roadmap**
- Cửa sổ hoạt động (10–15 unit theo module, thứ tự AI xếp) và Backlog thu gọn.
- Mỗi unit: trạng thái (chưa học / đang học / có bằng chứng / nợ / đã vững từ chẩn đoán / mới) + bậc.
- Trang chi tiết unit: tiên quyết, bậc đích, bằng chứng + ngày, lịch sử thử.
- Đề xuất mới (≤ 3/lần): lý do, ảnh hưởng, Duyệt / Từ chối.
- Diff tái lập: thêm/bỏ/đổi thứ tự kèm lý do.
- Bản đồ bằng chứng: lưới unit theo module × 3 bậc.

**Projects**
- Danh sách cổng project theo module: chưa mở / đang làm / chờ vấn đáp / đạt / cần bổ sung.
- Trang project: mục tiêu, yêu cầu mở/trade-off, ràng buộc, tiêu chí đánh giá, link repo CV.
- Nộp: repo URL + nhánh/commit (hoặc link bản chạy).
- AI review sản phẩm: báo cáo theo rubric + sinh câu hỏi vấn đáp từ chính code.
- Vấn đáp chat: 3–5 câu, bắt chỉ vào code; chốt đạt/cần bổ sung + bậc bằng chứng. Làm ngay sau khi nộp hoặc để "chờ vấn đáp"; **project chỉ tính đạt sau vấn đáp**.

**Settings**
- Hồ sơ đích/stack, tự khai; GitHub (token, repo được quét, giả thuyết đã rút); danh mục & đề xuất mới; xuất dữ liệu.

### 5.9 Quy tắc vận hành đã chốt thêm

- Warm-up không trả lời được → chỉ gợi ý thêm vào nợ, người dùng quyết định.
- Vấn đáp có thể để sau ("chờ vấn đáp"); không chặn việc khác.
- Session lưu nháp; không giới hạn thời gian; phiên kết thúc khi xong unit hoặc khi người dùng dừng.

### Đã khóa (từ grilling)

- Đích Fullstack: FastAPI + PostgreSQL/SQLAlchemy/Alembic + Auth + TS/React + Docker/CI-CD; DSA theo NeetCode.
- Thang bằng chứng 3 bậc; GitHub/tự khai là giả thuyết; không lịch kiểm tra trễ.
- Luật blocker/nợ, detour ≤ 1 tầng, ≤ 2–3 micro-task, quay lại ở bậc Giải thích, hỏi trước khi vượt.
- Vòng `Probe → Learn → Prove → Commit`; Prove nhẹ, syntax không chấm nghiêm; trần 2 lần thử.
- Gói học = nguồn gốc + brief tiếng Việt; nguồn chuẩn trước ngôn ngữ; fallback AI dạy từ docs.
- Roadmap AI tự sinh trên catalog có ID; đề xuất mới ≤ 3/lần; cửa sổ 10–15 unit; diff kèm lý do.
- Project AI hỗ trợ tự do, độ khó bắt tư duy, chấm chất lượng + vấn đáp; đạt mới tính bằng chứng.
- Today ưu tiên cố định; không timer/ngân sách thời gian; UI hướng A, web desktop.

## 6. Giả định mở & rủi ro

- **Giả định mở:** stack của chính DevPath, nơi lưu dữ liệu, model AI, chi phí; catalog 60–90 unit và quan hệ tiên quyết; danh sách project + thang độ khó; rubric chấm project và bộ câu hỏi vấn đáp mẫu; các con số (5–8 bài chẩn đoán, 2 lần thử, 3–5 unit/mốc, 10–15 unit cửa sổ) có thể tinh chỉnh; GitHub token cá nhân, chỉ đọc repo được chọn.
- **Phần nhường người triển khai tự quyết (System Design):** lưu trữ, API nội bộ, cách gọi AI, cấu trúc dữ liệu chi tiết, cách chạy test trong trình duyệt, UX chi tiết trong từng màn hình.
- **Rủi ro còn lại:**
  - Project vẫn có thể bị AI làm hộ nếu độ khó không đủ → dồn trọng lượng vào vấn đáp; cần thử vài lần để hiệu chỉnh.
  - AI phỏng vấn có thể dễ dãi/không nhất quán → cần rubric + bắt chỉ vào dòng code; theo dõi vài tuần đầu.
  - Bỏ lịch kiểm tra trễ → quên chỉ lộ gián tiếp qua project; warm-up giảm nhẹ, không thay thế.
  - Người dùng bận + project gate dễ bỏ dở → cửa ải chia vòng nhỏ.
  - Catalog/tiên quyết sai → roadmap lệch; bản đầu cần duyệt thủ công.

## 7. Việc tiếp theo

- [ ] Chuyển sang **System Design**: chốt stack DevPath, lưu trữ, cấu trúc dữ liệu (catalog, unit, evidence, attempt, debt, roadmap snapshot, project, interview), pipeline AI (onboarding, sinh roadmap, soạn gói học, sinh & chấm bài, review project, vấn đáp), cơ chế chạy test trong trình duyệt.
- [ ] Soạn catalog Fullstack ban đầu (module, unit, tiên quyết, bậc đích) + duyệt thủ công.
- [ ] Soạn project gate mẫu cho module đầu + rubric + bộ câu hỏi vấn đáp mẫu.
- [ ] Chốt phạm vi module đầu tiên để build thử end-to-end (onboarding → Today → Session → Roadmap).
- [ ] Chỉ sau khi kế hoạch được duyệt mới lập danh sách việc và viết code.
