"""Voice assistant schema (0004_voice_assistant.sql).

Revision ID: 0004_voice_assistant
Revises: 0003_seed
Create Date: 2026-12-05
"""

from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "0004_voice_assistant"
down_revision: str | Sequence[str] | None = "0003_seed"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _find_voice_sql() -> Path:
    candidates = [
        Path(__file__).resolve().parents[3] / "docs" / "schema" / "0004_voice_assistant.sql",
        Path(__file__).resolve().parents[2] / "docs" / "schema" / "0004_voice_assistant.sql",
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError("Could not locate docs/schema/0004_voice_assistant.sql")


def upgrade() -> None:
    sql = _find_voice_sql().read_text(encoding="utf-8")
    op.execute(sql)


def downgrade() -> None:
    op.execute(
        """
DELETE FROM app_settings WHERE key = 'voice';
DROP INDEX IF EXISTS idx_audit_voice_command;
ALTER TABLE audit_log
    DROP CONSTRAINT IF EXISTS chk_audit_voice_link,
    DROP CONSTRAINT IF EXISTS chk_audit_source,
    DROP COLUMN IF EXISTS voice_command_id,
    DROP COLUMN IF EXISTS source;
ALTER TABLE payments DROP COLUMN IF EXISTS voice_command_id;
ALTER TABLE fee_invoices DROP COLUMN IF EXISTS voice_command_id;
ALTER TABLE students DROP COLUMN IF EXISTS voice_command_id;
DROP TABLE IF EXISTS voice_turns CASCADE;
DROP TRIGGER IF EXISTS trg_no_delete_voice_commands ON voice_commands;
DROP TRIGGER IF EXISTS trg_voice_commands_updated ON voice_commands;
DROP TABLE IF EXISTS voice_commands CASCADE;
DROP TABLE IF EXISTS voice_sessions CASCADE;
        """
    )
