from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    SmallInteger,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class NumberSequence(Base):
    __tablename__ = "number_sequences"
    __table_args__ = (
        CheckConstraint("padding BETWEEN 1 AND 12", name="number_sequences_padding_check"),
        CheckConstraint("next_value >= 1", name="number_sequences_next_value_check"),
    )

    key: Mapped[str] = mapped_column(String(30), primary_key=True)
    prefix: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("''"))
    padding: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default=text("5"))
    next_value: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default=text("1"))
    include_year: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    reset_yearly: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    last_year: Mapped[int | None] = mapped_column(SmallInteger)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Any] = mapped_column(JSONB, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (
        CheckConstraint("source IN ('ui', 'voice', 'system')", name="chk_audit_source"),
        CheckConstraint(
            "(source = 'voice') = (voice_command_id IS NOT NULL)",
            name="chk_audit_voice_link",
        ),
        Index("idx_audit_entity", "entity_type", "entity_id"),
        Index("idx_audit_time", "occurred_at"),
        Index(
            "idx_audit_voice_command",
            "voice_command_id",
            postgresql_where=text("voice_command_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[int | None] = mapped_column(BigInteger)
    details: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )
    source: Mapped[str] = mapped_column(String(10), nullable=False, server_default=text("'ui'"))
    voice_command_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("voice_commands.id")
    )
