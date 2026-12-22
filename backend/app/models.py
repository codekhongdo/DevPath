"""SQLAlchemy models cho DevPath."""

from datetime import datetime, timezone

from sqlalchemy import JSON, CheckConstraint, DateTime, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    """UTC naive — SQLite không lưu timezone; thống nhất quy ước này cho mọi timestamp."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class Unit(Base):
    """Một unit trong catalog năng lực (định danh ổn định bằng slug)."""

    __tablename__ = "units"
    __table_args__ = (
        CheckConstraint("target_level BETWEEN 1 AND 3", name="ck_units_target_level"),
        CheckConstraint("origin IN ('seed', 'ai')", name="ck_units_origin"),
        CheckConstraint("status IN ('active', 'proposed', 'rejected')", name="ck_units_status"),
    )

    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    module: Mapped[str] = mapped_column(String(100), nullable=False)
    order_hint: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    domain: Mapped[str] = mapped_column(String(50), nullable=False)
    target_level: Mapped[int] = mapped_column(Integer, nullable=False)
    prereq_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    origin: Mapped[str] = mapped_column(
        String(20), nullable=False, default="seed", server_default="seed"
    )
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="active", server_default="active"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
