"""Base database schema (0001_base_schema.sql).

Revision ID: 0001_base_schema
Revises:
Create Date: 2026-12-05
"""

from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "0001_base_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _find_base_sql() -> Path:
    candidates = [
        Path(__file__).resolve().parents[3] / "docs" / "schema" / "0001_base_schema.sql",
        Path(__file__).resolve().parents[2] / "docs" / "schema" / "0001_base_schema.sql",
    ]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError("Could not locate docs/schema/0001_base_schema.sql")


def upgrade() -> None:
    sql = _find_base_sql().read_text(encoding="utf-8")
    op.execute(sql)


def downgrade() -> None:
    for table in (
        "teacher_attendance",
        "student_attendance",
        "teachers",
        "payments",
        "fee_invoice_items",
        "fee_invoices",
        "book_package_items",
        "book_packages",
        "books",
        "fee_types",
        "student_enrollments",
        "students",
        "classes",
        "academic_years",
    ):
        op.execute(f"DROP TABLE IF EXISTS {table} CASCADE;")
