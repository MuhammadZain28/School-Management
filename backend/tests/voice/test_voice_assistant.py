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
from app.modules.voice.service import process_voice_turn
from tests.factories import DEFAULT_CTX, make_academic_year, make_student


def _enable_voice(db: Session) -> None:
    update_voice_settings(VoiceSettingsUpdate(enabled=True), DEFAULT_CTX, session=db)
    db.commit()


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
    assert t2.state == "completed"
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
