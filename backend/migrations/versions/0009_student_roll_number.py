"""Add per-class numeric roll_number to student_enrollments starting from 1.

Revision ID: 0009_student_roll_number
Revises: 0008_module_voice_commands
Create Date: 2026-12-13
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0009_student_roll_number"
down_revision: str | Sequence[str] | None = "0008_module_voice_commands"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE student_enrollments ADD COLUMN roll_number INTEGER")
    op.execute(
        """
        WITH ranked AS (
            SELECT id,
                   ROW_NUMBER() OVER (
                       PARTITION BY academic_year_id, class_id
                       ORDER BY enrollment_date ASC, id ASC
                   ) AS rn
            FROM student_enrollments
        )
        UPDATE student_enrollments AS se
        SET roll_number = ranked.rn
        FROM ranked
        WHERE se.id = ranked.id
        """
    )
    op.execute("ALTER TABLE student_enrollments ALTER COLUMN roll_number SET NOT NULL")
    op.execute(
        "ALTER TABLE student_enrollments ADD CONSTRAINT chk_enrollment_roll_number CHECK (roll_number >= 1)"
    )
    op.execute(
        "ALTER TABLE student_enrollments ADD CONSTRAINT uq_enrollment_class_year_roll UNIQUE (academic_year_id, class_id, roll_number)"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE student_enrollments DROP CONSTRAINT IF EXISTS uq_enrollment_class_year_roll"
    )
    op.execute(
        "ALTER TABLE student_enrollments DROP CONSTRAINT IF EXISTS chk_enrollment_roll_number"
    )
    op.execute("ALTER TABLE student_enrollments DROP COLUMN IF EXISTS roll_number")
