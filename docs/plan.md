# DevPath — Kế hoạch triển khai MVP

File này giữ **milestone tổng** theo từng chặng nhỏ (M0–M36). Việc chi tiết của một milestone nằm ở `docs/spec/Mx.md` — chỉ sinh khi bắt đầu milestone đó, phải được người dùng duyệt trước khi code, và không đọc lại sau khi milestone xong. Xong mỗi tick nhỏ trong spec cũng chờ người dùng duyệt rồi mới tick `[x]`.

- Trạng thái sống: `docs/current-state.md`
- Spec sản phẩm: `docs/product-spec.md`
- Kiến trúc: `docs/system-design.md`
- Tick `[x]` ở đây chỉ khi người dùng đã nghiệm thu milestone.

## Phase 0 — Nền móng

### [ ] M0 — Nền móng & scaffold repo

- **Mục tiêu:** chốt cách làm và dựng bộ khung chạy local được.
- **Kết quả chính:** System Design + workflow spec-theo-milestone; backend venv + FastAPI + `GET /api/health` + Alembic tạo DB rỗng + pytest; frontend React + TS + Vite + Tailwind gọi health qua proxy; build xong FastAPI phục vụ cả app; README lệnh chạy; không cần secret.
- **Hoàn tất khi:** người dùng chạy thử skeleton theo README và duyệt System Design.

## Phase 1 — Lõi bằng chứng & phiên học

### [ ] M1 — Catalog unit & seed

- **Mục tiêu:** có danh mục unit ổn định làm nền cho mọi thứ.
- **Kết quả chính:** model `units` + migration; loader seed JSON idempotent; seed module đầu ≥ 12 unit (prereq, target_level, module, order); API danh sách unit + tiên quyết + chi tiết unit.
- **Hoàn tất khi:** Alembic tạo bảng; seed chạy lại không nhân đôi; API trả đúng unit và tiên quyết.

### [ ] M2 — Bằng chứng & trạng thái unit

- **Mục tiêu:** ghi nhận năng lực bằng bằng chứng không tự tụt bậc.
- **Kết quả chính:** model `unit_evidence`, `attempts`, `debts`, `session_drafts` + migration; service tính `current_level`, `last_observed_at`, trạng thái unit theo quy tắc suy diễn; evidence append-only.
- **Hoàn tất khi:** `current_level = max` evidence; không có cơ chế tự tụt; trạng thái unit đúng quy tắc (`placed_out`/`evidenced`/`in_progress`/`debt`/`proposed`/`not_started`).

### [ ] M3 — UI shell desktop

- **Mục tiêu:** có khung app để gắn các màn hình sau.
- **Kết quả chính:** layout 3 tab Today · Roadmap · Projects + Settings; router các route chính với trang rỗng; style Tailwind desktop (tối ưu ≥ 1024px, không layout mobile riêng); trạng thái loading/rỗng/lỗi mẫu.
- **Hoàn tất khi:** điều hướng được giữa các tab; không layout mobile riêng; build không lỗi.

### [ ] M4 — Session khung + Probe + Learn tĩnh + lưu nháp

- **Mục tiêu:** vào được một phiên học và không mất bài đang làm dở.
- **Kết quả chính:** route `/session/:unitId`; stepper 4 bước; API + model nháp (`GET/PUT /sessions/{unit_id}/draft`); Probe 1 câu kích hoạt (không tính evidence); Learn hiển thị nội dung tĩnh từ seed + ô ghi chú + nút "Đã học xong".
- **Hoàn tất khi:** đóng/mở lại phiên làm tiếp đúng bước; không mất câu trả lời dở.

### [ ] M5 — AI client + Prove text sinh đề & chấm rubric

- **Mục tiêu:** AI chấm bài Prove theo tiêu chí có căn cứ, không "đạt/trượt" chung.
- **Kết quả chính:** config đọc `.env` + AI client `complete_json` (retry 1 lần, lỗi cấu hình rõ ràng); pipeline `prove_tasks` (1–3 task text theo unit/target_level) + `grading` (từng tiêu chí `{met, evidence_quote, note}`, `level_awarded`, `missing_points`, `suggested_blocker_unit_ids`); server kiểm tra trích dẫn có thật trong bài làm; API `prove/start`, `prove/submit`; UI Prove nhập text + hiển thị từng tiêu chí, căn cứ, ý thiếu.
- **Hoàn tất khi:** kết quả hiện từng tiêu chí + căn cứ; thiếu ý chỉ rõ ý thiếu; trích dẫn không khớp bài làm bị đánh `unverifiable`, không ghi bậc; output AI sai/thiếu env báo lỗi rõ, không ghi trạng thái rác.

### [ ] M6 — Commit + ghi evidence + trần 2 lần thử

- **Mục tiêu:** khép vòng học bằng bằng chứng thật và giới hạn số lần thử.
- **Kết quả chính:** `POST /sessions/{unit_id}/commit` ghi `unit_evidence` khi đủ điều kiện (level < target vẫn ghi bậc thấp hơn nhưng attempt tính chưa đạt), đóng nháp; `attempt_no = số attempt prove đã graded + 1`; UI Commit hiện bậc đạt được + ngày + "Về Today"; evidence hiện trên unit.
- **Hoàn tất khi:** chạy trọn 1 unit Session → Commit có evidence lưu đúng; lần 3 bị chặn kèm thông báo cần đổi cách (luồng đổi cách chi tiết ở M17).

### [ ] M7 — Today

- **Mục tiêu:** mở app thấy đúng một việc chính nên làm.
- **Kết quả chính:** `GET /api/today` theo ưu tiên cố định (detour đang mở → unit kế tiếp trong window chưa đạt target và đủ nền → project gate `open`), phần chưa làm thì ẩn; danh sách nợ `open`; UI thẻ chính + lý do 1 câu + nút bắt đầu đi đúng đích; không timer.
- **Hoàn tất khi:** mở app thấy đúng 1 việc chính + lý do; bấm vào chạy đúng đích; chưa có dữ liệu thì không lỗi.

### [ ] M8 — Roadmap đọc + chi tiết unit

- **Mục tiêu:** thấy đường đi và bằng chứng từng unit.
- **Kết quả chính:** roadmap đọc từ seed order (cửa sổ trước, sau thay bằng snapshot ở M23) + backlog; API `GET /units/{unit_id}`; UI Roadmap (cửa sổ + backlog + trạng thái unit) và trang chi tiết unit (tiên quyết, bậc đích, evidence + ngày, lịch sử thử).
- **Hoàn tất khi:** trạng thái từng unit đúng quy tắc suy diễn; evidence vừa Commit hiện đúng trên Roadmap và trang unit; **nghiệm thu Phase 1:** chạy trọn 1 unit Today → Commit với AI chấm, evidence lưu đúng và hiện trên Roadmap.

## Phase 2 — Học liệu, code, hồi tưởng, nợ/detour

### [ ] M9 — Gói học cache + UI Learn

- **Mục tiêu:** Learn có gói học tiếng Việt dùng lại được, không chấm ghi chú.
- **Kết quả chính:** model `material_packs` + migration; UI Learn hiển thị nguồn gốc + phần cần học, brief (why, 3–5 ý chính, câu hỏi tự trả lời, glossary Anh–Việt), ô ghi chú (không chấm).
- **Hoàn tất khi:** hiện đúng nguồn + phần cần học + brief; không chấm ghi chú.

### [ ] M10 — AI soạn gói học

- **Mục tiêu:** tự soạn gói học đạt chuẩn và cache theo unit.
- **Kết quả chính:** pipeline `material_pack`: nguồn theo thứ tự ưu tiên (docs chính thức → video/bài kiểm chứng → nguồn Việt đạt chuẩn); kiểm tra link HTTP + domain; timestamps chỉ ghi khi xác minh được; không có nguồn đạt chuẩn → `fallback` dạy từ docs; lưu cache; `POST /units/{id}/material/regenerate`.
- **Hoàn tất khi:** link chết bị loại; nguồn tiếng Việt kém chất lượng bị xếp sau; fallback hoạt động khi không có search; gói đã tạo dùng lại không gọi AI lại.

### [ ] M11 — Panel "Hỏi AI" trong Learn

- **Mục tiêu:** hỏi sâu ngay trong lúc học mà không ảnh hưởng bằng chứng.
- **Kết quả chính:** `POST /api/chat` (SSE) với ngữ cảnh unit + gói học; UI panel chat trong Learn, stream mượt, lỗi có thông báo + thử lại.
- **Hoàn tất khi:** stream hiển thị mượt; lỗi có thông báo + thử lại; không ghi evidence từ chat.

### [ ] M12 — Editor code + runner JS trong trình duyệt

- **Mục tiêu:** Prove bài code chạy test thật ngay trong trình duyệt.
- **Kết quả chính:** `frontend/src/runner/runTests` với Web Worker cho JS (harness assert tối giản, timeout, không network); task code có test; UI editor + kết quả từng test rõ ràng; tích hợp vào Prove.
- **Hoàn tất khi:** test chạy trong trình duyệt có timeout, không network; kết quả từng test hiện rõ; code lỗi/timeout không treo UI.

### [ ] M13 — Runner Python (Pyodide) + dán output môi trường thật

- **Mục tiêu:** chấm được bài code Python nhỏ và bài cần môi trường thật.
- **Kết quả chính:** Pyodide trong Web Worker, nạp lazy, timeout, không network; bài môi trường thật (FastAPI/DB) người dùng chạy local và dán output làm bằng chứng để AI đối chiếu theo tiêu chí; rubric từng tiêu chí cho bài code.
- **Hoàn tất khi:** bài Python nhỏ chạy test trong trình duyệt; dán output được chấp nhận theo tiêu chí; nạp Pyodide lỗi có thông báo + thử lại.

### [ ] M14 — Warm-up hồi tưởng

- **Mục tiêu:** nhớ lại kiến thức cũ nhẹ nhàng, không chặn phiên.
- **Kết quả chính:** phát hiện prereq (trực tiếp/gián tiếp) có evidence, chọn cái có `last_observed_at` cũ nhất; sinh 1 câu (`attempts.kind = warmup`); lưu câu trả lời; sai/không biết → chỉ gợi ý tạo nợ cho prereq (người dùng chọn); thẻ warm-up trên Today.
- **Hoàn tất khi:** không chặn phiên; không xuất hiện khi không có prereq evidence; warm-up không ghi evidence.

### [ ] M15 — Nợ kiến thức

- **Mục tiêu:** ghi nhận lỗ hổng nhẹ mà không làm gián đoạn lộ trình.
- **Kết quả chính:** API `GET/POST /debts`, `PATCH /debts/{id}`; hộp thoại "Ghi nợ, tiếp tục"; danh sách nợ `open` trên Today; trạng thái `open/resolved/dismissed`; AI chỉ gợi ý blocker, không tự tạo detour.
- **Hoàn tất khi:** nợ không chặn luồng; tạo/đóng nợ đúng trạng thái.

### [ ] M16 — Detour học bù

- **Mục tiêu:** xử lý blocker có trần, không lạc đường.
- **Kết quả chính:** model `detours` + API `POST /detours`, `POST /detours/{id}/submit`; pipeline `detour_tasks` (2–3 micro-task, tối đa bậc Giải thích); hộp thoại "Học bổ sung (≤ 3 micro-task)" / "Ghi nợ, tiếp tục"; giới hạn `depth_tier = 1`, `micro_used ≤ 3`, vượt phải hỏi người dùng (`limit_override_by_user = true`); đạt bậc 1 → ghi evidence prereq, đóng detour, quay lại unit; Today ưu tiên detour đang mở.
- **Hoàn tất khi:** AI không tự tạo detour; vượt giới hạn phải hỏi người dùng và ghi nhận; đạt bậc 1 đóng detour và quay lại unit đúng chỗ.

### [ ] M17 — Trần thử & bắt buộc đổi cách lần 3

- **Mục tiêu:** không lặp đề vô hạn khi chưa đạt.
- **Kết quả chính:** gắn vào `prove_tasks`: từ attempt 3 bắt buộc chọn cách đổi (tài liệu khác / cách học khác) trước khi sinh đề mới; đề mới không lặp đề cũ; UI đòi chọn cách đổi trước khi sinh đề.
- **Hoàn tất khi:** không lặp lại đề cũ; UI đòi chọn cách đổi trước khi sinh đề; lưu lựa chọn vào attempt.

## Phase 3 — Onboarding, GitHub, roadmap tự sinh

### [ ] M18 — Profile & onboarding backend

- **Mục tiêu:** lưu được hồ sơ và tiến độ onboarding.
- **Kết quả chính:** model `profile` (một dòng) + migration; `GET/PUT /profile`, `GET /onboarding`, `POST /onboarding/complete`; tự khai lưu đúng nhãn "giả thuyết"; lưu bước đang dừng.
- **Hoàn tất khi:** dừng giữa chừng mở lại đúng bước; hoàn tất đánh dấu `onboarding_done_at`; tự khai được lưu đúng nhãn "giả thuyết".

### [ ] M19 — Onboarding wizard UI

- **Mục tiêu:** người dùng đi onboarding một lần theo từng bước.
- **Kết quả chính:** route `/onboarding`; các bước: xác nhận đích/stack (sửa được), tự khai ngắn (nhãn giả thuyết), GitHub (chỗ nối sang M20/M21 khi có), chẩn đoán (chỗ nối khi có), hoàn tất → vào Today.
- **Hoàn tất khi:** dừng giữa chừng mở lại đúng bước; hoàn tất thì vào Today.

### [ ] M20 — GitHub: chọn repo & rút giả thuyết

- **Mục tiêu:** biến repo thật của người dùng thành giả thuyết cần kiểm tra.
- **Kết quả chính:** `GITHUB_TOKEN` từ env; `GET /github/status` (chỉ có/thiếu, không lộ giá trị), `GET /github/repos`, `PUT /settings/github-repos`, `POST /github/scan` (manifest/README/cấu trúc file → `github_hypotheses`); chỉ đọc repo được chọn; pipeline `hypotheses`; UI chọn repo + hiển thị giả thuyết.
- **Hoàn tất khi:** thiếu token → hướng dẫn thêm vào `.env`, không lộ giá trị; chỉ đọc repo được chọn; giả thuyết lưu trạng thái `untested`.

### [ ] M21 — Chẩn đoán đầu vào

- **Mục tiêu:** đo hiện trạng bằng bài làm thật thay vì cảm giác.
- **Kết quả chính:** pipeline `diagnostic` (5–8 task trải miền + 1–2 probe nhắm hypotheses; mỗi task có unit_id, kind, prompt, criteria, đáp án/căn cứ); `POST /diagnostics/start`, `POST /diagnostics/{attempt_id}/submit`, `POST /diagnostics/finish`, `GET /diagnostics/latest`; làm & chấm; ghi evidence đúng bậc.
- **Hoàn tất khi:** kết quả ghi evidence đúng bậc; làm tốt thì unit `placed_out`.

### [ ] M22 — Bản đồ bằng chứng sau chẩn đoán

- **Mục tiêu:** thấy ngay mình vững gì, chưa có bằng chứng gì.
- **Kết quả chính:** component lưới bằng chứng (module × 3 bậc) hiển thị sau chẩn đoán và trong Roadmap; thấy unit đã vững / chưa có bằng chứng.
- **Hoàn tất khi:** thấy unit đã vững/chưa có bằng chứng rõ ràng; dùng lại được trong Roadmap.

### [ ] M23 — Roadmap generator (cửa sổ đầu tiên)

- **Mục tiêu:** AI xếp cửa sổ học đầu tiên dựa trên bằng chứng, có kiểm tra hợp lệ.
- **Kết quả chính:** model `roadmap_snapshots`; pipeline `roadmap` (catalog + evidence + debts + projects + trigger → window 10–15 unit + backlog + diff kèm lý do); validate id tồn tại/`active`, đúng tiên quyết, window 10–15 (thiếu unit thì lấp từ backlog hoặc báo); snapshot onboarding; `GET /roadmap` đọc snapshot mới nhất (Roadmap UI ở M8 chuyển sang dùng snapshot).
- **Hoàn tất khi:** không có id lạ; window ≤ 15; đúng tiên quyết; mục mới ngoài catalog không tự chèn vào catalog.

### [ ] M24 — Tái lập roadmap + diff + banner

- **Mục tiêu:** roadmap cập nhật theo mốc, mọi thay đổi có lý do.
- **Kết quả chính:** trigger `module_end` / `evidence_change` / `manual`; `POST /roadmap/replan`; diff added/removed/moved + lý do; `roadmap_snapshots.acknowledged_at`; banner Today "Roadmap vừa thay đổi — xem diff" + `POST /roadmap/ack`; UI xem diff.
- **Hoàn tất khi:** diff xem được kèm lý do; banner tắt sau khi xem; giữa các mốc không tự đổi thứ tự.

### [ ] M25 — Đề xuất unit mới (`unit_proposals`)

- **Mục tiêu:** AI có thể đề xuất mục mới nhưng người dùng quyết định.
- **Kết quả chính:** model `unit_proposals`; pipeline roadmap trả mục mới ngoài catalog ≤ 3/lần kèm lý do → `pending`; `POST /unit-proposals/{id}/decide`; duyệt → unit `active`; từ chối → `rejected`; card duyệt proposal (lý do, ảnh hưởng, Duyệt / Từ chối).
- **Hoàn tất khi:** duyệt proposal → unit thành `active`; từ chối → `rejected`; không quá 3 proposal mỗi lần tái lập.

### [ ] M26 — Bản đồ bằng chứng đầy đủ

- **Mục tiêu:** nhìn tiến bộ theo bằng chứng, không theo thời gian.
- **Kết quả chính:** `GET /evidence-map`; lưới unit theo module × 3 bậc, lọc theo module; dùng component từ M22; liên kết sang trang chi tiết unit.
- **Hoàn tất khi:** đọc được tiến bộ theo bằng chứng, không theo thời gian; lọc module đúng; **nghiệm thu Phase 3:** onboarding → roadmap đầu tiên → Today chạy trọn trên DB sạch; proposal duyệt/từ chối đúng.

## Phase 4 — Cửa ải project

### [ ] M27 — Project model + danh sách + mở khoá

- **Mục tiêu:** có nơi theo dõi các cổng project theo module.
- **Kết quả chính:** model `projects` + migration; trạng thái `locked/open/in_progress/submitted/awaiting_interview/needs_work/passed`; mở khoá khi mọi `prereq_unit_ids` có `current_level ≥ 1`; API `GET /projects`, `GET /projects/{id}`; tab Projects hiển thị danh sách + trạng thái khoá/mở.
- **Hoàn tất khi:** project khoá/mở đúng quy tắc; trạng thái hiển thị đúng.

### [ ] M28 — Đề bài + seed 1 project module đầu

- **Mục tiêu:** có một cổng project thật để làm thử đầu–cuối.
- **Kết quả chính:** brief JSON (mục tiêu, yêu cầu mở/trade-off, ràng buộc, tiêu chí đánh giá), `linked_unit_ids`, `prereq_unit_ids`; loader seed project idempotent; trang project hiển thị đầy đủ brief.
- **Hoàn tất khi:** seed idempotent; brief hiện đầy đủ trên trang project.

### [ ] M29 — Nộp bài

- **Mục tiêu:** người dùng nộp được repo + ref để AI review.
- **Kết quả chính:** `POST /projects/{id}/submit` nhận `repo_url` + `ref` + ghi chú; validate URL; trạng thái `submitted`; nộp lại được; form nộp bài trên trang project.
- **Hoàn tất khi:** URL sai bị chặn với thông báo rõ; nộp lại được; ghi chú lưu đúng.

### [ ] M30 — AI review sản phẩm

- **Mục tiêu:** AI đọc sản phẩm và chấm theo rubric trước khi vấn đáp.
- **Kết quả chính:** clone shallow repo vào `.tmp-repos/<project_id>` (git + token nếu có), đọc file chính (giới hạn kích thước/số file), pipeline `project_review` → báo cáo rubric (đúng, test, kiến trúc, xử lý biên, bảo mật) + câu hỏi vấn đáp gắn code; **xoá thư mục sau khi xong**; không thực thi code project; `POST /projects/{id}/review`; UI báo cáo.
- **Hoàn tất khi:** repo không còn sót sau review (kể cả khi lỗi); lỗi clone → thông báo rõ; không thực thi code project.

### [ ] M31 — Vấn đáp chat

- **Mục tiêu:** kiểm tra người dùng thật sự hiểu code của mình.
- **Kết quả chính:** model `project_interviews`; `POST /projects/{id}/interview/start` (3–5 câu), `.../answer`, `.../finish`; pipeline `interview` → verdict `passed`/`needs_work` + weak_points + `level_awards`; hỗ trợ trạng thái `awaiting_interview`; UI chat vấn đáp; `needs_work` chỉ rõ chỗ yếu, không bắt làm lại cả project.
- **Hoàn tất khi:** `passed`/`needs_work` đúng quy tắc; `needs_work` chỉ rõ chỗ yếu; transcript được lưu.

### [ ] M32 — Cập nhật evidence + danh sách project CV

- **Mục tiêu:** chỉ project đạt sau vấn đáp mới tính năng lực và vào CV.
- **Kết quả chính:** `passed` mới ghi evidence Tái tạo/Chẩn đoán cho `linked_unit_ids`; `needs_work` không ghi evidence; project `passed` xuất hiện trong danh sách CV (`GET /projects/cv`); evidence hiện trên Roadmap/Evidence map.
- **Hoàn tất khi:** project `passed` xuất hiện trong danh sách CV; evidence hiện trên Roadmap/Evidence map; project chưa vấn đáp không có trong CV; **nghiệm thu Phase 4:** đi trọn nộp → review → vấn đáp → evidence/CV trên DB sạch với AI giả lập.

## Phase 5 — Hoàn thiện

### [ ] M33 — Settings + xuất dữ liệu

- **Mục tiêu:** xem và mang dữ liệu cá nhân đi được mà không lộ secret.
- **Kết quả chính:** `GET /settings`, `GET /export` (JSON đủ dữ liệu người dùng, không gồm secret); UI Settings: hồ sơ, GitHub repo đã chọn, catalog/proposals, nút xuất dữ liệu.
- **Hoàn tất khi:** export đủ dữ liệu người dùng, không có secret; nhập lại ở tương lai không chặn MVP.

### [ ] M34 — Xử lý lỗi toàn cục

- **Mục tiêu:** app không mất dữ liệu và báo lỗi rõ khi AI/mạng/env có vấn đề.
- **Kết quả chính:** rà toàn bộ màn gọi AI: AI fail / JSON sai / thiếu env / mất mạng → thông báo rõ, thử lại, không mất nháp, không ghi trạng thái rác; lỗi cấu hình `.env` có code riêng + chỉ đúng biến thiếu.
- **Hoàn tất khi:** rút dây mạng giữa phiên không mất bản nháp; thiếu env báo đúng biến; không có trạng thái rác trong DB sau lỗi.

### [ ] M35 — End-to-end test

- **Mục tiêu:** chứng minh luồng chính chạy trọn vẹn, lặp lại được.
- **Kết quả chính:** test E2E với LLM giả lập xác định: onboarding → unit → detour → project + vấn đáp → roadmap diff; chạy trên DB thật sạch.
- **Hoàn tất khi:** đi hết luồng trên DB thật sạch, test pass ổn định.

### [ ] M36 — README hoàn chỉnh + nghiệm thu MVP

- **Mục tiêu:** người mới tự chạy được và dùng hằng ngày.
- **Kết quả chính:** README đầy đủ: cài đặt (kể cả venv), `.env`, lệnh chạy, các màn hình, cách dùng hằng ngày; rà lại toàn bộ MVP.
- **Hoàn tất khi:** người mới làm theo README chạy được local; người dùng nghiệm thu MVP.

## Ngoài MVP (Phase 2)

Lịch ôn kiểm tra trễ / ôn ngắt quãng tự động; tự tìm video kèm timestamp; Oral Defense từng unit; mini-project nhiều file; giao diện mobile; đa người dùng; thống kê/biểu đồ nâng cao; nâng cấp PostgreSQL.
