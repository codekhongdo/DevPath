# DevPath — System Design (đã chốt ở M0-F1)

Nguồn sự thật cho kiến trúc, tech stack, dữ liệu, API, pipeline AI. Muốn đổi gì ở đây → hỏi người dùng trước (theo `AGENTS.md`), rồi cập nhật file này.

## 1. Ràng buộc thiết kế

- Một người dùng, chạy local, **web desktop**; không đa người dùng, không auth, không mobile.
- Người dùng bận: mỗi màn hình ít quyết định; mọi trạng thái dài (AI) phải có loading/rỗng/lỗi rõ ràng và không làm mất bản nháp.
- Bí mật (API key, token) **chỉ** nằm trong `.env`; backend đọc, frontend không bao giờ thấy.
- Không timer, không đo thời gian học.
- LLM theo chuẩn OpenAI-compatible để đổi provider không sửa code.

## 2. Tech stack

| Tầng | Chọn | Lý do |
| --- | --- | --- |
| Frontend | React + TypeScript + Vite | SPA desktop nhanh, đơn giản; khớp đích học của người dùng |
| Routing / data | React Router + TanStack Query | Route rõ ràng; cache/loading/refetch gọn |
| CSS | Tailwind CSS | Nhanh, nhất quán, không phụ thuộc thư viện nặng |
| Font | `@fontsource-variable/inter` (tự host, Vite đóng gói vào `dist`) | Giao diện nhất quán, không gọi CDN/Google Fonts lúc chạy; fallback font hệ thống |
| Backend | Python 3.12+, FastAPI, Pydantic v2 | Async, schema rõ, dễ cho người dùng đọc/sửa |
| ORM / DB | SQLAlchemy 2 (sync) + **SQLite** file local + Alembic | Một người dùng, zero setup; vẫn giữ đường nâng cấp PostgreSQL |
| AI client | `httpx` gọi trực tiếp `POST {LLM_BASE_URL}/chat/completions` (OpenAI-compatible) | M5 chốt Q1: nhẹ, kiểm soát timeout/retry/JSON/Pydantic, dễ mock; đổi provider bằng `.env` |
| HTTP ra ngoài | `httpx` | GitHub REST API, kiểm tra link nguồn |
| Chạy local | `uv` (backend), `npm` (frontend), `uvicorn` | Đơn giản, phổ biến |
| Test | pytest (backend), Vitest (frontend) | Chuẩn; tester viết test tạm trong `.tmp-tests/` |

**Phục vụ:** dev — Vite `:5173` proxy `/api` → FastAPI `:8000`; chạy thật — `frontend/dist` được FastAPI mount tại `/`, mở `http://127.0.0.1:8000`.

**SQLite chứ không PostgreSQL ở MVP:** app là công cụ cá nhân local, SQLite tránh phải chạy service phụ. Toàn bộ truy cập qua SQLAlchemy/Alembic nên chuyển PostgreSQL sau chỉ là đổi URL + migration lại.

## 3. Cấu trúc repo

```text
backend/
  app/
    main.py            # FastAPI, mount static frontend/dist, CORS dev
    config.py          # pydantic-settings đọc .env (chỉ backend dùng)
    db.py              # engine + session SQLite
    models.py          # SQLAlchemy models
    schemas.py         # Pydantic request/response
    routers/           # profile, onboarding, github, diagnostics, today,
                       # sessions, units, roadmap, gaps, projects, chat, settings
    services/          # evidence, gaps, today, roadmap, sessions, projects, export
    ai/
      client.py        # complete_json / complete_text / stream_text + retry
      prompts/         # prompt template có version
      pipelines/       # hypotheses, diagnostic, material_pack, tasks, grading,
                       # roadmap, project_review, interview, warmup, detour
    integrations/
      github.py        # GitHub REST (token từ env)
      search.py        # SearchProvider + adapter
      repo_fetch.py    # clone shallow vào .tmp-repos cho project review
  alembic/             # migrations
  seeds/               # catalog unit seed + project seed (JSON)
                       # + session_content.json: nội dung tĩnh Probe/Learn (M4, read-only; M9 thay bằng material_packs)
  data/                # devpath.db (gitignored)
  tests/
  pyproject.toml
frontend/
  src/
    app/               # router, layout 3 tab + Settings
    pages/             # Onboarding, Today, Session, Roadmap, UnitDetail,
                       # Projects, ProjectDetail, Settings
    components/
    features/          # api hooks theo domain
    runner/            # test runner trình duyệt (Web Worker)
    lib/
  package.json
docs/  docs/spec/        # spec chi tiết theo milestone (Mx.md), duyệt trước khi code
.opencode/agents/  AGENTS.md  opencode.jsonc  README.md  .env.example
```

## 4. Cấu hình & bí mật

`backend/app/config.py` đọc `.env` (hoặc biến môi trường). Frontend chỉ gọi `/api`.

| Biến | Bắt buộc | Dùng cho |
| --- | --- | --- |
| `LLM_BASE_URL` | có | endpoint tương thích OpenAI |
| `LLM_API_KEY` | có | khoá LLM |
| `LLM_MODEL` | có | model chính (sinh đề, chấm, vấn đáp) |
| `LLM_SMALL_MODEL` | không | việc phụ (warm-up, tóm tắt) — thiếu thì dùng `LLM_MODEL` |
| `GITHUB_TOKEN` | không | đọc repo được chọn; thiếu → tắt tính năng GitHub, báo người dùng thêm vào `.env` |
| `SEARCH_API_KEY` | không | tìm nguồn tài liệu ngoài; thiếu → dùng nguồn chính thức đã biết + kiểm tra link |

- Không có giá trị mặc định bí mật trong code; thiếu biến bắt buộc → endpoint trả lỗi cấu hình rõ ràng, app vẫn chạy.
- Không lưu secret vào DB, không trả secret trong API/export/log.
- Server bind `127.0.0.1`; CORS dev chỉ `http://localhost:5173`.

## 5. Mô hình dữ liệu

| Bảng | Cột chính | Ghi chú |
| --- | --- | --- |
| `profile` | id=1, target_profile_json, self_report_json, onboarding_stage, onboarding_done_at | một dòng |
| `app_settings` | key PK, value_json | repo GitHub đã chọn, tuỳ chọn UI… **không có secret** |
| `units` | id (slug) PK, module, order_hint, title, summary, domain, target_level 1–3, prereq_ids JSON, origin (`seed`/`ai`), status (`active`/`proposed`/`rejected`), created_at | catalog có định danh ổn định |
| `unit_proposals` | id, unit_json, reason, status (`pending`/`approved`/`rejected`), roadmap_snapshot_id, created_at, decided_at | AI đề xuất mục mới (≤ 3/lần) |
| `material_packs` | id, unit_id FK, source_type (`doc`/`video`/`article`/`ai_taught`), source_url, source_title, source_lang, section, timestamps, why, brief_json (key_points, self_questions, glossary), url_checked_at, url_alive, status (`draft`/`verified`/`fallback`), created_at | cache gói học theo unit |
| `unit_evidence` | id, unit_id FK, level 1–3, observed_at, source (`diagnostic`/`prove`/`project_interview`), attempt_id, interview_id, rationale, criteria_json | append-only |
| `attempts` | id, unit_id FK, kind (`diagnostic`/`prove`/`warmup`/`detour_micro`), attempt_no, status (`in_progress`/`graded`/`abandoned`), tasks_json, answers_json, result_json, created_at, graded_at | một lượt làm bài. M5 (prove): `tasks_json` = `[{id, kind, prompt, criteria: [{id, level, statement}]}]` (mỗi bậc 1..`target_level` có ≥ 1 tiêu chí); `answers_json` = `{task_id: text}` (autosave bài làm dở); `result_json` khi `graded` = `{criteria: [{task_id, criterion_id, level, met, evidence_quote, note, status: "verified"\|"unverifiable"}], level_awarded, missing_points, suggested_blocker_unit_ids, unverifiable, model, prompt_version}`; khi `in_progress` lưu model + prompt_version của `prove_tasks` |
| `session_drafts` | unit_id PK, state_json, updated_at | bản nháp phiên học; không mất khi đóng. `state_json` (schema cố định M4): `{stage: probe\|learn\|prove\|commit, probe_answer, learn_note, probe_done, learn_done}` — PUT gửi toàn bộ state, last-write-wins; GET chưa có nháp trả mặc định + `updated_at: null`, không tạo dòng |
| `debts` | id, unit_id nullable, title, note, origin, status (`open`/`resolved`/`dismissed`), created_at, resolved_at | nợ kiến thức, không chặn |
| `detours` | id, unit_id (unit đang học), prereq_unit_id nullable, reason, depth_tier=1, micro_used, limit_override_by_user, status (`open`/`passed`/`abandoned`), created_at, closed_at | học bù có trần |
| `roadmap_snapshots` | id, trigger (`onboarding`/`module_end`/`evidence_change`/`manual`), window_json (unit id có thứ tự + lý do), backlog_json, diff_json (added/removed/moved/reasons), created_at, acknowledged_at | snapshot mới nhất là roadmap hiện tại |
| `projects` | id, module, kind (`mini`/`final`), title, order_hint, brief_json (goal, open_requirements, constraints, criteria), prereq_unit_ids JSON, linked_unit_ids JSON, status, repo_url, ref, submission_note, review_report_json, created_at, updated_at | trạng thái: `locked`/`open`/`in_progress`/`submitted`/`awaiting_interview`/`needs_work`/`passed` |
| `project_interviews` | id, project_id FK, status (`in_progress`/`passed`/`needs_work`/`abandoned`), questions_json, transcript_json, verdict_json, level_awards_json, created_at, finished_at | vấn đáp project |
| `github_hypotheses` | id, repo_full_name, statement, related_unit_ids JSON, status (`untested`/`confirmed`/`refuted`), created_at | từ quét repo |

### Quy tắc suy diễn (không lưu trùng)

- `current_level(unit)` = max `level` trong `unit_evidence` của unit, không có → 0. `last_observed_at` = max `observed_at`. **Không tụt bậc, không lịch kiểm tra lại.**
- Unit **đạt bậc đích** khi `current_level ≥ target_level`.
- **Đủ nền** cho một unit/project = mọi unit tiên quyết có `current_level ≥ 1` (bậc Giải thích).
- Trạng thái hiển thị của unit:
  - `placed_out` — đã vững từ chẩn đoán (evidence target từ `diagnostic`);
  - `evidenced` — `current_level ≥ 1` (chưa `placed_out`), kể cả khi đã đạt hoặc vượt `target_level` qua `prove`/`project_interview`;
  - `in_progress` — có nháp hoặc attempt đã chấm nhưng chưa đạt;
  - `debt` — có debt `open` và `current_level = 0`;
  - `proposed` — `units.status = proposed`;
  - `not_started` — còn lại.
- `attempt_no` của Prove = số attempt `prove` đã `graded` của unit + 1. Lần 1–2 bình thường; **từ lần 3** bắt buộc chọn cách đổi (tài liệu khác / cách học khác) trước khi sinh đề mới; đề phải sinh mới, không lặp đề cũ.
- Prove "đạt" = `level_awarded ≥ target_level`. Nếu chỉ đạt thấp hơn, evidence thấp hơn vẫn được ghi, nhưng attempt tính là chưa đạt và vẫn còn trong trần.
- Detour hợp lệ: `depth_tier = 1`, `micro_used ≤ 3`; khép khi unit tiên quyết đạt `current_level ≥ 1`. Muốn vượt → phải qua xác nhận người dùng (`limit_override_by_user = true`).
- `passed` cho project chỉ được set sau khi interview verdict `passed`; evidence bậc Tái tạo/Chẩn đoán ghi cho `linked_unit_ids`.

## 6. Pipeline AI

Tất cả chạy ở backend. Mỗi pipeline: prompt có version trong `backend/app/ai/prompts/`, gọi `complete_json` với Pydantic schema, validate, retry tối đa 1 lần khi output không hợp lệ; vẫn lỗi → trả lỗi rõ, **không ghi trạng thái rác**. Mỗi kết quả lưu kèm `model` + `prompt_version` trong JSON kết quả.

| Pipeline | Input | Output (đã validate) |
| --- | --- | --- |
| `hypotheses` | repo được chọn: manifest/README/cấu trúc file (GitHub API) + catalog | danh sách `{statement, related_unit_ids, status: untested}` |
| `diagnostic` | profile, tự khai, hypotheses, catalog | 5–8 task theo miền + 1–2 probe nhắm hypotheses; mỗi task có unit_id, kind, prompt, criteria, đáp án/căn cứ |
| `material_pack` | unit + catalog lân cận + kết quả search | nguồn (docs chính thức ưu tiên → video/bài kiểm chứng → nguồn Việt nếu đạt chuẩn; kiểm tra HTTP 200 + domain); `section`, timestamps chỉ khi xác minh được; brief tiếng Việt (why, 3–5 ý chính, câu hỏi tự trả lời, glossary); không có nguồn đạt chuẩn → `fallback` = dạy trực tiếp từ docs |
| `prove_tasks` | unit, target_level, material_pack, attempt_no, change_approach? | 1–3 task text (hiểu tác dụng/vấn đề, đọc hiểu code, đoạn ngắn 1–3 syntax trọng tâm) kèm criteria `{id, level, statement}`; mỗi bậc 1..`target_level` có ≥ 1 tiêu chí. M5 dùng brief Learn tĩnh của unit làm ngữ cảnh thay `material_pack` (tới M9) |
| `grading` | task + criteria + submission | từng tiêu chí `{met, evidence_quote\|line, note}`; `level_awarded` suy tất định phía server (M5: bậc cao nhất L mà mọi tiêu chí `level ≤ L` đều `met` + `verified`, không đủ bậc 1 → 0); `missing_points`, `suggested_blocker_unit_ids` (chỉ gợi ý, lọc còn unit active, không tự tạo detour) |
| `roadmap` | catalog + evidence hiện tại + debts + projects + trigger | window 10–15 unit id hợp lệ (đúng tiên quyết) + backlog + diff kèm lý do; mục mới ngoài catalog → `unit_proposals` ≤ 3 kèm lý do |
| `project_review` | brief project + rubric + file chính trong repo đã clone | báo cáo theo tiêu chí (đúng, test, kiến trúc, xử lý biên, bảo mật) + câu hỏi vấn đáp gắn code |
| `interview` | brief + repo + review report + transcript | lần lượt 3–5 câu hỏi (vì sao chọn, cách code chạy, đổi gì nếu…, chỉ vào chỗ trong code) → verdict `passed`/`needs_work` + weak_points + level_awards cho linked units |
| `warmup` | tên unit sắp học + prereq cũ | 1 câu hồi tưởng ngắn |
| `detour_tasks` | blocker unit/khái niệm + unit đang học | 2–3 micro-task ngắn, tối đa bậc Giải thích |
| `chat` | ngữ cảnh unit + material pack + câu hỏi | stream text giải thích; **không bao giờ tính evidence** |

**Chống AI tự xác nhận:** khi chấm, mỗi tiêu chí phải kèm trích dẫn/đoạn/dòng lấy từ bài làm; server kiểm tra trích dẫn có thật trong submission (chuẩn hoá khoảng trắng, kiểm trong câu trả lời của đúng task); không khớp → chấm lại 1 lần (tối đa 2 lượt gọi AI); sau lần 2 tiêu chí vẫn lỗi/thiếu trích dẫn → `unverifiable`, `met=false`, không tính vào bậc; attempt vẫn `graded` kèm cờ `unverifiable`; không ghi bậc nếu không có tiêu chí đạt rõ. **Ghi chú M6/M17 (chưa chốt):** attempt bị `unverifiable` có tính vào trần 3 lần thử hay không sẽ quyết định ở M6/M17. Bằng chứng chỉ đến từ đây, không từ `chat`.

Client AI (M5): `backend/app/ai/client.py` `complete_json` gọi `POST {LLM_BASE_URL}/chat/completions` bằng `httpx`, timeout rõ ràng, retry tối đa 1 lần; thiếu env → `503 llm_not_configured` (nêu tên biến, không lộ giá trị); lỗi/timeout/JSON hỏng/sai schema sau retry → `502 ai_error`. Cấu hình AI truyền qua dependency `get_ai_settings` trong router Prove (override được khi test) và đọc từ biến môi trường/`.env`; có thể trỏ `LLM_BASE_URL` sang stub local để kiểm chứng không cần khoá thật.

## 7. Luồng nghiệp vụ chính

### Today (`GET /api/today`)

Thứ tự ưu tiên cố định, không AI tự chọn:

1. Detour đang mở → thẻ chính "tiếp tục học bù".
2. Unit kế tiếp trong window chưa đạt target và đủ nền → thẻ chính; nếu có prereq evidence cũ (bất kỳ) → kèm thẻ warm-up (1 câu, ≤ 2 phút).
3. Project gate đang `open` (đủ nền) → thẻ chính.
- Danh sách phụ: nợ kiến thức `open`, project `awaiting_interview`, banner diff nếu `roadmap_snapshots.acknowledged_at` null.
- Không timer, không thống kê thời gian.

### Session (`Probe → Learn → Prove → Commit`)

- `session_drafts` lưu tiến độ: stage, câu trả lời Probe, ghi chú Learn, bài làm dở; mở lại làm tiếp.
- Probe: 1 câu kích hoạt, không tính evidence.
- Learn: hiện `material_packs` verified/fallback + ô ghi chú + panel "Hỏi AI"; nút "Đã học xong" (không theo dõi thời gian).
- M4/M5 (tạm thời, tới khi M9 có `material_packs`): Probe/Learn lấy nội dung tĩnh từ `backend/seeds/session_content.json` qua `probe` + `learn` trong `GET /api/units/{unit_id}`; Prove đã chạy thật từ M5; Commit vẫn là placeholder (M6).
- Prove (M5 text): `GET /sessions/{unit_id}/prove` trả attempt `in_progress` hiện có hoặc attempt `graded` gần nhất (tasks + answers + result, không gọi AI); `POST prove/start` sinh task (nếu đang có `in_progress` thì trả lại attempt đó không gọi AI; `attempt_no = số attempt prove đã graded + 1`; kiểm tra trần thử & buộc đổi cách nếu `attempt_no ≥ 3` thuộc M6/M17); `PUT /sessions/{unit_id}/prove/{attempt_id}/answers` autosave câu trả lời vào `attempts.answers_json`; `POST prove/submit` chấm, kiểm trích dẫn + chấm lại 1 lần, trả kết quả từng tiêu chí + căn cứ, `level_awarded`, `missing_points`, gợi ý blocker; trả lời thiếu → chỉ rõ ý thiếu. M5 không ghi `unit_evidence` và không Commit (M6).
- Commit: ghi `unit_evidence` (nếu đủ điều kiện), ghi nợ mới (nếu có), đóng nháp; chuyển việc kế tiếp.

### Test runner trình duyệt (bài code)

- `frontend/src/runner/`: `runTests({language, code, tests, timeoutMs}) → {results}`.
- JS: Web Worker, harness assert tối giản, timeout.
- Python: Pyodide trong Web Worker, nạp lazy, timeout.
- Không network, chỉ chạy code của chính người dùng; bài cần môi trường thật (FastAPI/DB) → người dùng chạy local, dán output làm bằng chứng; AI đối chiếu.

### Warm-up hồi tưởng

- Khi bắt đầu phiên unit U: tìm unit tiên quyết (trực tiếp/gián tiếp) có evidence, chọn cái có `last_observed_at` cũ nhất → sinh 1 câu (`attempts.kind = warmup`), không tính evidence, không chặn.
- Trả lời sai/không được → gợi ý tạo debt cho prereq (người dùng chọn).

### Nợ & detour

- AI chỉ **gợi ý** blocker; không tự tạo detour.
- Hộp thoại: "Học bổ sung (≤ 3 micro-task)" → tạo `detours` + `detour_micro` attempts; hoặc "Ghi nợ, tiếp tục" → `debts`.
- Detour đạt bậc 1 → ghi evidence cho prereq (source `prove`), đóng detour, quay lại unit đang học. Vượt 1 tầng hoặc > 3 micro-task → hộp thoại xác nhận người dùng trước.
- Debt chỉ hiển thị; không chặn, không tự lên lịch.

### Roadmap

- Sinh bởi pipeline `roadmap`; lưu snapshot; validate: id tồn tại/`active`, đúng tiên quyết, window 10–15 (thiếu unit thì lấp từ backlog hoặc báo), proposal ≤ 3.
- Tái lập theo mốc: onboarding, kết thúc module, thay đổi lớn về evidence, hoặc người dùng bấm tái lập. Giữa các mốc không tự đổi thứ tự.
- UI Roadmap: cửa sổ + backlog, trạng thái unit, trang chi tiết unit, diff kèm lý do, thẻ duyệt proposal, lưới bằng chứng module × 3 bậc.

### Project gate & vấn đáp

- Mở khi mọi `prereq_unit_ids` của project có `current_level ≥ 1`.
- Nộp: `repo_url` + `ref` (nhánh/commit) + ghi chú; validate URL.
- Review: clone shallow repo vào `.tmp-repos/<project_id>` (git + token nếu có), đọc file chính (giới hạn kích thước/số file), gọi `project_review`, **xoá thư mục sau khi xong**. Không thực thi code project ở MVP.
- Vấn đáp: chat 3–5 câu, lưu transcript; verdict từ pipeline `interview` → `passed` (ghi evidence Tái tạo/Chẩn đoán cho `linked_unit_ids`, project vào danh sách CV) hoặc `needs_work` (chỉ chỗ yếu, bổ sung đúng chỗ). Có thể để trạng thái `awaiting_interview` làm sau.

### Onboarding

1. Xác nhận đích/stack → `profile.target_profile_json`.
2. Tự khai → `profile.self_report_json` (nhãn giả thuyết).
3. Chọn repo GitHub (cần `GITHUB_TOKEN`) → `github_hypotheses` (giả thuyết).
4. Chẩn đoán 5–8 bài + 1–2 probe → attempt `diagnostic` → evidence + bản đồ bằng chứng.
5. Sinh roadmap đầu tiên → Today.

## 8. API surface (REST, prefix `/api`)

| Nhóm | Endpoint |
| --- | --- |
| Chung | `GET /health` |
| Profile / onboarding | `GET/PUT /profile`, `GET /onboarding`, `POST /onboarding/complete` |
| GitHub | `GET /github/status` (chỉ có/thiếu token), `GET /github/repos`, `PUT /settings/github-repos`, `POST /github/scan` |
| Chẩn đoán | `POST /diagnostics/start`, `POST /diagnostics/{attempt_id}/submit`, `POST /diagnostics/finish`, `GET /diagnostics/latest` |
| Today | `GET /today` |
| Unit / Session | `GET /units` (lọc `?module=`, giữ gọn không kèm nội dung Session), `GET /units/{unit_id}` (kèm `prereqs` + M4 additive `probe`, `learn` tĩnh); cả hai trả thêm 3 trường read-only suy diễn `current_level`, `last_observed_at`, `learning_status` (6 giá trị: `placed_out`/`evidenced`/`in_progress`/`debt`/`proposed`/`not_started`; không có endpoint ghi evidence ở M2), `GET/PUT /sessions/{unit_id}/draft` (M4: state 5 field strict, 422 `invalid_draft`, 404 `unit_not_found`), `POST /sessions/{unit_id}/probe`, `POST /sessions/{unit_id}/learn`, `POST /units/{unit_id}/material/regenerate`, `GET /sessions/{unit_id}/prove` (M5: attempt hiện tại `in_progress` hoặc `graded` gần nhất, hoặc `null`), `POST /sessions/{unit_id}/prove/start` (M5: resume `in_progress` không gọi AI; nếu không thì tạo mới), `PUT /sessions/{unit_id}/prove/{attempt_id}/answers` (M5: autosave `{answers: {task_id: text}}`), `POST /sessions/{unit_id}/prove/submit` (M5: `{attempt_id, answers}`, lỗi `unit_not_found` 404, `llm_not_configured` 503, `ai_error` 502, `attempt_not_found` 404, `attempt_not_in_progress` 409, `invalid_submission` 422), `POST /sessions/{unit_id}/commit` |
| Chat | `POST /chat` (SSE) |
| Warm-up | `POST /warmups/{unit_id}/answer` |
| Nợ / detour | `GET/POST /debts`, `PATCH /debts/{id}`, `POST /detours`, `POST /detours/{id}/submit` |
| Roadmap | `GET /roadmap`, `POST /roadmap/replan`, `POST /roadmap/ack`, `POST /unit-proposals/{id}/decide`, `GET /evidence-map` |
| Projects | `GET /projects`, `GET /projects/{id}`, `POST /projects/{id}/submit`, `POST /projects/{id}/review`, `POST /projects/{id}/interview/start`, `POST /projects/{id}/interview/{interview_id}/answer`, `POST /projects/{id}/interview/{interview_id}/finish`, `GET /projects/cv` |
| Settings | `GET /settings`, `GET /export` (JSON, không gồm secret) |

Quy ước: lỗi trả `{error: {code, message, detail?}}` kèm HTTP status phù hợp; lỗi cấu hình `.env` có code riêng để UI chỉ dẫn người dùng.

## 9. Frontend

- **Phong cách thị giác & component:** theo `docs/ui_design/design.md` (nguồn chuẩn duy nhất): token CSS (màu, font Inter tự host + fallback hệ thống, `--ok`, spacing, radius, shadow), header pill + 3 tab, Card, EmptyState/LoadingState/ErrorState, nút pill, highlight bút dạ tối đa 1 chỗ/màn hình, doodle chỉ ở trạng thái rỗng/404, chuyển động tối thiểu, danh sách mục cấm và checklist 1280×800 trước khi báo xong. Không thêm thư viện UI/icon hay asset mới khi chưa được duyệt.
- Route: `/onboarding`, `/` (Today), `/session/:unitId`, `/roadmap`, `/roadmap/units/:unitId`, `/projects`, `/projects/:projectId`, `/settings`.
- Layout: 3 tab `Today · Roadmap · Projects` + Settings ở góc; một cột nội dung thoải mái; desktop (tối ưu ≥ 1024px, không làm layout mobile riêng).
- Ngôn ngữ UI tiếng Việt, giữ thuật ngữ kỹ thuật tiếng Anh; tối giản kiểu tài liệu + thẻ, chữ là chính.
- Trạng thái bắt buộc cho mọi màn gọi AI: loading có mô tả bước, rỗng, lỗi + thử lại; không mất nháp.
- Session một trang, thanh tiến độ 4 bước; editor code + ô text; kết quả chấm hiện từng tiêu chí + căn cứ. M4: một cột chữ ≤ 720px, không doodle/highlight, autosave nháp debounce 500ms + blur + chuyển bước, trạng thái "Đang lưu…/Đã lưu/lỗi + Thử lại", giữ dữ liệu khi F5/đóng-mở lại. M5 (Prove): nút "Bắt đầu Prove" khi chưa có attempt; tự khôi phục attempt `in_progress` (đề + bài làm dở); hiện lại kết quả + "Làm lại Prove" khi đã `graded`; task text + tiêu chí công khai + textarea riêng từng task + autosave answers; màn kết quả gồm bậc đạt được/bậc đích, từng tiêu chí (đạt/không đạt, nhãn `unverifiable`, trích dẫn căn cứ, ghi chú), ý thiếu, gợi ý blocker; lỗi thiếu `.env` nêu tên biến cần thêm; ghi rõ M5 chưa ghi bằng chứng.

## 10. Bảo mật & riêng tư

- Chỉ bind localhost; dữ liệu ở `backend/data/devpath.db` + `.env`; export JSON theo yêu cầu.
- Không log/prompt nào chứa secret; không gửi `.env` đi đâu.
- GitHub chỉ đọc repo người dùng chọn; token từ env.
- Repo clone để review nằm trong `.tmp-repos/` (gitignored) và bị xoá sau review.
- Link nguồn phải kiểm tra HTTP trước khi đưa vào gói; không đưa link chết.
- Test runner chạy trong Web Worker, không network, có timeout.

## 11. Xử lý lỗi

- LLM: timeout, lỗi mạng, JSON sai → retry 1 lần; vẫn lỗi → trả lỗi rõ, không lưu trạng thái dở (attempt chỉ `graded` khi có kết quả hợp lệ).
- Thiếu cấu hình `.env` → thông báo đúng biến còn thiếu + cách thêm (không bảo dán secret vào chat).
- Mất mạng khi Learn/GitHub → báo + thử lại; ghi chú/nháp đã lưu cục bộ phía server.

## 12. Giả định mở / để sau

- Model cụ thể & chi phí (người dùng tự cấu hình `.env`).
- Provider search ngoài (adapter `SEARCH_API_KEY`); mặc định dùng nguồn chính thức đã biết + HTTP verify.
- Nâng cấp PostgreSQL, streaming chạy test nâng cao, mobile, đa người dùng — ngoài MVP.
- Catalog đầy đủ & seed project: nội dung soạn dần ở M1/M3/M4 (bắt đầu bằng module đầu tiên).
