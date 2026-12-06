"""Add a single administrator account and server-side sessions.

Revision ID: 0005_single_admin_auth
Revises: 0004_voice_assistant
Create Date: 2026-12-06
"""

from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "0005_single_admin_auth"
down_revision: str | Sequence[str] | None = "0004_voice_assistant"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _find_auth_sql() -> Path:
    candidates = [
        Path(__file__).resolve().parents[3] / "docs" / "schema" / "0005_single_admin_auth.sql",
        Path(__file__).resolve().parents[2] / "docs" / "schema" / "0005_single_admin_auth.sql",
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError("Could not locate docs/schema/0005_single_admin_auth.sql")


def upgrade() -> None:
    op.execute(_find_auth_sql().read_text(encoding="utf-8"))


def downgrade() -> None:
    op.execute(
        """
DROP TABLE IF EXISTS admin_sessions;
DROP TABLE IF EXISTS admin_credentials;
        """
    )
