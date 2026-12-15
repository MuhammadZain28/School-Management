from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import delete, func, or_, select, text
from sqlalchemy.orm import Session, selectinload

from app.core import clock
from app.core.db import get_session_factory, unit_of_work
from app.core.deps import ActionContext, write_audit_log
from app.core.errors import ConflictError, DomainError, NotFoundError
from app.core.money import ZERO, quantize_2dp
from app.core.sequences import next_number
from app.modules.academic.models import AcademicYear, SchoolClass
from app.modules.books.models import Book, BookPackage, BookPackageItem
from app.modules.fees.calculator import (
    BookBreakdownOutput,
    BookSelection,
    BookSelectionIndividual,
    BookSelectionNone,
    BookSelectionPackage,
    BookSnapshot,
    CalculatedLine,
    CustomChargeInput,
    EnrollmentSnapshot,
    InvoiceCalculationInput,
    InvoiceCalculationResult,
    MonthlyFeeInput,
    PackageSnapshot,
    calculate_invoice,
)
from app.modules.fees.models import (
    FeeInvoice,
    FeeInvoiceItem,
    FeeType,
    InvoiceItemExcludedBook,
    Payment,
)
from app.modules.fees.schemas import (
    BookBreakdownRead,
    BookSelectionInput,
    CancelInvoiceRequest,
    ExcludedBookRead,
    FeeTypeCreate,
    FeeTypeUpdate,
    InvoiceDetailRead,
    InvoiceItemRead,
    InvoiceListResponse,
    InvoicePreviewRequest,
    InvoicePreviewResponse,
    InvoiceSummaryRead,
    MonthlyGenerateRequest,
    MonthlyGenerateResponse,
    PaymentCreateRequest,
    PaymentDetailRead,
    PaymentListItemRead,
    PaymentListResponse,
    PaymentRead,
    PreviewLineRead,
)
from app.modules.settings.service import get_settings
from app.modules.students.models import Student, StudentEnrollment


def list_fee_types(active_only: bool = False, session: Session | None = None) -> list[FeeType]:
    with unit_of_work(session) as db:
        stmt = select(FeeType).order_by(FeeType.id)
        if active_only:
            stmt = stmt.where(FeeType.is_active.is_(True))
        return list(db.scalars(stmt).all())


def create_fee_type(
    payload: FeeTypeCreate, ctx: ActionContext, session: Session | None = None
) -> FeeType:
    with unit_of_work(session) as db:
        ft = FeeType(
            name=payload.name.strip(),
            code=payload.code.strip().upper(),
            frequency=payload.frequency,
            is_active=True,
        )
        db.add(ft)
        db.flush()
        write_audit_log(db, ctx, action="fee_type.create", entity_type="fee_types", entity_id=ft.id)
        return ft


def update_fee_type(
    fee_type_id: int,
    payload: FeeTypeUpdate,
    ctx: ActionContext,
    session: Session | None = None,
) -> FeeType:
    with unit_of_work(session) as db:
        ft = db.get(FeeType, fee_type_id)
        if ft is None:
            raise NotFoundError(f"Fee type {fee_type_id} not found.")
        if payload.name is not None:
            ft.name = payload.name.strip()
        if payload.frequency is not None:
            ft.frequency = payload.frequency
        if payload.is_active is not None:
            ft.is_active = payload.is_active
        write_audit_log(db, ctx, action="fee_type.update", entity_type="fee_types", entity_id=ft.id)
        db.flush()
        return ft


def _load_calculation_input(
    db: Session,
    payload: InvoicePreviewRequest,
    exclude_invoice_id: int | None = None,
) -> InvoiceCalculationInput:
    row = db.execute(
        select(StudentEnrollment, Student)
        .join(Student, Student.id == StudentEnrollment.student_id)
        .where(StudentEnrollment.id == payload.enrollment_id)
    ).first()
    if row is None:
        raise NotFoundError(f"Enrollment {payload.enrollment_id} not found.")
    enrollment, student = row

    app_cfg = get_settings(session=db)
    inv_date = payload.invoice_date or clock.today(app_cfg.school_timezone)

    enrollment_snap = EnrollmentSnapshot(
        enrollment_id=enrollment.id,
        student_id=student.id,
        student_status=student.status,
        enrollment_status=enrollment.status,
        class_id=enrollment.class_id,
        academic_year_id=enrollment.academic_year_id,
        monthly_fee=quantize_2dp(enrollment.monthly_fee),
    )

    all_books_rows = list(db.scalars(select(Book)).all())
    all_books_by_id = {
        b.id: BookSnapshot(
            book_id=b.id,
            class_id=b.class_id,
            book_name=b.book_name,
            individual_price=quantize_2dp(b.individual_price),
            is_active=b.is_active,
        )
        for b in all_books_rows
    }

    pkg_snap: PackageSnapshot | None = None
    books_sel: BookSelection
    if payload.books.mode == "package":
        if payload.books.package_id is None:
            raise DomainError(
                code="VALIDATION_ERROR",
                message="package_id is required when books mode is 'package'.",
                details={"fields": [{"path": "books.package_id", "message": "Required"}]},
            )
        pkg = db.scalar(
            select(BookPackage)
            .options(selectinload(BookPackage.items).selectinload(BookPackageItem.book))
            .where(BookPackage.id == payload.books.package_id)
        )
        if pkg is not None:
            pkg_books = {
                item.book.id: BookSnapshot(
                    book_id=item.book.id,
                    class_id=item.book.class_id,
                    book_name=item.book.book_name,
                    individual_price=quantize_2dp(item.book.individual_price),
                    is_active=item.book.is_active,
                )
                for item in pkg.items
            }
            pkg_snap = PackageSnapshot(
                package_id=pkg.id,
                class_id=pkg.class_id,
                academic_year_id=pkg.academic_year_id,
                package_name=pkg.package_name,
                package_price=quantize_2dp(pkg.package_price),
                is_active=pkg.is_active,
                books=pkg_books,
            )
        books_sel = BookSelectionPackage(
            package_id=payload.books.package_id,
            excluded_book_ids=tuple(payload.books.excluded_book_ids),
        )
    elif payload.books.mode == "individual":
        books_sel = BookSelectionIndividual(book_ids=tuple(payload.books.book_ids))
    else:
        books_sel = BookSelectionNone()

    # Existing non-cancelled invoices on this enrollment for R6 double-charge warning
    existing_items_stmt = (
        select(FeeInvoiceItem.book_id, FeeInvoiceItem.package_id)
        .join(FeeInvoice, FeeInvoice.id == FeeInvoiceItem.invoice_id)
        .where(
            FeeInvoice.enrollment_id == enrollment.id,
            FeeInvoice.status != "cancelled",
        )
    )
    if exclude_invoice_id is not None:
        existing_items_stmt = existing_items_stmt.where(FeeInvoice.id != exclude_invoice_id)
    existing_items = db.execute(existing_items_stmt).all()
    already_book_ids: set[int] = set()
    already_pkg_ids: set[int] = set()
    for b_id, p_id in existing_items:
        if b_id is not None:
            already_book_ids.add(b_id)
        if p_id is not None:
            already_pkg_ids.add(p_id)

    return InvoiceCalculationInput(
        enrollment=enrollment_snap,
        invoice_date=inv_date,
        default_due_days=app_cfg.fees_default_due_days,
        due_date=payload.due_date,
        monthly_fee=(
            MonthlyFeeInput(month=payload.monthly_fee.month, year=payload.monthly_fee.year)
            if payload.monthly_fee
            else None
        ),
        paper_money=quantize_2dp(payload.paper_money) if payload.paper_money is not None else None,
        custom_charges=tuple(
            CustomChargeInput(
                description=c.description,
                quantity=c.quantity,
                unit_price=quantize_2dp(c.unit_price),
            )
            for c in payload.custom_charges
        ),
        books=books_sel,
        package_snapshot=pkg_snap,
        all_books_by_id=all_books_by_id,
        already_invoiced_book_ids=frozenset(already_book_ids),
        already_invoiced_package_ids=frozenset(already_pkg_ids),
    )


def _to_preview_response(res: InvoiceCalculationResult) -> InvoicePreviewResponse:
    bd: BookBreakdownOutput = res.book_breakdown
    return InvoicePreviewResponse(
        lines=[
            PreviewLineRead(
                fee_type_code=line.fee_type_code,
                description=line.description,
                quantity=line.quantity,
                unit_price=line.unit_price,
                amount=line.amount,
                list_price=line.list_price,
                book_id=line.book_id,
                package_id=line.package_id,
                excluded_books=[
                    ExcludedBookRead(
                        book_id=ex.book_id,
                        book_name=ex.book_name,
                        deducted_amount=ex.deducted_amount,
                    )
                    for ex in line.excluded_books
                ],
            )
            for line in res.lines
        ],
        warnings=list(res.warnings),
        total_amount=res.total_amount,
        billing_month=res.billing_month,
        billing_year=res.billing_year,
        due_date=res.due_date,
        book_breakdown=BookBreakdownRead(
            mode=bd.mode,
            package_id=bd.package_id,
            package_name=bd.package_name,
            list_price=bd.list_price,
            deductions=bd.deductions,
            final_charge=bd.final_charge,
            exclusions=[
                ExcludedBookRead(
                    book_id=ex.book_id,
                    book_name=ex.book_name,
                    deducted_amount=ex.deducted_amount,
                )
                for ex in bd.exclusions
            ],
        ),
    )


def preview_invoice(
    payload: InvoicePreviewRequest, session: Session | None = None
) -> InvoicePreviewResponse:
    with unit_of_work(session) as db:
        calc_in = _load_calculation_input(db, payload)
        res = calculate_invoice(calc_in)
        return _to_preview_response(res)


def _persist_invoice_lines(
    db: Session,
    invoice: FeeInvoice,
    calc: InvoiceCalculationResult,
) -> None:
    fee_types = {ft.code: ft.id for ft in db.scalars(select(FeeType)).all()}
    for line in calc.lines:
        ft_id = fee_types.get(line.fee_type_code)
        if ft_id is None:
            raise NotFoundError(f"Fee type code '{line.fee_type_code}' not found.")
        item = FeeInvoiceItem(
            invoice_id=invoice.id,
            fee_type_id=ft_id,
            description=line.description,
            quantity=line.quantity,
            unit_price=line.unit_price,
            list_price=line.list_price,
            book_id=line.book_id,
            package_id=line.package_id,
        )
        db.add(item)
        db.flush()
        for ex in line.excluded_books:
            db.add(
                InvoiceItemExcludedBook(
                    invoice_item_id=item.id,
                    book_id=ex.book_id,
                    book_name=ex.book_name,
                    deducted_amount=ex.deducted_amount,
                )
            )
    db.flush()


def create_invoice_draft(
    payload: InvoicePreviewRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> InvoiceDetailRead:
    with unit_of_work(session) as db:
        calc_in = _load_calculation_input(db, payload)
        calc = calculate_invoice(calc_in)

        invoice_no = next_number(db, "invoice", calc_in.invoice_date)
        invoice = FeeInvoice(
            invoice_no=invoice_no,
            student_id=calc_in.enrollment.student_id,
            enrollment_id=calc_in.enrollment.enrollment_id,
            invoice_type="regular",
            invoice_date=calc_in.invoice_date,
            due_date=calc.due_date,
            billing_month=calc.billing_month,
            billing_year=calc.billing_year,
            status="draft",
            total_amount=calc.total_amount,
            notes=payload.notes.strip() if payload.notes else None,
            voice_command_id=ctx.voice_command_id,
        )
        db.add(invoice)
        db.flush()
        _persist_invoice_lines(db, invoice, calc)

        write_audit_log(
            db,
            ctx,
            action="invoice.create_draft",
            entity_type="fee_invoices",
            entity_id=invoice.id,
            details={"invoice_no": invoice.invoice_no, "total": f"{calc.total_amount:.2f}"},
        )
        return get_invoice_detail(invoice.id, session=db)


def create_admission_invoice_in_tx(
    db: Session,
    *,
    student_id: int,
    enrollment_id: int,
    admission_fee: Decimal,
    invoice_date: date,
    books: BookSelectionInput,
    ctx: ActionContext,
) -> FeeInvoice | None:
    """Create and immediately issue an admission invoice inside an active transaction."""
    amount = quantize_2dp(admission_fee)
    calc_in = _load_calculation_input(
        db,
        InvoicePreviewRequest(
            enrollment_id=enrollment_id,
            invoice_date=invoice_date,
            books=books,
        ),
    )
    book_calculation = calculate_invoice(calc_in, allow_empty=True)
    lines = list(book_calculation.lines)
    if amount > ZERO:
        admission_ft = db.scalar(select(FeeType).where(FeeType.code == "ADMISSION"))
        if admission_ft is None:
            raise NotFoundError("ADMISSION fee type is not configured.")
        lines.insert(
            0,
            CalculatedLine(
                fee_type_code="ADMISSION",
                description="Admission Fee",
                quantity=1,
                unit_price=amount,
                amount=amount,
            ),
        )

    total_amount = quantize_2dp(amount + book_calculation.total_amount)
    if total_amount <= ZERO:
        return None
    invoice_no = next_number(db, "invoice", invoice_date)

    # Insert as draft first so items trigger allows inserting the line, then issue.
    invoice = FeeInvoice(
        invoice_no=invoice_no,
        student_id=student_id,
        enrollment_id=enrollment_id,
        invoice_type="admission",
        invoice_date=invoice_date,
        due_date=book_calculation.due_date,
        billing_month=None,
        billing_year=None,
        status="draft",
        total_amount=total_amount,
        voice_command_id=ctx.voice_command_id,
    )
    db.add(invoice)
    db.flush()

    calculation = InvoiceCalculationResult(
        lines=tuple(lines),
        warnings=book_calculation.warnings,
        total_amount=total_amount,
        billing_month=None,
        billing_year=None,
        due_date=book_calculation.due_date,
        book_breakdown=book_calculation.book_breakdown,
    )
    _persist_invoice_lines(db, invoice, calculation)

    invoice.status = "issued"
    invoice.issued_at = clock.now()
    db.flush()

    write_audit_log(
        db,
        ctx,
        action="invoice.issue",
        entity_type="fee_invoices",
        entity_id=invoice.id,
        details={
            "invoice_no": invoice.invoice_no,
            "invoice_type": "admission",
            "total": f"{total_amount:.2f}",
        },
    )
    return invoice


def update_invoice_draft(
    invoice_id: int,
    payload: InvoicePreviewRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> InvoiceDetailRead:
    with unit_of_work(session) as db:
        invoice = db.scalar(select(FeeInvoice).where(FeeInvoice.id == invoice_id).with_for_update())
        if invoice is None:
            raise NotFoundError(f"Invoice {invoice_id} not found.")
        if invoice.status != "draft":
            raise DomainError(
                code="INVOICE_IMMUTABLE",
                message=f"Only draft invoices can be edited (status is '{invoice.status}').",
                status_code=409,
            )

        calc_in = _load_calculation_input(db, payload, exclude_invoice_id=invoice.id)
        if calc_in.enrollment.enrollment_id != invoice.enrollment_id:
            raise ConflictError(
                code="CONFLICT",
                message="Cannot change the enrollment of an existing draft invoice.",
            )

        calc = calculate_invoice(calc_in)

        existing_item_ids = list(
            db.scalars(
                select(FeeInvoiceItem.id).where(FeeInvoiceItem.invoice_id == invoice.id)
            ).all()
        )
        if existing_item_ids:
            db.execute(
                delete(InvoiceItemExcludedBook).where(
                    InvoiceItemExcludedBook.invoice_item_id.in_(existing_item_ids)
                )
            )
            db.execute(delete(FeeInvoiceItem).where(FeeInvoiceItem.invoice_id == invoice.id))
            db.flush()

        invoice.invoice_date = calc_in.invoice_date
        invoice.due_date = calc.due_date
        invoice.billing_month = calc.billing_month
        invoice.billing_year = calc.billing_year
        invoice.total_amount = calc.total_amount
        invoice.notes = payload.notes.strip() if payload.notes else None
        _persist_invoice_lines(db, invoice, calc)

        write_audit_log(
            db,
            ctx,
            action="invoice.update_draft",
            entity_type="fee_invoices",
            entity_id=invoice.id,
            details={"total": f"{calc.total_amount:.2f}"},
        )
        return get_invoice_detail(invoice.id, session=db)


def issue_invoice(
    invoice_id: int,
    ctx: ActionContext,
    session: Session | None = None,
) -> InvoiceDetailRead:
    with unit_of_work(session) as db:
        invoice = db.scalar(
            select(FeeInvoice)
            .options(selectinload(FeeInvoice.items).selectinload(FeeInvoiceItem.excluded_books))
            .where(FeeInvoice.id == invoice_id)
            .with_for_update()
        )
        if invoice is None:
            raise NotFoundError(f"Invoice {invoice_id} not found.")
        if invoice.status != "draft":
            raise DomainError(
                code="INVOICE_IMMUTABLE",
                message=f"Invoice {invoice.invoice_no} is already '{invoice.status}'.",
                status_code=409,
            )

        enrollment = db.get(StudentEnrollment, invoice.enrollment_id)
        student = db.get(Student, invoice.student_id)
        if enrollment is None or student is None:
            raise NotFoundError("Enrollment or student not found.")
        if student.status != "active":
            raise DomainError("STUDENT_NOT_ACTIVE", "Student is not active.")
        if enrollment.status != "active":
            raise DomainError("ENROLLMENT_NOT_ACTIVE", "Enrollment is not active.")

        if not invoice.items:
            raise DomainError(
                "INVOICE_TOTAL_NOT_POSITIVE",
                "Cannot issue an invoice with no line items.",
            )

        # Revalidate authoritative prices for package/book lines at issue time
        total = ZERO
        for item in invoice.items:
            if item.package_id is not None:
                pkg = db.scalar(
                    select(BookPackage)
                    .options(selectinload(BookPackage.items).selectinload(BookPackageItem.book))
                    .where(BookPackage.id == item.package_id)
                )
                if pkg is None or not pkg.is_active:
                    raise DomainError(
                        "NOT_FOUND", "Referenced book package is unavailable.", status_code=422
                    )
                pkg_books = {bi.book.id: bi.book for bi in pkg.items}
                deductions = ZERO
                for ex in item.excluded_books:
                    b = pkg_books.get(ex.book_id)
                    if b is None:
                        raise DomainError(
                            "BOOK_NOT_IN_PACKAGE", f"Book {ex.book_id} is not in package."
                        )
                    ex.book_name = b.book_name
                    ex.deducted_amount = quantize_2dp(b.individual_price)
                    deductions = quantize_2dp(deductions + ex.deducted_amount)
                pkg_price = quantize_2dp(pkg.package_price)
                if deductions > pkg_price:
                    raise DomainError(
                        "BOOK_DEDUCTION_EXCEEDS_PACKAGE",
                        "Excluded books exceed the package price.",
                    )
                item.list_price = pkg_price
                item.unit_price = quantize_2dp(pkg_price - deductions)
            elif item.book_id is not None:
                book = db.get(Book, item.book_id)
                if book is None or not book.is_active:
                    raise DomainError(
                        "NOT_FOUND", "Referenced book is unavailable.", status_code=422
                    )
                if book.class_id != enrollment.class_id:
                    raise DomainError("BOOK_WRONG_CLASS", "Book belongs to another class.")
                item.unit_price = quantize_2dp(book.individual_price)
                item.description = book.book_name

            line_amt = quantize_2dp(item.unit_price * item.quantity)
            total = quantize_2dp(total + line_amt)

        if total <= ZERO:
            raise DomainError(
                "INVOICE_TOTAL_NOT_POSITIVE",
                "Invoice total must be greater than zero.",
            )

        db.flush()
        invoice.total_amount = total
        invoice.status = "issued"
        invoice.issued_at = clock.now()
        db.flush()

        write_audit_log(
            db,
            ctx,
            action="invoice.issue",
            entity_type="fee_invoices",
            entity_id=invoice.id,
            details={"invoice_no": invoice.invoice_no, "total": f"{total:.2f}"},
        )
        return get_invoice_detail(invoice.id, session=db)


def cancel_invoice(
    invoice_id: int,
    payload: CancelInvoiceRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> InvoiceDetailRead:
    reason = payload.reason.strip()
    if not reason:
        raise DomainError(
            code="VALIDATION_ERROR",
            message="Cancellation reason is required.",
            details={"fields": [{"path": "reason", "message": "Required"}]},
        )

    with unit_of_work(session) as db:
        invoice = db.scalar(select(FeeInvoice).where(FeeInvoice.id == invoice_id).with_for_update())
        if invoice is None:
            raise NotFoundError(f"Invoice {invoice_id} not found.")
        if invoice.status != "issued":
            raise DomainError(
                code="INVALID_STATUS_TRANSITION",
                message=f"Only issued invoices can be cancelled (current status: '{invoice.status}').",
                status_code=422 if invoice.status == "draft" else 409,
            )

        invoice.status = "cancelled"
        invoice.cancelled_at = clock.now()
        invoice.cancel_reason = reason
        db.flush()

        write_audit_log(
            db,
            ctx,
            action="invoice.cancel",
            entity_type="fee_invoices",
            entity_id=invoice.id,
            details={"invoice_no": invoice.invoice_no, "reason": reason},
        )
        return get_invoice_detail(invoice.id, session=db)


def pay_invoice(
    invoice_id: int,
    payload: PaymentCreateRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> PaymentDetailRead:
    with unit_of_work(session) as db:
        invoice = db.scalar(select(FeeInvoice).where(FeeInvoice.id == invoice_id).with_for_update())
        if invoice is None:
            raise NotFoundError(f"Invoice {invoice_id} not found.")
        if invoice.status == "paid":
            raise ConflictError(
                code="INVOICE_ALREADY_PAID",
                message=f"Invoice {invoice.invoice_no} has already been paid.",
            )
        if invoice.status != "issued" or invoice.total_amount is None:
            raise DomainError(
                code="INVOICE_NOT_PAYABLE",
                message=f"Invoice {invoice.invoice_no} cannot be paid in status '{invoice.status}'.",
            )

        total_amount = quantize_2dp(invoice.total_amount)
        if payload.amount_paid is not None and quantize_2dp(payload.amount_paid) != total_amount:
            raise DomainError(
                code="PAYMENT_AMOUNT_MISMATCH",
                message=f"Payment amount must equal invoice total ({total_amount:.2f}).",
                details={
                    "expected": f"{total_amount:.2f}",
                    "received": f"{quantize_2dp(payload.amount_paid):.2f}",
                },
            )

        pay_ts = clock.now()
        receipt_no = next_number(db, "receipt", clock.to_school_date(pay_ts))
        payment = Payment(
            invoice_id=invoice.id,
            receipt_no=receipt_no,
            amount_paid=total_amount,
            payment_method=payload.payment_method,
            payment_date=pay_ts,
            notes=payload.notes.strip() if payload.notes else None,
            voice_command_id=ctx.voice_command_id,
        )
        db.add(payment)
        db.flush()

        invoice.status = "paid"
        invoice.paid_at = pay_ts
        db.flush()

        write_audit_log(
            db,
            ctx,
            action="payment.create",
            entity_type="payments",
            entity_id=payment.id,
            details={
                "invoice_id": invoice.id,
                "invoice_no": invoice.invoice_no,
                "receipt_no": payment.receipt_no,
                "amount_paid": f"{total_amount:.2f}",
                "payment_method": payment.payment_method,
            },
        )
        return get_payment_detail(payment.id, session=db)


def generate_monthly_invoices(
    payload: MonthlyGenerateRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> MonthlyGenerateResponse:
    app_cfg = get_settings(session=session)
    inv_date = clock.today(app_cfg.school_timezone)
    due_date = inv_date + timedelta(days=app_cfg.fees_default_due_days)

    with unit_of_work(session) as db:
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
            {"lock_key": f"monthly_generate_{payload.year}_{payload.month}"},
        )
        current_year = db.scalar(select(AcademicYear).where(AcademicYear.is_current.is_(True)))
        if current_year is None:
            raise DomainError(
                code="NO_CURRENT_ACADEMIC_YEAR",
                message="No current academic year is set.",
            )

        stmt = (
            select(StudentEnrollment, Student)
            .join(Student, Student.id == StudentEnrollment.student_id)
            .where(
                StudentEnrollment.academic_year_id == current_year.id,
                StudentEnrollment.status == "active",
                Student.status == "active",
            )
            .order_by(StudentEnrollment.class_id, Student.full_name)
        )
        if payload.class_ids:
            stmt = stmt.where(StudentEnrollment.class_id.in_(payload.class_ids))

        enrollments = db.execute(stmt).all()
        existing_enrollment_ids = set(
            db.scalars(
                select(FeeInvoice.enrollment_id).where(
                    FeeInvoice.billing_month == payload.month,
                    FeeInvoice.billing_year == payload.year,
                    FeeInvoice.status != "cancelled",
                )
            ).all()
        )

        skipped_existing = 0
        skipped_zero_fee = 0
        eligible: list[tuple[StudentEnrollment, Student]] = []
        for enrollment, student in enrollments:
            if enrollment.id in existing_enrollment_ids:
                skipped_existing += 1
                continue
            if quantize_2dp(enrollment.monthly_fee) <= ZERO:
                skipped_zero_fee += 1
                continue
            eligible.append((enrollment, student))

        if payload.dry_run:
            return MonthlyGenerateResponse(
                month=payload.month,
                year=payload.year,
                dry_run=True,
                created=0,
                would_create=len(eligible),
                skipped_existing=skipped_existing,
                skipped_zero_fee=skipped_zero_fee,
                invoice_ids=[],
            )

        fee_types = {ft.code: ft.id for ft in db.scalars(select(FeeType)).all()}
        monthly_ft_id = fee_types["MONTHLY"]
        paper_ft_id = fee_types["PAPER"]

        created_ids: list[int] = []
        paper_amt = quantize_2dp(payload.paper_money) if payload.paper_money is not None else None

        # Process in batches of 100 using separate commits when we own the session,
        # or within the caller's transaction if a session was passed.
        batch_size = 100
        for start in range(0, len(eligible), batch_size):
            batch = eligible[start : start + batch_size]

            def _write_batch(
                target_db: Session, rows: list[tuple[StudentEnrollment, Student]]
            ) -> None:
                for enrollment, student in rows:
                    calc_in = InvoiceCalculationInput(
                        enrollment=EnrollmentSnapshot(
                            enrollment_id=enrollment.id,
                            student_id=student.id,
                            student_status=student.status,
                            enrollment_status=enrollment.status,
                            class_id=enrollment.class_id,
                            academic_year_id=enrollment.academic_year_id,
                            monthly_fee=quantize_2dp(enrollment.monthly_fee),
                        ),
                        invoice_date=inv_date,
                        default_due_days=app_cfg.fees_default_due_days,
                        due_date=due_date,
                        monthly_fee=MonthlyFeeInput(month=payload.month, year=payload.year),
                        paper_money=paper_amt,
                    )
                    calc = calculate_invoice(calc_in)
                    invoice_no = next_number(target_db, "invoice", inv_date)
                    inv = FeeInvoice(
                        invoice_no=invoice_no,
                        student_id=student.id,
                        enrollment_id=enrollment.id,
                        invoice_type="regular",
                        invoice_date=inv_date,
                        due_date=calc.due_date,
                        billing_month=payload.month,
                        billing_year=payload.year,
                        status="draft",
                        total_amount=calc.total_amount,
                        voice_command_id=ctx.voice_command_id,
                    )
                    target_db.add(inv)
                    target_db.flush()
                    for line in calc.lines:
                        ft_id = monthly_ft_id if line.fee_type_code == "MONTHLY" else paper_ft_id
                        target_db.add(
                            FeeInvoiceItem(
                                invoice_id=inv.id,
                                fee_type_id=ft_id,
                                description=line.description,
                                quantity=line.quantity,
                                unit_price=line.unit_price,
                            )
                        )
                    target_db.flush()
                    created_ids.append(inv.id)

            if session is not None:
                _write_batch(db, batch)
            else:
                # Savepoint per batch inside the advisory-locked transaction
                with db.begin_nested():
                    _write_batch(db, batch)

        write_audit_log(
            db,
            ctx,
            action="invoice.monthly_generate",
            entity_type="fee_invoices",
            details={
                "month": payload.month,
                "year": payload.year,
                "created": len(created_ids),
                "skipped_existing": skipped_existing,
                "skipped_zero_fee": skipped_zero_fee,
            },
        )
        return MonthlyGenerateResponse(
            month=payload.month,
            year=payload.year,
            dry_run=False,
            created=len(created_ids),
            would_create=len(eligible),
            skipped_existing=skipped_existing,
            skipped_zero_fee=skipped_zero_fee,
            invoice_ids=created_ids,
        )


def _build_invoice_summary(
    inv: FeeInvoice,
    student: Student,
    school_class: SchoolClass,
    year: AcademicYear,
    roll_number: int | None = None,
) -> InvoiceSummaryRead:
    return InvoiceSummaryRead(
        id=inv.id,
        invoice_no=inv.invoice_no,
        student_id=inv.student_id,
        admission_no=student.admission_no,
        student_name=student.full_name,
        father_name=student.father_name,
        class_id=school_class.id,
        class_name=school_class.class_name,
        academic_year_id=year.id,
        year_name=year.year_name,
        enrollment_id=inv.enrollment_id,
        roll_number=roll_number,
        invoice_type=inv.invoice_type,  # type: ignore[arg-type]
        invoice_date=inv.invoice_date,
        due_date=inv.due_date,
        billing_month=inv.billing_month,
        billing_year=inv.billing_year,
        status=inv.status,  # type: ignore[arg-type]
        total_amount=quantize_2dp(inv.total_amount) if inv.total_amount is not None else None,
        issued_at=inv.issued_at,
        paid_at=inv.paid_at,
        cancelled_at=inv.cancelled_at,
        cancel_reason=inv.cancel_reason,
        created_at=inv.created_at,
    )


def get_invoice_detail(invoice_id: int, session: Session | None = None) -> InvoiceDetailRead:
    with unit_of_work(session) as db:
        row = db.execute(
            select(FeeInvoice, Student, StudentEnrollment, SchoolClass, AcademicYear)
            .join(Student, Student.id == FeeInvoice.student_id)
            .join(StudentEnrollment, StudentEnrollment.id == FeeInvoice.enrollment_id)
            .join(SchoolClass, SchoolClass.id == StudentEnrollment.class_id)
            .join(AcademicYear, AcademicYear.id == StudentEnrollment.academic_year_id)
            .options(
                selectinload(FeeInvoice.items).selectinload(FeeInvoiceItem.excluded_books),
                selectinload(FeeInvoice.payment),
            )
            .where(FeeInvoice.id == invoice_id)
        ).first()
        if row is None:
            raise NotFoundError(f"Invoice {invoice_id} not found.")
        inv, student, enr, school_class, year = row
        fee_types = {ft.id: ft for ft in db.scalars(select(FeeType)).all()}
        summary = _build_invoice_summary(
            inv, student, school_class, year, roll_number=enr.roll_number
        )
        items = [
            InvoiceItemRead(
                id=item.id,
                fee_type_id=item.fee_type_id,
                fee_type_code=fee_types[item.fee_type_id].code,
                fee_type_name=fee_types[item.fee_type_id].name,
                description=item.description,
                quantity=item.quantity,
                unit_price=quantize_2dp(item.unit_price),
                amount=quantize_2dp(item.amount),
                list_price=quantize_2dp(item.list_price) if item.list_price is not None else None,
                book_id=item.book_id,
                package_id=item.package_id,
                excluded_books=[
                    ExcludedBookRead(
                        book_id=ex.book_id,
                        book_name=ex.book_name,
                        deducted_amount=quantize_2dp(ex.deducted_amount),
                    )
                    for ex in item.excluded_books
                ],
            )
            for item in inv.items
        ]
        return InvoiceDetailRead(
            **summary.model_dump(),
            notes=inv.notes,
            voice_command_id=inv.voice_command_id,
            items=items,
            payment=PaymentRead.model_validate(inv.payment) if inv.payment else None,
        )


def list_invoices(
    q: str | None = None,
    status: str | None = None,
    student_id: int | None = None,
    class_id: int | None = None,
    billing_month: int | None = None,
    billing_year: int | None = None,
    outstanding_only: bool = False,
    page: int = 1,
    page_size: int = 25,
    session: Session | None = None,
) -> InvoiceListResponse:
    with unit_of_work(session) as db:
        base_stmt = (
            select(FeeInvoice, Student, StudentEnrollment, SchoolClass, AcademicYear)
            .join(Student, Student.id == FeeInvoice.student_id)
            .join(StudentEnrollment, StudentEnrollment.id == FeeInvoice.enrollment_id)
            .join(SchoolClass, SchoolClass.id == StudentEnrollment.class_id)
            .join(AcademicYear, AcademicYear.id == StudentEnrollment.academic_year_id)
        )
        count_stmt = (
            select(func.count())
            .select_from(FeeInvoice)
            .join(Student, Student.id == FeeInvoice.student_id)
            .join(StudentEnrollment, StudentEnrollment.id == FeeInvoice.enrollment_id)
        )

        conditions = []
        if q and q.strip():
            term = f"%{q.strip()}%"
            conditions.append(
                or_(
                    FeeInvoice.invoice_no.ilike(term),
                    Student.admission_no.ilike(term),
                    Student.full_name.ilike(term),
                    Student.father_name.ilike(term),
                )
            )
        if outstanding_only:
            conditions.append(FeeInvoice.status == "issued")
        elif status:
            conditions.append(FeeInvoice.status == status)
        if student_id is not None:
            conditions.append(FeeInvoice.student_id == student_id)
        if class_id is not None:
            conditions.append(StudentEnrollment.class_id == class_id)
        if billing_month is not None:
            conditions.append(FeeInvoice.billing_month == billing_month)
        if billing_year is not None:
            conditions.append(FeeInvoice.billing_year == billing_year)

        for cond in conditions:
            base_stmt = base_stmt.where(cond)
            count_stmt = count_stmt.where(cond)

        total = int(db.scalar(count_stmt) or 0)
        offset = (page - 1) * page_size
        rows = db.execute(
            base_stmt.order_by(FeeInvoice.created_at.desc(), FeeInvoice.id.desc())
            .offset(offset)
            .limit(page_size)
        ).all()

        return InvoiceListResponse(
            items=[
                _build_invoice_summary(inv, st, cls, yr, roll_number=enr.roll_number)
                for inv, st, enr, cls, yr in rows
            ],
            total=total,
            page=page,
            page_size=page_size,
        )


def get_payment_detail(payment_id: int, session: Session | None = None) -> PaymentDetailRead:
    with unit_of_work(session) as db:
        payment = db.get(Payment, payment_id)
        if payment is None:
            raise NotFoundError(f"Payment {payment_id} not found.")
        invoice_detail = get_invoice_detail(payment.invoice_id, session=db)
        return PaymentDetailRead(
            payment=PaymentRead.model_validate(payment),
            invoice=invoice_detail,
        )


def list_payments(
    q: str | None = None,
    page: int = 1,
    page_size: int = 25,
    session: Session | None = None,
) -> PaymentListResponse:
    with unit_of_work(session) as db:
        base_stmt = (
            select(Payment, FeeInvoice, Student, SchoolClass)
            .join(FeeInvoice, FeeInvoice.id == Payment.invoice_id)
            .join(Student, Student.id == FeeInvoice.student_id)
            .join(StudentEnrollment, StudentEnrollment.id == FeeInvoice.enrollment_id)
            .join(SchoolClass, SchoolClass.id == StudentEnrollment.class_id)
        )
        count_stmt = (
            select(func.count())
            .select_from(Payment)
            .join(FeeInvoice, FeeInvoice.id == Payment.invoice_id)
            .join(Student, Student.id == FeeInvoice.student_id)
        )
        if q and q.strip():
            term = f"%{q.strip()}%"
            cond = or_(
                Payment.receipt_no.ilike(term),
                FeeInvoice.invoice_no.ilike(term),
                Student.admission_no.ilike(term),
                Student.full_name.ilike(term),
            )
            base_stmt = base_stmt.where(cond)
            count_stmt = count_stmt.where(cond)

        total = int(db.scalar(count_stmt) or 0)
        offset = (page - 1) * page_size
        rows = db.execute(
            base_stmt.order_by(Payment.payment_date.desc(), Payment.id.desc())
            .offset(offset)
            .limit(page_size)
        ).all()

        return PaymentListResponse(
            items=[
                PaymentListItemRead(
                    id=pay.id,
                    invoice_id=inv.id,
                    invoice_no=inv.invoice_no,
                    receipt_no=pay.receipt_no,
                    student_id=st.id,
                    admission_no=st.admission_no,
                    student_name=st.full_name,
                    class_name=cls.class_name,
                    amount_paid=quantize_2dp(pay.amount_paid),
                    payment_method=pay.payment_method,  # type: ignore[arg-type]
                    payment_date=pay.payment_date,
                    notes=pay.notes,
                )
                for pay, inv, st, cls in rows
            ],
            total=total,
            page=page,
            page_size=page_size,
        )


def unused_session_factory() -> Session:
    return get_session_factory()()
