# DevPath

Web app cá nhân dùng AI để quản lý và cá nhân hóa hành trình học **Fullstack Developer**: biết mình thực sự đang ở đâu, hôm nay nên học gì, kiểm tra bằng bài tập nhẹ và project thật có vấn đáp — đo tiến bộ bằng bằng chứng, không bằng thời gian.

> **Trạng thái:** M0 — Nền móng & scaffold repo. Backend skeleton + Alembic + frontend scaffold đã chạy local; chờ nghiệm thu M0.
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

Yêu cầu: Python ≥ 3.12, Node.js + npm. Không cần `.env` hay secret để chạy skeleton M0.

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
uvicorn app.main:app --reload --port 8000
```

Backend bind `127.0.0.1:8000`; kiểm tra `http://127.0.0.1:8000/api/health` → `{"status":"ok"}`. DB local nằm ở `backend/data/devpath.db` (đã gitignore).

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

Mở `http://127.0.0.1:8000`: FastAPI phục vụ cả app đã build (`frontend/dist`) lẫn API.
