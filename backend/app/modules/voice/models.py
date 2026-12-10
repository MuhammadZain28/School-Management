import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class VoiceSession(Base):
    __tablename__ = "voice_sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'closed', 'expired')",
            name="chk_voice_session_status",
        ),
        CheckConstraint("language = 'en'", name="chk_voice_session_language"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    language: Mapped[str] = mapped_column(String(10), nullable=False, server_default=text("'en'"))
    status: Mapped[str] = mapped_column(String(10), nullable=False, server_default=text("'active'"))


class VoiceCommand(Base):
    __tablename__ = "voice_commands"
    __table_args__ = (
        CheckConstraint(
            "status IN ('collecting', 'awaiting_confirmation', 'executing', 'executed', 'failed', 'cancelled', 'expired')",
            name="chk_voice_command_status",
        ),
        CheckConstraint(
            "confirmation_method IS NULL OR confirmation_method IN ('button', 'voice')",
            name="chk_voice_confirmation_method",
        ),
        CheckConstraint(
            "status <> 'awaiting_confirmation' OR (command_name IS NOT NULL AND action_hash IS NOT NULL)",
            name="chk_voice_confirmation_state",
        ),
        CheckConstraint(
            "status NOT IN ('executing', 'executed') OR command_name IS NOT NULL",
            name="chk_voice_execution_command",
        ),
        CheckConstraint(
            "status NOT IN ('executing', 'executed') OR command_name NOT IN ('admission.submit', 'admission.clear_form', 'invoice.issue', 'payment.record', 'invoice.cancel', 'attendance.save', 'bulk.execute', 'promotion.commit') OR (confirmed_at IS NOT NULL AND confirmation_method IS NOT NULL AND action_hash IS NOT NULL AND confirmed_action_hash = action_hash)",
            name="chk_voice_confirmed_before_execution",
        ),
        CheckConstraint(
            "status <> 'executed' OR executed_at IS NOT NULL",
            name="chk_voice_execution_timestamp",
        ),
        CheckConstraint(
            "status <> 'failed' OR error_code IS NOT NULL",
            name="chk_voice_failed_has_error",
        ),
        CheckConstraint(
            "command_name IS NULL OR command_name IN ('navigation.dashboard', 'navigation.student_admission', 'navigation.students', 'navigation.fee_management', 'navigation.create_invoice', 'navigation.books', 'navigation.teachers', 'navigation.student_attendance', 'navigation.teacher_attendance', 'navigation.reports', 'navigation.settings', 'navigation.classes', 'navigation.academic_years', 'admission.start_new', 'admission.enter_student_name', 'admission.enter_father_name', 'admission.enter_contact_number', 'admission.enter_address', 'admission.enter_date_of_birth', 'admission.enter_gender', 'admission.enter_admission_date', 'admission.select_class', 'admission.enter_monthly_fee', 'admission.enter_admission_fee', 'admission.enable_fee_invoice', 'admission.disable_fee_invoice', 'admission.review_form', 'admission.clear_form', 'admission.save_draft', 'admission.submit', 'admission.cancel_entry', 'form.next_field', 'form.previous_field', 'form.repeat', 'form.read_current', 'form.correct_current_field', 'form.clear_current_field', 'voice.stop_listening', 'voice.cancel_task', 'voice.help', 'class.select_1', 'class.select_2', 'class.select_3', 'class.select_4', 'class.select_5', 'class.select_6', 'class.select_7', 'class.select_8', 'class.select_9', 'class.select_10', 'class.select_playgroup', 'class.select_nursery', 'class.select_prep', 'attendance.start_student', 'attendance.mark_all_present', 'attendance.save', 'invoice.review_current', 'invoice.issue', 'reports.today_attendance_summary', 'reports.outstanding_fees')",
            name="chk_voice_command_name",
        ),
        CheckConstraint(
            "action_hash IS NULL OR action_hash ~ '^[0-9a-f]{64}$'",
            name="chk_voice_command_hash",
        ),
        CheckConstraint(
            "confirmed_action_hash IS NULL OR confirmed_action_hash ~ '^[0-9a-f]{64}$'",
            name="chk_voice_confirmed_hash",
        ),
        Index(
            "uq_voice_open_command",
            "session_id",
            unique=True,
            postgresql_where=text("status IN ('collecting', 'awaiting_confirmation', 'executing')"),
        ),
        Index("idx_voice_commands_session", "session_id", "id"),
        Index("idx_voice_commands_name", "command_name", "created_at"),
        Index(
            "idx_voice_commands_status",
            "status",
            postgresql_where=text("status IN ('collecting', 'awaiting_confirmation')"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("voice_sessions.id"), nullable=False
    )
    command_name: Mapped[str | None] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(
        String(25), nullable=False, server_default=text("'collecting'")
    )
    action_hash: Mapped[str | None] = mapped_column(String(64))
    confirmed_action_hash: Mapped[str | None] = mapped_column(String(64))
    confirmation_method: Mapped[str | None] = mapped_column(String(10))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(60))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class VoiceTurn(Base):
    __tablename__ = "voice_turns"
    __table_args__ = (
        UniqueConstraint("session_id", "turn_no", name="uq_voice_turn_no"),
        CheckConstraint("role IN ('user', 'assistant')", name="chk_voice_turn_role"),
        CheckConstraint(
            "(role = 'user' AND input_mode IS NOT NULL AND input_mode = 'voice') OR (role = 'assistant' AND input_mode IS NULL)",
            name="chk_voice_turn_mode",
        ),
        CheckConstraint(
            "stt_confidence IS NULL OR stt_confidence BETWEEN 0 AND 1",
            name="chk_voice_turn_confidence",
        ),
        CheckConstraint("audio_ms IS NULL OR audio_ms >= 0", name="chk_voice_turn_audio_ms"),
        Index("idx_voice_turns_command", "command_id"),
        Index("idx_voice_turns_created", "created_at"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("voice_sessions.id"), nullable=False
    )
    command_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("voice_commands.id"))
    turn_no: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False)
    input_mode: Mapped[str | None] = mapped_column(String(10))
    stt_provider: Mapped[str | None] = mapped_column(String(30))
    stt_confidence: Mapped[Decimal | None] = mapped_column(Numeric(4, 3))
    audio_ms: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
