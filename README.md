# DevPath

Web app cá nhân dùng AI để quản lý và cá nhân hóa hành trình học **Fullstack Developer**: biết mình thực sự đang ở đâu, hôm nay nên học gì, kiểm tra bằng bài tập nhẹ và project thật có vấn đáp — đo tiến bộ bằng bằng chứng, không bằng thời gian.

> **Trạng thái:** M0 — Nền móng & scaffold repo ✅ đã nghiệm thu. M1 — Catalog unit & seed ✅ đã nghiệm thu (bảng `units` + migration, seed 15 unit Python, API `/api/units` + `/api/units/{id}`). M2 — Bằng chứng & trạng thái unit ✅ đã nghiệm thu (4 bảng `attempts`, `unit_evidence`, `session_drafts`, `debts` + migration, service ghi bằng chứng append-only và suy diễn trạng thái unit; API đọc unit trả thêm `current_level`, `last_observed_at`, `learning_status`). M3 — UI shell desktop ✅ đã nghiệm thu (token CSS theo `design.md` + font Inter tự host, header pill 3 tab + Settings, router 8 route với trang rỗng/404, bộ component `Card`/`Button`/`EmptyState`/`LoadingState`/`ErrorState`, highlight bút dạ ở Today, Settings một card với phần "Kết nối backend" + chấm `--ok`, test frontend Vitest + Testing Library). M4 — Session khung + Probe + Learn tĩnh + lưu nháp ✅ đã nghiệm thu (nội dung tĩnh `probe`/`learn` cho 15 unit seed trả kèm `GET /api/units/{id}`, API `GET/PUT /api/sessions/{unit_id}/draft` validate chặt, UI Session một cột ≤720px với stepper 4 bước `Probe · Learn · Prove · Commit`, Probe + Learn + ghi chú, autosave nháp 500ms/blur/chuyển bước, khôi phục khi F5; Prove/Commit là placeholder chờ M5/M6). M5 — AI client + Prove text sinh đề & chấm rubric ⏳ chờ nghiệm thu (LLM client OpenAI-compatible `complete_json` retry 1 lần, pipeline `prove_tasks` + `grading`, API `GET /prove`, `POST /prove/start`, `PUT /prove/{id}/answers`, `POST /prove/submit`, UI Prove nhập text + autosave + kết quả từng tiêu chí/căn cứ/ý thiếu/gợi ý blocker; chưa ghi `unit_evidence`/`debts`/`detours`).
> Tiến độ sống luôn nằm ở [`docs/current-state.md`](docs/current-state.md).

## Đích & phạm vi MVP

- **Đích 6–12 tháng:** Python/FastAPI + PostgreSQL/SQLAlchemy/Alembic + Auth + JS/TypeScript + React + Docker/CI-CD/deploy; DSA theo mốc NeetCode.
- **Có trong MVP:** onboarding (GitHub + chẩn đoán) → Today → Session 4 bước (Probe → Learn → Prove → Commit) → nợ kiến thức & detour → roadmap AI tự sinh có cửa sổ → cửa ải project + vấn đáp → Settings/xuất dữ liệu.
- **Không làm ở MVP:** giao diện mobile, đa người dùng, lịch ôn/timer, tự tìm video kèm timestamp, dịch nguyên văn tài liệu, 10 dạng bài.

## Tài liệu

| File | Nội dung |
| --- | --- |
| [`docs/overview.md`](docs/overview.md) | Bức tranh dự án, quy ước bất biến, kiến trúc tóm tắt, bản đồ tài liệu |
| [`docs/current-state.md`](docs/current-state.md) | Tiến độ sống: đang ở đâu, xong gì, việc kế tiếp |
| [`docs/plan.md`](docs/plan.md) | Milestone tổng M0–M36 theo chặng nhỏ: mục tiêu, kết quả chính, điều kiện hoàn tất |
| [`docs/spec/`](docs/spec/) | Việc chi tiết theo từng milestone (`Mx.md`); sinh khi bắt đầu milestone, người dùng duyệt trước khi code |
| [`docs/system-design.md`](docs/system-design.md) | Kiến trúc, tech stack, data model, pipeline AI, API, bảo mật |
| [`docs/product-spec.md`](docs/product-spec.md) | Đặc tả sản phẩm MVP đầy đủ đã chốt |
| [`docs/ui_design/design.md`](docs/ui_design/design.md) | Nguồn chuẩn giao diện: token CSS, component chuẩn, highlight/doodle, chuyển động, mục cấm, checklist 1280×800 |
| [`AGENTS.md`](AGENTS.md) | Luật làm việc cho agent (OpenCode tự nạp) |

## Kiến trúc tóm tắt

```text
React + TypeScript + Vite + Tailwind (desktop SPA)
              │  /api
              ▼
FastAPI (Python) ── SQLite + SQLAlchemy + Alembic
   │        │
   │        ├── LLM API (OpenAI-compatible, cấu hình qua .env)
   │        └── GitHub REST API + tìm nguồn tài liệu (token/API key trong .env)
   ▼
frontend/dist được serve bởi chính FastAPI khi chạy local
```

Hai thứ **không bao giờ** nằm trong repo hay database: `.env` và mọi token/khoá API. Xem chi tiết ở [`docs/system-design.md`](docs/system-design.md).

## Chạy local

Yêu cầu: Python ≥ 3.12, Node.js + npm. Không cần `.env` hay secret để chạy app và học Probe/Learn (M0–M4); riêng bước **Prove (M5)** cần cấu hình LLM trong `.env` (xem mục 6). Không bao giờ dán giá trị khoá vào chat hay commit `.env`.

### 1. Cài dependency backend (một lần)

Từ root repo (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e "backend[dev]"
```

### 2. Tạo DB local + chạy backend

```powershell
cd backend
alembic upgrade head
python -m app.services.seed
uvicorn app.main:app --reload --port 8000
```

Backend bind `127.0.0.1:8000`; kiểm tra `http://127.0.0.1:8000/api/health` → `{"status":"ok"}`. DB local nằm ở `backend/data/devpath.db` (đã gitignore).

**Seed catalog unit (M1 + M4):** lệnh `python -m app.services.seed` (chạy trong `backend/`) nạp 15 unit module `python-foundations` từ `backend/seeds/catalog_units.json`; nội dung tĩnh Probe + Learn của từng unit nằm trong `backend/seeds/session_content.json` (backend validate cấu trúc khi đọc). Chạy lại an toàn: thêm unit mới, cập nhật unit `origin=seed` theo `id`, không xoá unit khác; lỗi dữ liệu → rollback toàn bộ. Không tự seed khi khởi động app.

**Ví dụ kiểm tra API:**

```powershell
# Danh sách unit (có thể lọc ?module=python-foundations)
Invoke-RestMethod http://127.0.0.1:8000/api/units | ConvertTo-Json -Depth 5

# Chi tiết unit + prereqs + trạng thái suy diễn (current_level, last_observed_at, learning_status) + probe/learn
Invoke-RestMethod http://127.0.0.1:8000/api/units/py-functions | ConvertTo-Json -Depth 5

# Unit không tồn tại → HTTP 404, body {"error":{"code":"unit_not_found","message":"..."}}
Invoke-RestMethod http://127.0.0.1:8000/api/units/khong-co

# Nháp Session: GET mặc định không tạo dòng; PUT lưu toàn bộ state 5 field (last-write-wins)
Invoke-RestMethod http://127.0.0.1:8000/api/sessions/py-setup/draft | ConvertTo-Json -Depth 5
$body = @{
  stage = "probe"; probe_answer = "venv tách môi trường"; learn_note = ""
  probe_done = $false; learn_done = $false
} | ConvertTo-Json
Invoke-RestMethod -Method Put -Uri http://127.0.0.1:8000/api/sessions/py-setup/draft `
  -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 5
```

### 3. Chạy frontend ở chế độ dev

Mở terminal khác, từ root repo:

```powershell
cd frontend
npm install
npm run dev
```

Mở `http://localhost:5173`; Vite proxy `/api` sang backend `http://127.0.0.1:8000`.

### 4. Build frontend + chạy 1 tiến trình

Tắt backend ở bước 2 (nếu đang chạy) trước khi chạy bước này:

```powershell
cd frontend
npm run build
cd ..\backend
uvicorn app.main:app --port 8000
```

Mở `http://127.0.0.1:8000`: FastAPI phục vụ cả app đã build (`frontend/dist`) lẫn API. Các route client như `/roadmap`, `/settings`, `/session/py-functions` được fallback về `index.html`; `/api/*` không khớp vẫn trả 404 JSON.

### 5. Kiểm tra frontend (M3–M5)

```powershell
cd frontend
npm test        # Vitest + Testing Library + jsdom, chạy một lần (không watch)
npm run lint    # oxlint
npm run build   # tsc -b + vite build
```

Backend test:

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest -q
```

**Kiểm chứng M5 không cần gọi LLM thật:** backend có dependency `get_ai_settings` (override bằng `app.dependency_overrides` trong pytest) và đọc cấu hình LLM từ biến môi trường (ưu tiên hơn `.env`). Có thể trỏ `LLM_BASE_URL` sang một HTTP stub local tương thích OpenAI (`POST /v1/chat/completions`) kèm `DATABASE_URL` trỏ SQLite tạm để chạy thử UI/API mà không dùng khoá thật; xoá DB tạm + stub sau khi kiểm chứng.

**UI shell desktop (M3):** giao diện theo [`docs/ui_design/design.md`](docs/ui_design/design.md) — nền sáng, header trắng nổi dạng pill với 3 tab `Today · Roadmap · Projects` + `Settings` (tab đang mở là pill xanh `--blue` chữ trắng, `aria-current="page"`), 8 route (`/`, `/onboarding`, `/session/:unitId`, `/roadmap`, `/roadmap/units/:unitId`, `/projects`, `/projects/:projectId`, `/settings`) + trang 404, font Inter Variable tự host (không gọi CDN), highlight bút dạ chỉ ở tiêu đề Today, doodle chỉ ở trang rỗng/404. Trang Settings là một card 2 phần, phần "Kết nối backend" gọi `GET /api/health` với đủ trạng thái đang kiểm tra / lỗi + "Thử lại" / "Backend OK" (chấm `--ok`). Xem ở cửa sổ rộng ≥ 1024px (khuyến nghị 1280×800).

**Session học (M4):** mở `http://127.0.0.1:8000/session/py-setup` (hoặc unit seed khác như `/session/py-functions`) ở cửa sổ 1280×800. Màn Session một cột ≤ 720px, không doodle/highlight, có stepper `Probe · Learn · Prove · Commit`; nhập câu trả lời Probe → chờ "Đã lưu" (hoặc rời ô) → F5 vẫn còn nguyên câu trả lời và đúng bước; sang Learn xem `why`/`key_points`/`self_questions`, nhập ghi chú → F5 vẫn còn; bấm "Đã học xong" → sang Prove; quay lại Learn/Probe vẫn giữ dữ liệu. Unit lạ `/session/khong-co` báo "Không tìm thấy unit" + nút về Today. Commit vẫn là placeholder (M6).

### 6. Cấu hình LLM cho Prove (M5)

Chép `.env.example` thành `.env` ở thư mục gốc repo rồi tự điền (chỉ cần **tên biến**, giá trị do bạn giữ kín):

- `LLM_BASE_URL` — endpoint tương thích OpenAI, dạng `https://<provider>/v1` (bắt đầu bằng `http://` hoặc `https://`).
- `LLM_API_KEY` — khoá API của bạn.
- `LLM_MODEL` — tên model dùng để sinh đề/chấm bài.
- (tuỳ chọn) `LLM_SMALL_MODEL` — model phụ cho việc nhẹ (chưa dùng ở M5).

Thiếu biến bắt buộc → app vẫn chạy; bước Prove báo rõ tên biến còn thiếu kèm hướng dẫn thêm vào `.env` (không lộ giá trị). Backend đọc `.env` qua `pydantic-settings`; cũng có thể truyền biến môi trường có giá trị trực tiếp khi chạy (ưu tiên hơn `.env`), ví dụ để dùng stub local khi kiểm thử; muốn thử kịch bản thiếu cấu hình thì tạm xoá hoặc để trống biến trong `.env` rồi khởi động lại backend:

```powershell
$env:LLM_BASE_URL = "http://127.0.0.1:9011/v1"; $env:LLM_API_KEY = "stub-key"; $env:LLM_MODEL = "stub-model"
```

### 7. Dùng bước Prove (M5)

1. Vào `/session/py-setup` → đi qua Probe → Learn ("Đã học xong") → bước Prove.
2. Bấm **Bắt đầu Prove** → AI sinh 1–3 task text kèm tiêu chí theo bậc; làm bài trong từng ô trả lời.
3. Gõ câu trả lời → tự lưu bài làm dở (500ms sau khi ngừng gõ hoặc khi rời ô) → F5 vẫn còn nguyên đề + câu trả lời.
4. **Nộp bài** → AI chấm từng tiêu chí; server kiểm tra trích dẫn căn cứ có thật trong đúng bài làm (sai → chấm lại 1 lần), tiêu chí vẫn lỗi → `Chưa xác minh được` và không tính bậc. Kết quả hiện bậc đạt được / bậc đích, từng tiêu chí + căn cứ, ý còn thiếu, gợi ý blocker (chỉ gợi ý). Bấm **Làm lại Prove** để sinh đề mới (tăng `attempt_no`).
5. Lỗi cấu hình thiếu biến `.env` → thông báo nêu tên biến + hướng dẫn, không tạo attempt; lỗi AI/mạng/JSON hỏng sau retry → báo lỗi + **Thử lại**, câu trả lời được giữ nguyên.
6. **Lưu ý M5:** kết quả Prove chỉ lưu trong `attempts` (`in_progress`/`graded`); M5 **không ghi** `unit_evidence`, `debts`, `detours` và không đóng nháp — Commit/ghi bằng chứng thuộc M6. Attempt có tiêu chí `unverifiable` vẫn `graded` kèm cờ chờ M6/M17 quyết cách tính trần thử.

Kiểm tra nhanh bằng API (sau khi đã cấu hình `.env` và khởi động backend):

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/sessions/py-setup/prove | ConvertTo-Json -Depth 8
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/sessions/py-setup/prove/start | ConvertTo-Json -Depth 8
```

Lỗi trả theo dạng `{"error":{"code":"...","message":"...","detail":...}}` với các mã Prove: `llm_not_configured` (503), `ai_error` (502), `attempt_not_found` (404), `attempt_not_in_progress` (409), `invalid_submission` (422).
