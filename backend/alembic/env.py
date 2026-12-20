from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool

from app.db import engine

# Config Alembic lấy từ alembic.ini.
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Chưa có bảng nghiệp vụ; sẽ gắn Base.metadata khi thêm models.
target_metadata = None


def run_migrations_offline() -> None:
    """Chạy migration ở chế độ offline (chỉ sinh SQL)."""
    context.configure(
        url=engine.url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Chạy migration với engine dùng chung của app."""
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
