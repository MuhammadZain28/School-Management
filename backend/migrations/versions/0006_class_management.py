"""Add configurable class defaults and pre-primary levels.

Revision ID: 0006_class_management
Revises: 0005_single_admin_auth
Create Date: 2026-12-09
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006_class_management"
down_revision: str | Sequence[str] | None = "0005_single_admin_auth"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
ALTER TABLE classes DROP CONSTRAINT chk_class_sort_order;
ALTER TABLE classes
    ADD COLUMN monthly_fee NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    ADD COLUMN admission_fee NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    ADD CONSTRAINT chk_class_sort_order CHECK (sort_order >= 1),
    ADD CONSTRAINT chk_class_monthly_fee CHECK (monthly_fee >= 0),
    ADD CONSTRAINT chk_class_admission_fee CHECK (admission_fee >= 0);

UPDATE classes SET sort_order = sort_order + 100;
UPDATE classes SET sort_order = sort_order - 97 WHERE sort_order BETWEEN 101 AND 110;

INSERT INTO classes (class_name, sort_order) VALUES
    ('PlayGroup', 1),
    ('Nursery', 2),
    ('Prep', 3);
        """
    )


def downgrade() -> None:
    op.execute(
        """
DELETE FROM classes WHERE class_name IN ('PlayGroup', 'Nursery', 'Prep');
UPDATE classes SET sort_order = sort_order + 100 WHERE sort_order BETWEEN 4 AND 13;
UPDATE classes SET sort_order = sort_order - 103 WHERE sort_order BETWEEN 104 AND 113;

ALTER TABLE classes
    DROP CONSTRAINT chk_class_sort_order,
    DROP CONSTRAINT chk_class_monthly_fee,
    DROP CONSTRAINT chk_class_admission_fee,
    DROP COLUMN monthly_fee,
    DROP COLUMN admission_fee,
    ADD CONSTRAINT chk_class_sort_order CHECK (sort_order BETWEEN 1 AND 10);
        """
    )
