from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def test_serves_built_frontend_and_keeps_api(tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<html><body>DevPath SPA</body></html>", encoding="utf-8")
    client = TestClient(create_app(frontend_dist=tmp_path))

    root = client.get("/")
    assert root.status_code == 200
    assert "DevPath SPA" in root.text

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}


def test_works_without_built_frontend() -> None:
    client = TestClient(create_app(frontend_dist=None))

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
