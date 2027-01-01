from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.routers.prove import router as prove_router
from app.routers.sessions import router as sessions_router
from app.routers.units import router as units_router

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def create_app(frontend_dist: Path | None = FRONTEND_DIST) -> FastAPI:
    app = FastAPI(title="DevPath API")

    # Dev: Vite chạy ở http://localhost:5173, gọi API qua proxy /api.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(units_router)
    app.include_router(sessions_router)
    app.include_router(prove_router)

    # Khi frontend đã build, phục vụ luôn SPA từ cùng tiến trình FastAPI.
    # Route không khớp file tĩnh (vd /roadmap) trả index.html để React Router xử lý.
    if frontend_dist is not None and frontend_dist.is_dir():
        dist_root = frontend_dist.resolve()

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_frontend(full_path: str) -> FileResponse:
            if full_path == "api" or full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not Found")
            candidate = (dist_root / full_path).resolve()
            if full_path and candidate.is_relative_to(dist_root) and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(dist_root / "index.html")

    return app


app = create_app()
