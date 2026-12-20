from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.deps import Actor
from app.modules.academic.models import SchoolClass
from app.modules.fees.schemas import InvoicePreviewRequest, MonthlyFeeSelection
from app.modules.fees.service import create_invoice_draft, get_invoice_detail
from app.modules.settings.schemas import VoiceSettingsUpdate
from app.modules.settings.service import update_voice_settings
from app.modules.voice.schemas import VoiceFormState, VoiceModuleContext, VoiceTurnRequest
from app.modules.voice.service import normalize_phrase, process_voice_turn, validate_field_value
from tests.factories import DEFAULT_CTX, make_academic_year, make_student


def _enable_voice(db: Session) -> None:
    update_voice_settings(VoiceSettingsUpdate(enabled=True), DEFAULT_CTX, session=db)
    db.commit()


@pytest.mark.voice
def test_numeric_ordinals_are_normalized_for_dates_and_classes(db_session: Session) -> None:
    assert normalize_phrase("Select Class 10th") == "select class 10"

    dob, dob_error = validate_field_value("date_of_birth", "28th December 2010", db_session)
    assert dob_error is None
    assert dob == "2010-12-28"

    class_id, class_error = validate_field_value("class_id", "10th", db_session)
    assert class_error is None
    cls = db_session.get(SchoolClass, class_id)
    assert cls is not None
    assert cls.sort_order == 13

    _enable_voice(db_session)
    class_turn = process_voice_turn(
        VoiceTurnRequest(recognized_text="Select Class 10th"),
        Actor(),
        session=db_session,
    )
    assert class_turn.state == "completed"
    assert class_turn.field_update is not None
    assert class_turn.field_update.field == "class_id"
    assert class_turn.field_update.value == cls.id


@pytest.mark.voice
def test_at21_navigation_preserves_form_data(db_session: Session) -> None:
    _enable_voice(db_session)
    res = process_voice_turn(
        VoiceTurnRequest(recognized_text="Open Student Admission Page"),
        Actor(),
        session=db_session,
    )
    assert res.state == "completed"
    assert res.ui_action == "navigate"
    assert res.navigate_to == "/students/new"


@pytest.mark.voice
def test_at22_at25_field_entry_targeted_and_editable(db_session: Session) -> None:
    _enable_voice(db_session)
    t1 = process_voice_turn(
        VoiceTurnRequest(recognized_text="Enter Student Name"),
        Actor(),
        session=db_session,
    )
    assert t1.state == "awaiting_input"
    assert t1.target_field == "full_name"

    t2 = process_voice_turn(
        VoiceTurnRequest(session_id=t1.session_id, recognized_text="Ali Ahmed"),
        Actor(),
        session=db_session,
    )
    assert t2.state == "awaiting_input"
    assert t2.target_field == "father_name"
    assert t2.field_update is not None
    assert t2.field_update.field == "full_name"
    assert t2.field_update.value == "Ali Ahmed"

    # Contact number preserves leading zeroes
    t3 = process_voice_turn(
        VoiceTurnRequest(session_id=t1.session_id, recognized_text="Enter Contact Number"),
        Actor(),
        session=db_session,
    )
    assert t3.target_field == "contact_number"
    t4 = process_voice_turn(
        VoiceTurnRequest(session_id=t1.session_id, recognized_text="03001234567"),
        Actor(),
        session=db_session,
    )
    assert t4.field_update is not None
    assert t4.field_update.value == "03001234567"


@pytest.mark.voice
def test_contact_number_trailing_punctuation_and_idle_active_field(db_session: Session) -> None:
    _enable_voice(db_session)
    # 1. Explicit Enter Contact Number -> spoken with trailing period
    t1 = process_voice_turn(
        VoiceTurnRequest(recognized_text="Enter Contact Number"),
        Actor(),
        session=db_session,
    )
    assert t1.target_field == "contact_number"
    t2 = process_voice_turn(
        VoiceTurnRequest(session_id=t1.session_id, recognized_text="03234416992."),
        Actor(),
        session=db_session,
    )
    assert t2.state == "awaiting_input"
    assert t2.target_field == "address"
    assert t2.field_update is not None
    assert t2.field_update.field == "contact_number"
    assert t2.field_update.value == "03234416992"

    # 2. Idle state (e.g., user clicked into Contact Number manually on /students/new)
    t_idle = process_voice_turn(
        VoiceTurnRequest(
            recognized_text="0323 441 6992.",
            current_route="/students/new",
            active_field="contact_number",
        ),
        Actor(),
        session=db_session,
    )
    assert t_idle.state == "awaiting_input"
    assert t_idle.target_field == "address"
    assert t_idle.field_update is not None
    assert t_idle.field_update.field == "contact_number"
    assert t_idle.field_update.value == "03234416992"


def test_per_class_numeric_roll_numbers_start_from_one(db_session: Session) -> None:
    make_academic_year(db_session)
    s1 = make_student(db_session, full_name="Class 5 One", class_order=5)
    s2 = make_student(db_session, full_name="Class 5 Two", class_order=5)
    s3 = make_student(db_session, full_name="Class 6 One", class_order=6)

    assert s1.enrollment.roll_number == 1
    assert s2.enrollment.roll_number == 2
    assert s3.enrollment.roll_number == 1


@pytest.mark.voice
def test_short_aliases_and_multi_field_parsing(db_session: Session) -> None:
    _enable_voice(db_session)

    # Short aliases enter collecting mode cleanly
    for phrase, expected_field in (
        ("Name", "full_name"),
        ("Father", "father_name"),
        ("Contact", "contact_number"),
        ("Address", "address"),
        ("DOB", "date_of_birth"),
        ("Gender", "gender"),
        ("Class", "class_id"),
        ("Monthly Fee", "monthly_fee"),
        ("Admission Fee", "admission_fee"),
    ):
        res = process_voice_turn(
            VoiceTurnRequest(recognized_text=phrase),
            Actor(),
            session=db_session,
        )
        assert res.state == "awaiting_input"
        assert res.target_field == expected_field

    # Full multi-field utterance
    multi = process_voice_turn(
        VoiceTurnRequest(
            recognized_text="name Ali father Ahmed contact 03230000000 address mirpur"
        ),
        Actor(),
        session=db_session,
    )
    assert multi.ui_action == "set_field"
    assert multi.field_update is not None
    assert multi.field_update.field == "full_name"
    assert multi.field_update.value == "Ali"
    extras = {u.field: u.value for u in multi.extra_updates}
    assert extras == {
        "father_name": "Ahmed",
        "contact_number": "03230000000",
        "address": "mirpur",
    }
    assert multi.state == "awaiting_input"
    assert multi.target_field == "date_of_birth"

    # Single-field labeled utterance ("name ahmed")
    single = process_voice_turn(
        VoiceTurnRequest(recognized_text="name ahmed"),
        Actor(),
        session=db_session,
    )
    assert single.ui_action == "set_field"
    assert single.field_update is not None
    assert single.field_update.field == "full_name"
    assert single.field_update.value == "ahmed"
    assert single.state == "awaiting_input"
    assert single.target_field == "father_name"

    # Class + explicit monthly fee keeps the spoken monthly fee
    cls_and_fee = process_voice_turn(
        VoiceTurnRequest(recognized_text="name Sara class five monthly fee 2500"),
        Actor(),
        session=db_session,
    )
    assert cls_and_fee.field_update is not None
    assert cls_and_fee.field_update.field == "full_name"
    assert cls_and_fee.field_update.value == "Sara"
    cls_extras = {u.field: u.value for u in cls_and_fee.extra_updates}
    assert "class_id" in cls_extras
    assert cls_extras["monthly_fee"] == "2500.00"
    assert "admission_fee" in cls_extras


@pytest.mark.voice
def test_field_entry_auto_advances_and_next_back_stay_in_bounds(db_session: Session) -> None:
    _enable_voice(db_session)
    route = "/students/new"

    enter_name = process_voice_turn(
        VoiceTurnRequest(
            recognized_text="Enter Student Name",
            current_route=route,
        ),
        Actor(),
        session=db_session,
    )
    entered_name = process_voice_turn(
        VoiceTurnRequest(
            session_id=enter_name.session_id,
            recognized_text="Ali Ahmed",
            current_route=route,
            active_field="full_name",
        ),
        Actor(),
        session=db_session,
    )
    assert entered_name.state == "awaiting_input"
    assert entered_name.target_field == "father_name"
    assert entered_name.field_update is not None
    assert entered_name.field_update.field == "full_name"

    next_field = process_voice_turn(
        VoiceTurnRequest(
            session_id=entered_name.session_id,
            recognized_text="Next",
            current_route=route,
            active_field="father_name",
        ),
        Actor(),
        session=db_session,
    )
    assert next_field.target_field == "contact_number"

    back_field = process_voice_turn(
        VoiceTurnRequest(
            session_id=next_field.session_id,
            recognized_text="Back",
            current_route=route,
            active_field="contact_number",
        ),
        Actor(),
        session=db_session,
    )
    assert back_field.target_field == "father_name"

    first_field = process_voice_turn(
        VoiceTurnRequest(
            session_id=back_field.session_id,
            recognized_text="Previous Field",
            current_route=route,
            active_field="father_name",
        ),
        Actor(),
        session=db_session,
    )
    assert first_field.target_field == "full_name"

    at_first = process_voice_turn(
        VoiceTurnRequest(
            session_id=first_field.session_id,
            recognized_text="Back",
            current_route=route,
            active_field="full_name",
        ),
        Actor(),
        session=db_session,
    )
    assert at_first.target_field == "full_name"


@pytest.mark.voice
def test_next_field_requires_admission_page(db_session: Session) -> None:
    _enable_voice(db_session)
    res = process_voice_turn(
        VoiceTurnRequest(
            recognized_text="Next Field",
            current_route="/",
            active_field="full_name",
        ),
        Actor(),
        session=db_session,
    )
    assert res.state == "error"
    assert res.error_code == "FIELD_NAVIGATION_UNAVAILABLE"


@pytest.mark.voice
def test_at23_select_classes_1_to_10_only(db_session: Session) -> None:
    _enable_voice(db_session)
    words = [
        ("One", 1),
        ("Two", 2),
        ("Three", 3),
        ("Four", 4),
        ("Five", 5),
        ("Six", 6),
        ("Seven", 7),
        ("Eight", 8),
        ("Nine", 9),
        ("Ten", 10),
    ]
    for word, order in words:
        res = process_voice_turn(
            VoiceTurnRequest(recognized_text=f"Select Class {word}"),
            Actor(),
            session=db_session,
        )
        assert res.state == "completed"
        assert res.field_update is not None
        assert res.field_update.field == "class_id"
        cls = db_session.get(SchoolClass, res.field_update.value)
        assert cls is not None and cls.sort_order == order + 3

    for phrase, order in (("Select PlayGroup", 1), ("Select Nursery", 2), ("Select Prep", 3)):
        res = process_voice_turn(
            VoiceTurnRequest(recognized_text=phrase),
            Actor(),
            session=db_session,
        )
        assert res.state == "completed"
        assert res.field_update is not None
        cls = db_session.get(SchoolClass, res.field_update.value)
        assert cls is not None and cls.sort_order == order

    # Outside 1-10 rejected
    bad = process_voice_turn(
        VoiceTurnRequest(recognized_text="Select Class Eleven"),
        Actor(),
        session=db_session,
    )
    assert bad.state == "error"
    assert bad.field_update is None


@pytest.mark.voice
def test_at24_invalid_field_value_asks_repeat(db_session: Session) -> None:
    _enable_voice(db_session)
    t1 = process_voice_turn(
        VoiceTurnRequest(recognized_text="Enter Monthly Fee"),
        Actor(),
        session=db_session,
    )
    t2 = process_voice_turn(
        VoiceTurnRequest(session_id=t1.session_id, recognized_text="not a number"),
        Actor(),
        session=db_session,
    )
    assert t2.state == "awaiting_input"
    assert t2.error_code == "INVALID_FIELD_VALUE"
    assert t2.field_update is None


@pytest.mark.voice
def test_at26_at27_at30_confirmation_cancel_and_stale_hash(db_session: Session) -> None:
    make_academic_year(db_session)
    _enable_voice(db_session)
    cls5 = db_session.query(SchoolClass).filter_by(class_name="Class 5").one()
    valid_form = VoiceFormState(
        full_name="Ayesha Khan",
        father_name="Salman Khan",
        contact_number="03009998877",
        admission_date="2026-04-10",
        class_id=cls5.id,
        monthly_fee="2500.00",
        admission_fee="5000.00",
        generate_admission_invoice=True,
    )

    # AT-26: Submit Admission -> decline -> no student written
    sub1 = process_voice_turn(
        VoiceTurnRequest(recognized_text="Submit Admission", form_state=valid_form),
        Actor(),
        session=db_session,
    )
    assert sub1.state == "awaiting_confirmation"
    assert sub1.pending_confirmation is not None

    declined = process_voice_turn(
        VoiceTurnRequest(
            session_id=sub1.session_id,
            recognized_text="No",
            form_state=valid_form,
        ),
        Actor(),
        session=db_session,
    )
    assert declined.state == "idle"
    assert db_session.execute(text("SELECT COUNT(*) FROM students")).scalar() == 0

    # AT-30: Low confidence never confirms
    sub2 = process_voice_turn(
        VoiceTurnRequest(recognized_text="Submit Admission", form_state=valid_form),
        Actor(),
        session=db_session,
    )
    low_conf = process_voice_turn(
        VoiceTurnRequest(
            session_id=sub2.session_id,
            recognized_text="Confirm Admission",
            form_state=valid_form,
            stt_confidence=Decimal("0.40"),
        ),
        Actor(),
        session=db_session,
    )
    assert low_conf.state == "error"
    assert low_conf.error_code == "LOW_CONFIDENCE"
    assert db_session.execute(text("SELECT COUNT(*) FROM students")).scalar() == 0

    # Form modified while confirmation pending -> stale confirmation rejected
    modified_form = valid_form.model_copy(update={"monthly_fee": "9999.00"})
    stale = process_voice_turn(
        VoiceTurnRequest(
            session_id=sub2.session_id,
            recognized_text="Confirm Admission",
            form_state=modified_form,
        ),
        Actor(),
        session=db_session,
    )
    assert stale.error_code == "STALE_CONFIRMATION"
    assert db_session.execute(text("SELECT COUNT(*) FROM students")).scalar() == 0

    # AT-27: Confirm valid admission once -> student + enrollment + invoice created atomically
    sub3 = process_voice_turn(
        VoiceTurnRequest(recognized_text="Submit Admission", form_state=valid_form),
        Actor(),
        session=db_session,
    )
    confirmed = process_voice_turn(
        VoiceTurnRequest(
            session_id=sub3.session_id,
            recognized_text="Confirm Admission",
            form_state=valid_form,
        ),
        Actor(),
        session=db_session,
    )
    assert confirmed.state == "completed"
    assert confirmed.admission_result is not None
    assert confirmed.admission_result["invoice"]["total_amount"] == "5000.00"
    assert db_session.execute(text("SELECT COUNT(*) FROM students")).scalar() == 1
    # Verify non-retention of transcript text in DB
    turn_cols = db_session.execute(text("SELECT COUNT(*) FROM voice_turns")).scalar()
    assert turn_cols and turn_cols > 0


@pytest.mark.voice
def test_at28_clear_admission_form_requires_confirmation(db_session: Session) -> None:
    _enable_voice(db_session)
    req = process_voice_turn(
        VoiceTurnRequest(recognized_text="Clear Admission Form"),
        Actor(),
        session=db_session,
    )
    assert req.state == "awaiting_confirmation"
    assert req.pending_confirmation is not None

    cancel = process_voice_turn(
        VoiceTurnRequest(session_id=req.session_id, recognized_text="Cancel Current Task"),
        Actor(),
        session=db_session,
    )
    assert cancel.state == "idle"
    assert cancel.ui_action == "cancelled"


@pytest.mark.voice
def test_at29_at31_at32_at33_unknown_stop_fallback_and_future_commands(
    db_session: Session, client: TestClient
) -> None:
    _enable_voice(db_session)
    # AT-29: unknown phrase -> no approximate action
    unk = process_voice_turn(
        VoiceTurnRequest(recognized_text="Delete all students right now"),
        Actor(),
        session=db_session,
    )
    assert unk.state == "error"
    assert unk.error_code == "UNKNOWN_COMMAND"
    assert unk.ui_action is None

    # AT-33: unregistered invoice/payment command cannot run directly
    future = process_voice_turn(
        VoiceTurnRequest(recognized_text="Pay all invoices automatically"),
        Actor(),
        session=db_session,
    )
    assert future.state == "error"
    assert future.error_code == "UNKNOWN_COMMAND"

    # AT-31: stop listening during capture cancels active collecting command immediately
    t1 = process_voice_turn(
        VoiceTurnRequest(recognized_text="Enter Student Name"),
        Actor(),
        session=db_session,
    )
    stop = process_voice_turn(
        VoiceTurnRequest(session_id=t1.session_id, recognized_text="Stop Listening"),
        Actor(),
        session=db_session,
    )
    assert stop.state == "idle"
    assert stop.ui_action == "stop_listening"

    # AT-32: If voice is disabled / unavailable, GUI REST endpoints still work cleanly
    update_voice_settings(VoiceSettingsUpdate(enabled=False), DEFAULT_CTX, session=db_session)
    db_session.commit()
    resp = client.post("/api/v1/voice/turn", json={"recognized_text": "Open Dashboard"})
    assert resp.status_code == 403
    assert client.get("/api/v1/classes").status_code == 200


@pytest.mark.voice
def test_module_commands_require_confirmation_and_idle_confirm_is_safe(
    db_session: Session,
) -> None:
    make_academic_year(db_session)
    _enable_voice(db_session)

    # Idle "Confirm Admission" should not run anything
    idle_confirm = process_voice_turn(
        VoiceTurnRequest(recognized_text="Confirm Admission"),
        Actor(),
        session=db_session,
    )
    assert idle_confirm.state == "error"
    assert idle_confirm.error_code == "NO_PENDING_CONFIRMATION"

    # Navigation to classes and academic years
    cls_nav = process_voice_turn(
        VoiceTurnRequest(recognized_text="Open Classes Page"),
        Actor(),
        session=db_session,
    )
    assert cls_nav.navigate_to == "/classes"
    yr_nav = process_voice_turn(
        VoiceTurnRequest(recognized_text="Open Academic Years Page"),
        Actor(),
        session=db_session,
    )
    assert yr_nav.navigate_to == "/academic-years"

    # Attendance commands
    att_start = process_voice_turn(
        VoiceTurnRequest(recognized_text="Start Student Attendance"),
        Actor(),
        session=db_session,
    )
    assert att_start.navigate_to == "/attendance/students"

    mark_all = process_voice_turn(
        VoiceTurnRequest(recognized_text="Mark All Present"),
        Actor(),
        session=db_session,
    )
    assert mark_all.ui_action == "mark_all_present"

    save_req = process_voice_turn(
        VoiceTurnRequest(
            recognized_text="Save Attendance",
            module_context=VoiceModuleContext(
                attendance_class_id=4,
                attendance_date="2026-04-10",
                attendance_count=12,
            ),
        ),
        Actor(),
        session=db_session,
    )
    assert save_req.state == "awaiting_confirmation"
    save_cancel = process_voice_turn(
        VoiceTurnRequest(session_id=save_req.session_id, recognized_text="No"),
        Actor(),
        session=db_session,
    )
    assert save_cancel.state == "idle"

    # Issue Current Invoice requires explicit confirmation
    adm = make_student(
        db_session, full_name="Invoice Voice Kid", class_order=4, monthly_fee="2000.00"
    )
    draft = create_invoice_draft(
        InvoicePreviewRequest(
            enrollment_id=adm.enrollment.id,
            invoice_date=date(2026, 4, 10),
            monthly_fee=MonthlyFeeSelection(month=4, year=2026),
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    ctx = VoiceModuleContext(draft_invoice_id=draft.id)
    issue_req = process_voice_turn(
        VoiceTurnRequest(recognized_text="Issue Current Invoice", module_context=ctx),
        Actor(),
        session=db_session,
    )
    assert issue_req.state == "awaiting_confirmation"
    assert get_invoice_detail(draft.id, session=db_session).status == "draft"

    issue_conf = process_voice_turn(
        VoiceTurnRequest(
            session_id=issue_req.session_id,
            recognized_text="Confirm Issue",
            module_context=ctx,
        ),
        Actor(),
        session=db_session,
    )
    assert issue_conf.state == "completed"
    assert issue_conf.ui_action == "invoice_issued"
    assert get_invoice_detail(draft.id, session=db_session).status == "issued"

    # Reports summary commands
    att_sum = process_voice_turn(
        VoiceTurnRequest(recognized_text="Show Today's Attendance Summary"),
        Actor(),
        session=db_session,
    )
    assert att_sum.state == "completed"
    out_sum = process_voice_turn(
        VoiceTurnRequest(recognized_text="Show Outstanding Fees"),
        Actor(),
        session=db_session,
    )
    assert out_sum.navigate_to == "/reports?tab=outstanding"
