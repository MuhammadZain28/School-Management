from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, InternalError, ProgrammingError
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import DomainError
from app.modules.academic.schemas import (
    AcademicYearCreate,
    PromotionCommitItem,
    PromotionCommitRequest,
    SchoolClassCreate,
)
from app.modules.academic.service import (
    commit_promotion,
    create_academic_year,
    create_class,
    preview_promotion,
    set_current_academic_year,
)
from app.modules.attendance.schemas import StudentAttendanceMarkInput, StudentAttendanceSaveRequest
from app.modules.attendance.service import save_student_attendance
from app.modules.books.schemas import BookPackageItemsUpdate, BookUpdate
from app.modules.books.service import replace_package_items, update_book
from app.modules.fees.schemas import (
    BookSelectionInput,
    CancelInvoiceRequest,
    InvoicePreviewRequest,
    MonthlyFeeSelection,
    MonthlyGenerateRequest,
    PaymentCreateRequest,
)
from app.modules.fees.service import (
    cancel_invoice,
    create_invoice_draft,
    generate_monthly_invoices,
    get_invoice_detail,
    issue_invoice,
    pay_invoice,
)
from app.modules.reports.queries import (
    get_book_sales_report,
    get_fee_collection_report,
    get_outstanding_report,
)
from app.modules.students.schemas import AdmissionCreateRequest, StudentStatusChangeRequest
from app.modules.students.service import admit_student, change_student_status, list_students
from tests.factories import (
    DEFAULT_CTX,
    get_class_by_order,
    make_academic_year,
    make_book,
    make_package,
    make_student,
)


def test_at06_price_change_does_not_alter_issued_invoice(db_session: Session) -> None:
    yr = make_academic_year(db_session)
    cls5 = get_class_by_order(db_session, 5)
    math_b = make_book(db_session, cls5.id, "Math", "400.00")
    eng_b = make_book(db_session, cls5.id, "English", "350.00")
    sci_b = make_book(db_session, cls5.id, "Science", "450.00")
    pkg = make_package(
        db_session, cls5.id, yr.id, "Class 5 Course", "1000.00", [math_b.id, eng_b.id, sci_b.id]
    )
    adm = make_student(db_session, class_order=5, monthly_fee="2000.00")

    draft = create_invoice_draft(
        InvoicePreviewRequest(
            enrollment_id=adm.enrollment.id,
            invoice_date=date(2026, 11, 1),
            monthly_fee=MonthlyFeeSelection(month=11, year=2026),
            books=BookSelectionInput(
                mode="package", package_id=pkg.id, excluded_book_ids=[math_b.id]
            ),
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    issued = issue_invoice(draft.id, DEFAULT_CTX, session=db_session)
    assert issued.total_amount == Decimal("2600.00")

    # Update Math price from 400 -> 450
    update_book(
        math_b.id, BookUpdate(individual_price=Decimal("450.00")), DEFAULT_CTX, session=db_session
    )

    reloaded = get_invoice_detail(issued.id, session=db_session)
    assert reloaded.total_amount == Decimal("2600.00")
    book_line = next(i for i in reloaded.items if i.package_id == pkg.id)
    assert book_line.excluded_books[0].deducted_amount == Decimal("400.00")

    # New invoice uses updated 450 price
    draft2 = create_invoice_draft(
        InvoicePreviewRequest(
            enrollment_id=adm.enrollment.id,
            invoice_date=date(2026, 12, 1),
            monthly_fee=MonthlyFeeSelection(month=12, year=2026),
            books=BookSelectionInput(
                mode="package", package_id=pkg.id, excluded_book_ids=[math_b.id]
            ),
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    assert draft2.total_amount == Decimal("2550.00")


def test_at07_admission_with_and_without_invoice(db_session: Session) -> None:
    make_academic_year(db_session)
    res_with = make_student(
        db_session,
        full_name="Bilal Khan",
        admission_fee="5000.00",
        generate_admission_invoice=True,
    )
    assert res_with.student.admission_no.startswith("ADM-")
    assert res_with.invoice is not None
    assert res_with.invoice.invoice_type == "admission"
    assert res_with.invoice.status == "issued"
    assert res_with.invoice.total_amount == Decimal("5000.00")

    res_without = make_student(
        db_session,
        full_name="Zainab Noor",
        admission_fee="5000.00",
        generate_admission_invoice=False,
    )
    assert res_without.invoice is None


def test_admission_invoice_can_combine_admission_fee_and_book_package(
    db_session: Session,
) -> None:
    year = make_academic_year(db_session)
    class_five = get_class_by_order(db_session, 5)
    math = make_book(db_session, class_five.id, "Math", "400.00")
    english = make_book(db_session, class_five.id, "English", "350.00")
    package = make_package(
        db_session, class_five.id, year.id, "Class 5 Bundle", "1000.00", [math.id, english.id]
    )

    combined = admit_student(
        AdmissionCreateRequest(
            full_name="Combined Invoice Student",
            father_name="Parent",
            admission_date=date(2026, 4, 5),
            class_id=class_five.id,
            monthly_fee=Decimal("2000.00"),
            admission_fee=Decimal("5000.00"),
            generate_admission_invoice=True,
            books=BookSelectionInput(mode="package", package_id=package.id),
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    assert combined.invoice is not None
    assert combined.invoice.invoice_type == "admission"
    assert combined.invoice.total_amount == Decimal("6000.00")
    assert [item.fee_type_code for item in combined.invoice.items] == ["ADMISSION", "BOOKS"]

    book_only = admit_student(
        AdmissionCreateRequest(
            full_name="Book Only Student",
            father_name="Parent",
            admission_date=date(2026, 4, 6),
            class_id=class_five.id,
            monthly_fee=Decimal("2000.00"),
            admission_fee=Decimal("5000.00"),
            generate_admission_invoice=False,
            books=BookSelectionInput(mode="individual", book_ids=[math.id]),
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    assert book_only.invoice is not None
    assert book_only.invoice.total_amount == Decimal("400.00")
    assert [item.fee_type_code for item in book_only.invoice.items] == ["BOOKS"]

    excluded_all = admit_student(
        AdmissionCreateRequest(
            full_name="No Charge Student",
            father_name="Parent",
            admission_date=date(2026, 4, 7),
            class_id=class_five.id,
            monthly_fee=Decimal("2000.00"),
            admission_fee=Decimal("0.00"),
            generate_admission_invoice=True,
            books=BookSelectionInput(
                mode="package",
                package_id=package.id,
                excluded_book_ids=[math.id, english.id],
            ),
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    assert excluded_all.invoice is None


def test_at08_at10_at11_payment_and_db_immutability_triggers(db_session: Session) -> None:
    make_academic_year(db_session)
    adm = make_student(
        db_session,
        admission_fee="5000.00",
        generate_admission_invoice=True,
    )
    assert adm.invoice is not None

    # AT-08: Pay issued invoice
    pay_res = pay_invoice(
        adm.invoice.id,
        PaymentCreateRequest(payment_method="cash"),
        DEFAULT_CTX,
        session=db_session,
    )
    assert pay_res.payment.receipt_no.startswith("RCT-")
    assert pay_res.payment.amount_paid == Decimal("5000.00")
    assert pay_res.invoice.status == "paid"

    # AT-10: Inserting wrong payment amount directly in SQL is rejected by composite FK
    adm2 = make_student(
        db_session,
        full_name="Student Two",
        admission_fee="4000.00",
        generate_admission_invoice=True,
    )
    assert adm2.invoice is not None
    db_session.commit()
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                """
                INSERT INTO payments (invoice_id, receipt_no, amount_paid, payment_method)
                VALUES (:inv_id, 'RCT-BAD-1', 100.00, 'cash')
                """
            ),
            {"inv_id": adm2.invoice.id},
        )
        db_session.flush()
    db_session.rollback()

    # AT-11: Updating issued invoice header or items directly in SQL is rejected
    with pytest.raises((InternalError, ProgrammingError), match="INVOICE_IMMUTABLE"):
        db_session.execute(
            text("UPDATE fee_invoices SET total_amount = 999.00 WHERE id = :id"),
            {"id": adm2.invoice.id},
        )
        db_session.flush()
    db_session.rollback()

    with pytest.raises((InternalError, ProgrammingError), match="INVOICE_IMMUTABLE"):
        db_session.execute(
            text("UPDATE fee_invoice_items SET unit_price = 10.00 WHERE invoice_id = :id"),
            {"id": adm2.invoice.id},
        )
        db_session.flush()
    db_session.rollback()


def test_at13_cancel_and_reissue_monthly_invoice(db_session: Session) -> None:
    make_academic_year(db_session)
    adm = make_student(db_session, monthly_fee="2500.00")

    draft = create_invoice_draft(
        InvoicePreviewRequest(
            enrollment_id=adm.enrollment.id,
            invoice_date=date(2026, 11, 1),
            monthly_fee=MonthlyFeeSelection(month=11, year=2026),
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    issued = issue_invoice(draft.id, DEFAULT_CTX, session=db_session)
    cancelled = cancel_invoice(
        issued.id, CancelInvoiceRequest(reason="Wrong fee amount"), DEFAULT_CTX, session=db_session
    )
    assert cancelled.status == "cancelled"

    # Re-issue for same month & enrollment succeeds with a NEW unique invoice number
    draft2 = create_invoice_draft(
        InvoicePreviewRequest(
            enrollment_id=adm.enrollment.id,
            invoice_date=date(2026, 11, 2),
            monthly_fee=MonthlyFeeSelection(month=11, year=2026),
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    issued2 = issue_invoice(draft2.id, DEFAULT_CTX, session=db_session)
    assert issued2.invoice_no != issued.invoice_no
    assert issued2.status == "issued"


def test_at14_at15_attendance_upsert_and_left_student_rejected(db_session: Session) -> None:
    make_academic_year(db_session)
    clock.set_clock_override(datetime(2026, 5, 10, 9, 0, tzinfo=UTC))
    adm1 = make_student(db_session, full_name="Active One", class_order=5)
    adm2 = make_student(db_session, full_name="Leaving Two", class_order=5)

    # AT-14: save twice with changes -> single row, latest value kept
    save_student_attendance(
        StudentAttendanceSaveRequest(
            class_id=adm1.enrollment.class_id,
            attendance_date=date(2026, 5, 10),
            records=[
                StudentAttendanceMarkInput(enrollment_id=adm1.enrollment.id, status="present")
            ],
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    save_student_attendance(
        StudentAttendanceSaveRequest(
            class_id=adm1.enrollment.class_id,
            attendance_date=date(2026, 5, 10),
            records=[
                StudentAttendanceMarkInput(
                    enrollment_id=adm1.enrollment.id, status="late", remarks="Bus delayed"
                )
            ],
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    row_count = db_session.execute(
        text("SELECT COUNT(*), MAX(status) FROM student_attendance WHERE enrollment_id = :eid"),
        {"eid": adm1.enrollment.id},
    ).one()
    assert row_count[0] == 1
    assert row_count[1] == "late"

    # AT-15: mark left student -> ENROLLMENT_NOT_ACTIVE
    change_student_status(
        adm2.student.id,
        StudentStatusChangeRequest(status="left"),
        DEFAULT_CTX,
        session=db_session,
    )
    with pytest.raises(DomainError) as exc:
        save_student_attendance(
            StudentAttendanceSaveRequest(
                class_id=adm2.enrollment.class_id,
                attendance_date=date(2026, 5, 10),
                records=[
                    StudentAttendanceMarkInput(enrollment_id=adm2.enrollment.id, status="present")
                ],
            ),
            DEFAULT_CTX,
            session=db_session,
        )
    assert exc.value.code == "ENROLLMENT_NOT_ACTIVE"


def test_at16_at17_promotion_and_academic_year_switch(db_session: Session) -> None:
    y1 = make_academic_year(
        db_session,
        year_name="2026-2027",
        start_date=date(2026, 4, 1),
        end_date=date(2027, 3, 31),
        is_current=True,
    )
    y2 = create_academic_year(
        AcademicYearCreate(
            year_name="2027-2028",
            start_date=date(2027, 4, 1),
            end_date=date(2028, 3, 31),
            is_current=False,
        ),
        DEFAULT_CTX,
        session=db_session,
    )

    s_promote = make_student(db_session, full_name="Promote Kid", class_order=4)
    s_repeat = make_student(db_session, full_name="Repeat Kid", class_order=4)
    s_leave = make_student(db_session, full_name="Leave Kid", class_order=4)
    s_grad = make_student(db_session, full_name="Senior Kid", class_order=10)

    preview = preview_promotion(y2.id, from_year_id=y1.id, session=db_session)
    assert len(preview.items) == 4

    cls5 = get_class_by_order(db_session, 5)
    commit_req = PromotionCommitRequest(
        from_year_id=y1.id,
        items=[
            PromotionCommitItem(
                student_id=s_promote.student.id, action="promote", target_class_id=cls5.id
            ),
            PromotionCommitItem(student_id=s_repeat.student.id, action="repeat"),
            PromotionCommitItem(student_id=s_leave.student.id, action="left"),
            PromotionCommitItem(student_id=s_grad.student.id, action="graduate"),
        ],
    )
    res1 = commit_promotion(y2.id, commit_req, DEFAULT_CTX, session=db_session)
    assert res1.promoted == 1
    assert res1.repeated == 1
    assert res1.left == 1
    assert res1.graduated == 1
    assert res1.skipped == []

    # Re-running skips already enrolled / processed students
    res2 = commit_promotion(y2.id, commit_req, DEFAULT_CTX, session=db_session)
    assert len(res2.skipped) == 4

    # AT-17: Set current year -> strictly one current year
    set_current_academic_year(y2.id, DEFAULT_CTX, session=db_session)
    curr_count = db_session.execute(
        text("SELECT COUNT(*) FROM academic_years WHERE is_current = true")
    ).scalar()
    assert curr_count == 1


def test_promotion_uses_configured_order_and_skips_inactive_classes(db_session: Session) -> None:
    source_year = make_academic_year(db_session)
    target_year = create_academic_year(
        AcademicYearCreate(
            year_name="2027-2028",
            start_date=date(2027, 4, 1),
            end_date=date(2028, 3, 31),
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    junior = create_class(
        SchoolClassCreate(class_name="Junior Stage", sort_order=14),
        DEFAULT_CTX,
        session=db_session,
    )
    senior = create_class(
        SchoolClassCreate(class_name="Senior Stage", sort_order=15),
        DEFAULT_CTX,
        session=db_session,
    )
    class_ten_student = make_student(db_session, full_name="Class Ten Student", class_order=10)
    junior_student = admit_student(
        AdmissionCreateRequest(
            full_name="Junior Stage Student",
            father_name="Parent",
            admission_date=date(2026, 4, 6),
            class_id=junior.id,
            monthly_fee=Decimal("2000.00"),
            admission_fee=Decimal("0.00"),
            generate_admission_invoice=False,
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    senior_student = admit_student(
        AdmissionCreateRequest(
            full_name="Senior Stage Student",
            father_name="Parent",
            admission_date=date(2026, 4, 7),
            class_id=senior.id,
            monthly_fee=Decimal("2000.00"),
            admission_fee=Decimal("0.00"),
            generate_admission_invoice=False,
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    preview = preview_promotion(
        target_year.id,
        from_year_id=source_year.id,
        session=db_session,
    )
    by_student = {item.student_id: item for item in preview.items}
    class_ten_item = by_student[class_ten_student.student.id]
    junior_item = by_student[junior_student.student.id]
    senior_item = by_student[senior_student.student.id]
    assert class_ten_item.proposed_class_id == junior.id
    assert junior_item.proposed_class_id == senior.id
    assert senior_item.proposed_action == "graduate"


def test_cross_class_book_in_package_rejected_by_db(db_session: Session) -> None:
    yr = make_academic_year(db_session)
    cls5 = get_class_by_order(db_session, 5)
    cls6 = get_class_by_order(db_session, 6)
    b6 = make_book(db_session, cls6.id, "Class 6 Math", "500.00")
    pkg5 = make_package(db_session, cls5.id, yr.id, "Class 5 Pkg", "1000.00", [])

    with pytest.raises(DomainError) as exc:
        replace_package_items(
            pkg5.id,
            BookPackageItemsUpdate(book_ids=[b6.id]).book_ids,
            DEFAULT_CTX,
            session=db_session,
        )
    assert exc.value.code == "BOOK_WRONG_CLASS"


def test_at18_at19_reports_and_student_search(db_session: Session) -> None:
    yr = make_academic_year(db_session)
    clock.set_clock_override(datetime(2026, 11, 5, 10, 0, tzinfo=UTC))
    cls5 = get_class_by_order(db_session, 5)
    b1 = make_book(db_session, cls5.id, "Science", "450.00")
    s1 = make_student(db_session, full_name="Hamza Ali", father_name="Tariq Mehmood", class_order=5)

    # AT-19 search
    assert list_students(q="Hamza", session=db_session).total == 1
    assert list_students(q="Tariq", session=db_session).total == 1
    assert list_students(q="0300123", session=db_session).total == 1
    assert list_students(q=s1.student.admission_no, session=db_session).total == 1
    assert list_students(class_id=cls5.id, status="active", session=db_session).total == 1

    # Invoice + Payment -> verify AT-18 reports
    draft = create_invoice_draft(
        InvoicePreviewRequest(
            enrollment_id=s1.enrollment.id,
            invoice_date=date(2026, 11, 5),
            monthly_fee=MonthlyFeeSelection(month=11, year=2026),
            books=BookSelectionInput(mode="individual", book_ids=[b1.id]),
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    issued = issue_invoice(draft.id, DEFAULT_CTX, session=db_session)
    out_rep = get_outstanding_report(session=db_session)
    assert out_rep.total_count == 1
    assert out_rep.total_outstanding == Decimal("2450.00")

    pay_invoice(
        issued.id, PaymentCreateRequest(payment_method="cash"), DEFAULT_CTX, session=db_session
    )
    col_rep = get_fee_collection_report(
        granularity="daily",
        from_date=date(2026, 11, 1),
        to_date=date(2026, 11, 30),
        session=db_session,
    )
    assert col_rep.grand_total == Decimal("2450.00")

    book_rep = get_book_sales_report(
        from_date=date(2026, 11, 1), to_date=date(2026, 11, 30), session=db_session
    )
    assert book_rep.grand_total == Decimal("450.00")

    independent_payment_total = db_session.execute(
        text(
            """
            SELECT COALESCE(SUM(amount_paid), 0)
            FROM payments
            WHERE payment_date::date BETWEEN '2026-11-01' AND '2026-11-30'
            """
        )
    ).scalar()
    assert col_rep.grand_total == Decimal(str(independent_payment_total))

    independent_outstanding_total = db_session.execute(
        text("SELECT COALESCE(SUM(total_amount), 0) FROM fee_invoices WHERE status = 'issued'")
    ).scalar()
    assert independent_outstanding_total == Decimal("0.00")
    assert yr.id > 0


def test_package_book_sales_excluded_books_do_not_duplicate_total(db_session: Session) -> None:
    clock.set_clock_override(datetime(2026, 11, 5, 10, 0, tzinfo=UTC))
    yr = make_academic_year(db_session)
    cls5 = get_class_by_order(db_session, 5)
    math_b = make_book(db_session, cls5.id, "Math", "400.00")
    eng_b = make_book(db_session, cls5.id, "English", "350.00")
    sci_b = make_book(db_session, cls5.id, "Science", "500.00")
    pkg = make_package(
        db_session,
        cls5.id,
        yr.id,
        "Class 5 Package",
        "1000.00",
        [math_b.id, eng_b.id, sci_b.id],
    )
    student = make_student(db_session, class_order=5, monthly_fee="2000.00")

    draft = create_invoice_draft(
        InvoicePreviewRequest(
            enrollment_id=student.enrollment.id,
            invoice_date=date(2026, 11, 5),
            books=BookSelectionInput(
                mode="package",
                package_id=pkg.id,
                excluded_book_ids=[math_b.id, eng_b.id],
            ),
        ),
        DEFAULT_CTX,
        session=db_session,
    )
    issued = issue_invoice(draft.id, DEFAULT_CTX, session=db_session)
    pay_invoice(
        issued.id,
        PaymentCreateRequest(payment_method="cash"),
        DEFAULT_CTX,
        session=db_session,
    )

    report = get_book_sales_report(
        from_date=date(2026, 11, 1),
        to_date=date(2026, 11, 30),
        session=db_session,
    )
    package_row = next(row for row in report.rows if row.item_kind == "package")
    assert package_row.quantity_sold == 1
    assert package_row.total_amount == Decimal("250.00")
    assert package_row.excluded_books_summary == "English, Math"
    assert report.grand_total == Decimal("250.00")


def test_at12_monthly_generation_idempotent(db_session: Session) -> None:
    make_academic_year(db_session)
    clock.set_clock_override(datetime(2026, 11, 1, 9, 0, tzinfo=UTC))
    make_student(db_session, full_name="Student A", monthly_fee="2000.00")
    make_student(db_session, full_name="Student B", monthly_fee="0.00")

    dry = generate_monthly_invoices(
        MonthlyGenerateRequest(month=11, year=2026, dry_run=True),
        DEFAULT_CTX,
        session=db_session,
    )
    assert dry.would_create == 1
    assert dry.skipped_zero_fee == 1

    run1 = generate_monthly_invoices(
        MonthlyGenerateRequest(month=11, year=2026, dry_run=False),
        DEFAULT_CTX,
        session=db_session,
    )
    assert run1.created == 1

    run2 = generate_monthly_invoices(
        MonthlyGenerateRequest(month=11, year=2026, dry_run=False),
        DEFAULT_CTX,
        session=db_session,
    )
    assert run2.created == 0
    assert run2.skipped_existing == 1
