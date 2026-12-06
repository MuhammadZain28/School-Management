import os
import shutil
import subprocess
from datetime import timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings as env_settings
from app.core.db import unit_of_work
from app.core.deps import ActionContext, write_audit_log
from app.core.errors import DomainError, NotFoundError
from app.modules.settings.models import AppSetting, NumberSequence
from app.modules.settings.schemas import (
    AppSettingsRead,
    AppSettingsUpdate,
    BackupResult,
    InvoicePrintSettings,
    NumberSequenceUpdate,
    ReceiptPrintSettings,
    SchoolProfile,
    VoiceSettings,
    VoiceSettingsUpdate,
)

DEFAULT_SETTINGS_MAP: dict[str, Any] = {
    "school.profile": {
        "name": "School Management System",
        "address": "",
        "phone": "",
        "email": "",
        "logo_data_url": None,
    },
    "school.timezone": "Asia/Karachi",
    "fees.default_due_days": 10,
    "print.invoice": {
        "paper": "A5",
        "header_note": "",
        "footer_note": "Thank you.",
        "copies": ["office", "student"],
    },
    "print.receipt": {
        "paper": "A5",
        "footer_note": "Payment received with thanks.",
    },
    "attendance.count_late_as_present": True,
    "attendance.leave_counts_as_absence": True,
    "attendance.allow_future_dates": False,
    "backup.folder": "backups",
    "backup.keep_days": 30,
    "voice": {
        "enabled": False,
        "language": "en",
        "command_catalog": "requirements-v1",
        "store_audio": False,
        "store_transcripts": False,
    },
}


def _load_settings_dict(db: Session) -> dict[str, Any]:
    rows = db.scalars(select(AppSetting)).all()
    merged = dict(DEFAULT_SETTINGS_MAP)
    for row in rows:
        merged[row.key] = row.value
    return merged


def get_settings(session: Session | None = None) -> AppSettingsRead:
    with unit_of_work(session) as db:
        raw = _load_settings_dict(db)
        return AppSettingsRead(
            school_profile=SchoolProfile.model_validate(raw["school.profile"]),
            school_timezone=str(raw["school.timezone"]),
            fees_default_due_days=int(raw["fees.default_due_days"]),
            print_invoice=InvoicePrintSettings.model_validate(raw["print.invoice"]),
            print_receipt=ReceiptPrintSettings.model_validate(raw["print.receipt"]),
            attendance_count_late_as_present=bool(raw["attendance.count_late_as_present"]),
            attendance_leave_counts_as_absence=bool(raw["attendance.leave_counts_as_absence"]),
            attendance_allow_future_dates=bool(raw["attendance.allow_future_dates"]),
            backup_folder=str(raw["backup.folder"]),
            backup_keep_days=int(raw["backup.keep_days"]),
            voice=VoiceSettings.model_validate(raw["voice"]),
        )


def _upsert_setting(db: Session, key: str, value: Any) -> None:
    row = db.get(AppSetting, key)
    if row is None:
        row = AppSetting(key=key, value=value, updated_at=clock.now())
        db.add(row)
    else:
        row.value = value
        row.updated_at = clock.now()


def update_settings(
    payload: AppSettingsUpdate,
    ctx: ActionContext,
    session: Session | None = None,
) -> AppSettingsRead:
    updates: dict[str, Any] = {}
    if payload.school_profile is not None:
        updates["school.profile"] = payload.school_profile.model_dump()
    if payload.school_timezone is not None:
        try:
            ZoneInfo(payload.school_timezone)
        except ZoneInfoNotFoundError as exc:
            raise DomainError(
                code="VALIDATION_ERROR",
                message=f"Invalid timezone: {payload.school_timezone}",
                details={"fields": [{"path": "school_timezone", "message": "Unknown timezone"}]},
            ) from exc
        updates["school.timezone"] = payload.school_timezone
    if payload.fees_default_due_days is not None:
        updates["fees.default_due_days"] = payload.fees_default_due_days
    if payload.print_invoice is not None:
        updates["print.invoice"] = payload.print_invoice.model_dump()
    if payload.print_receipt is not None:
        updates["print.receipt"] = payload.print_receipt.model_dump()
    if payload.attendance_count_late_as_present is not None:
        updates["attendance.count_late_as_present"] = payload.attendance_count_late_as_present
    if payload.attendance_leave_counts_as_absence is not None:
        updates["attendance.leave_counts_as_absence"] = payload.attendance_leave_counts_as_absence
    if payload.attendance_allow_future_dates is not None:
        updates["attendance.allow_future_dates"] = payload.attendance_allow_future_dates
    if payload.backup_folder is not None:
        updates["backup.folder"] = payload.backup_folder
    if payload.backup_keep_days is not None:
        updates["backup.keep_days"] = payload.backup_keep_days

    with unit_of_work(session) as db:
        for key, value in updates.items():
            _upsert_setting(db, key, value)
        if updates:
            write_audit_log(
                db,
                ctx,
                action="settings.update",
                entity_type="app_settings",
                details={"keys": sorted(updates.keys())},
            )
        db.flush()
        return get_settings(session=db)


def get_voice_settings(session: Session | None = None) -> VoiceSettings:
    return get_settings(session=session).voice


def update_voice_settings(
    payload: VoiceSettingsUpdate,
    ctx: ActionContext,
    session: Session | None = None,
) -> VoiceSettings:
    with unit_of_work(session) as db:
        current = get_voice_settings(session=db)
        updated = VoiceSettings(
            enabled=payload.enabled,
            language=current.language,
            command_catalog=current.command_catalog,
            store_audio=False,
            store_transcripts=False,
        )
        _upsert_setting(db, "voice", updated.model_dump())
        write_audit_log(
            db,
            ctx,
            action="settings.voice.update",
            entity_type="app_settings",
            details={"enabled": updated.enabled},
        )
        db.flush()
        return updated


def list_number_sequences(session: Session | None = None) -> list[NumberSequence]:
    with unit_of_work(session) as db:
        return list(db.scalars(select(NumberSequence).order_by(NumberSequence.key)).all())


def update_number_sequence(
    key: str,
    payload: NumberSequenceUpdate,
    ctx: ActionContext,
    session: Session | None = None,
) -> NumberSequence:
    with unit_of_work(session) as db:
        seq = db.get(NumberSequence, key)
        if seq is None:
            raise NotFoundError(f"Number sequence '{key}' not found.")
        if payload.prefix is not None:
            seq.prefix = payload.prefix
        if payload.padding is not None:
            seq.padding = payload.padding
        if payload.include_year is not None:
            seq.include_year = payload.include_year
        if payload.reset_yearly is not None:
            seq.reset_yearly = payload.reset_yearly
        seq.updated_at = clock.now()
        write_audit_log(
            db,
            ctx,
            action="settings.sequence.update",
            entity_type="number_sequences",
            details={"key": key},
        )
        db.flush()
        return seq


def _find_pg_dump() -> str | None:
    found = shutil.which("pg_dump")
    if found:
        return found
    for ver in ("17", "16", "15"):
        candidate = Path(f"C:/Program Files/PostgreSQL/{ver}/bin/pg_dump.exe")
        if candidate.exists():
            return str(candidate)
    return None


def _resolve_backup_dir(folder: str) -> Path:
    path = Path(folder)
    if not path.is_absolute():
        path = Path(env_settings.DATA_DIR) / path
    path.mkdir(parents=True, exist_ok=True)
    return path


def run_backup(ctx: ActionContext, session: Session | None = None) -> BackupResult:
    with unit_of_work(session) as db:
        cfg = get_settings(session=db)
        backup_dir = _resolve_backup_dir(cfg.backup_folder)
        ts = clock.now()
        filename = f"school_backup_{ts.strftime('%Y%m%d_%H%M%S')}.dump"
        target_path = backup_dir / filename

        pg_dump = _find_pg_dump()
        if not pg_dump:
            raise DomainError(
                code="BACKUP_TOOL_MISSING",
                message="pg_dump was not found on PATH or standard PostgreSQL installation directories.",
                status_code=500,
            )

        parsed = urlparse(
            env_settings.DATABASE_URL.replace("postgresql+psycopg://", "postgresql://")
        )
        env = os.environ.copy()
        if parsed.password:
            env["PGPASSWORD"] = parsed.password

        cmd = [
            pg_dump,
            "-Fc",
            "-h",
            parsed.hostname or "localhost",
            "-p",
            str(parsed.port or 5432),
            "-U",
            parsed.username or "postgres",
            "-d",
            parsed.path.lstrip("/"),
            "-f",
            str(target_path),
        ]
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            raise DomainError(
                code="BACKUP_FAILED",
                message="Database backup failed.",
                status_code=500,
                details={"stderr": result.stderr.strip()[:500]},
            )

        # Enforce retention policy
        cutoff = ts - timedelta(days=cfg.backup_keep_days)
        for existing in backup_dir.glob("school_backup_*.dump"):
            if existing != target_path and existing.stat().st_mtime < cutoff.timestamp():
                existing.unlink(missing_ok=True)

        size_bytes = target_path.stat().st_size
        write_audit_log(
            db,
            ctx,
            action="system.backup",
            entity_type="system",
            details={"filename": filename, "size_bytes": size_bytes},
        )
        return BackupResult(
            filename=filename,
            path=str(target_path),
            size_bytes=size_bytes,
            created_at=ts,
        )
