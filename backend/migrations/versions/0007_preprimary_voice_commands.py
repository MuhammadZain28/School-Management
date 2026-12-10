"""Allow fixed voice commands for seeded pre-primary classes.

Revision ID: 0007_preprimary_voice_commands
Revises: 0006_class_management
Create Date: 2026-12-09
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0007_preprimary_voice_commands"
down_revision: str | Sequence[str] | None = "0006_class_management"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BASE_COMMAND_NAMES = (
    "navigation.dashboard",
    "navigation.student_admission",
    "navigation.students",
    "navigation.fee_management",
    "navigation.create_invoice",
    "navigation.books",
    "navigation.teachers",
    "navigation.student_attendance",
    "navigation.teacher_attendance",
    "navigation.reports",
    "navigation.settings",
    "admission.start_new",
    "admission.enter_student_name",
    "admission.enter_father_name",
    "admission.enter_contact_number",
    "admission.enter_address",
    "admission.enter_date_of_birth",
    "admission.enter_gender",
    "admission.enter_admission_date",
    "admission.select_class",
    "admission.enter_monthly_fee",
    "admission.enter_admission_fee",
    "admission.enable_fee_invoice",
    "admission.disable_fee_invoice",
    "admission.review_form",
    "admission.clear_form",
    "admission.save_draft",
    "admission.submit",
    "admission.cancel_entry",
    "form.next_field",
    "form.previous_field",
    "form.repeat",
    "form.read_current",
    "form.correct_current_field",
    "form.clear_current_field",
    "voice.stop_listening",
    "voice.cancel_task",
    "voice.help",
    "class.select_1",
    "class.select_2",
    "class.select_3",
    "class.select_4",
    "class.select_5",
    "class.select_6",
    "class.select_7",
    "class.select_8",
    "class.select_9",
    "class.select_10",
)
PREPRIMARY_COMMAND_NAMES = (
    "class.select_playgroup",
    "class.select_nursery",
    "class.select_prep",
)


def _replace_command_name_constraint(command_names: tuple[str, ...]) -> None:
    allowed_names = ", ".join(f"'{name}'" for name in command_names)
    op.drop_constraint("chk_voice_command_name", "voice_commands", type_="check")
    op.create_check_constraint(
        "chk_voice_command_name",
        "voice_commands",
        f"command_name IS NULL OR command_name IN ({allowed_names})",
    )


def upgrade() -> None:
    _replace_command_name_constraint(BASE_COMMAND_NAMES + PREPRIMARY_COMMAND_NAMES)


def downgrade() -> None:
    _replace_command_name_constraint(BASE_COMMAND_NAMES)
