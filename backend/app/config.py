"""Cấu hình backend đọc từ biến môi trường / file .env ở root repo.

Mọi biến đều không bắt buộc để app chạy được khi chưa có `.env`.
Tính năng nào cần biến bắt buộc thì tự kiểm tra lúc dùng và báo lỗi rõ ràng.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = ROOT_DIR / "backend" / "data" / "devpath.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM (tương thích OpenAI) — bắt buộc khi gọi tính năng AI, không bắt buộc để chạy app
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None
    llm_small_model: str | None = None

    # Tích hợp tùy chọn
    github_token: str | None = None
    search_api_key: str | None = None

    # Lưu trữ local
    database_url: str | None = None

    @property
    def effective_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
