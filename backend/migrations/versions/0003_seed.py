"""Idempotent reference data and default settings seed.

Revision ID: 0003_seed
Revises: 0002_amendments
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003_seed"
down_revision: str | Sequence[str] | None = "0002_amendments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
INSERT INTO classes (class_name, sort_order) VALUES
    ('Class 1', 1), ('Class 2', 2), ('Class 3', 3), ('Class 4', 4), ('Class 5', 5),
    ('Class 6', 6), ('Class 7', 7), ('Class 8', 8), ('Class 9', 9), ('Class 10', 10)
ON CONFLICT (sort_order) DO NOTHING;

INSERT INTO fee_types (name, frequency, code) VALUES
    ('Admission Fee', 'once', 'ADMISSION'),
    ('Monthly Fee', 'monthly', 'MONTHLY'),
    ('Paper Money', 'ad_hoc', 'PAPER'),
    ('Other Charges', 'ad_hoc', 'OTHER'),
    ('Book Charges', 'ad_hoc', 'BOOKS')
ON CONFLICT (code) DO NOTHING;

INSERT INTO number_sequences (key, prefix, padding) VALUES
    ('admission', 'ADM-', 5),
    ('invoice', 'INV-', 6),
    ('receipt', 'RCT-', 6),
    ('teacher', 'TCH-', 4)
ON CONFLICT (key) DO NOTHING;

INSERT INTO app_settings (key, value) VALUES
    ('school.profile', '{"name": "School Management System", "address": "", "phone": "", "email": "", "logo_data_url": null}'::jsonb),
    ('school.timezone', '"Asia/Karachi"'::jsonb),
    ('fees.default_due_days', '10'::jsonb),
    ('print.invoice', '{"paper": "A5", "header_note": "", "footer_note": "Thank you.", "copies": ["office", "student"]}'::jsonb),
    ('print.receipt', '{"paper": "A5", "footer_note": "Payment received with thanks."}'::jsonb),
    ('attendance.count_late_as_present', 'true'::jsonb),
    ('attendance.leave_counts_as_absence', 'true'::jsonb),
    ('attendance.allow_future_dates', 'false'::jsonb),
    ('backup.folder', '"backups"'::jsonb),
    ('backup.keep_days', '30'::jsonb)
ON CONFLICT (key) DO NOTHING;
        """
    )


def downgrade() -> None:
    op.execute(
        """
DELETE FROM app_settings WHERE key IN (
    'school.profile',
    'school.timezone',
    'fees.default_due_days',
    'print.invoice',
    'print.receipt',
    'attendance.count_late_as_present',
    'attendance.leave_counts_as_absence',
    'attendance.allow_future_dates',
    'backup.folder',
    'backup.keep_days'
);
        """
    )
