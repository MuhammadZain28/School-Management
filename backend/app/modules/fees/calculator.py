import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from app.core.errors import DomainError
from app.core.money import ZERO, format_rs, quantize_2dp


@dataclass(frozen=True)
class EnrollmentSnapshot:
    enrollment_id: int
    student_id: int
    student_status: str
    enrollment_status: str
    class_id: int
    academic_year_id: int
    monthly_fee: Decimal


@dataclass(frozen=True)
class BookSnapshot:
    book_id: int
    class_id: int
    book_name: str
    individual_price: Decimal
    is_active: bool


@dataclass(frozen=True)
class PackageSnapshot:
    package_id: int
    class_id: int
    academic_year_id: int
    package_name: str
    package_price: Decimal
    is_active: bool
    books: dict[int, BookSnapshot]


@dataclass(frozen=True)
class MonthlyFeeInput:
    month: int
    year: int


@dataclass(frozen=True)
class CustomChargeInput:
    description: str
    quantity: int
    unit_price: Decimal


@dataclass(frozen=True)
class BookSelectionNone:
    mode: Literal["none"] = "none"


@dataclass(frozen=True)
class BookSelectionPackage:
    package_id: int
    excluded_book_ids: tuple[int, ...] = ()
    mode: Literal["package"] = "package"


@dataclass(frozen=True)
class BookSelectionIndividual:
    book_ids: tuple[int, ...]
    mode: Literal["individual"] = "individual"


BookSelection = BookSelectionNone | BookSelectionPackage | BookSelectionIndividual


@dataclass(frozen=True)
class ExcludedBookOutput:
    book_id: int
    book_name: str
    deducted_amount: Decimal


@dataclass(frozen=True)
class CalculatedLine:
    fee_type_code: Literal["ADMISSION", "MONTHLY", "PAPER", "OTHER", "BOOKS"]
    description: str
    quantity: int
    unit_price: Decimal
    amount: Decimal
    list_price: Decimal | None = None
    book_id: int | None = None
    package_id: int | None = None
    excluded_books: tuple[ExcludedBookOutput, ...] = ()


@dataclass(frozen=True)
class BookBreakdownOutput:
    mode: Literal["none", "package", "individual"]
    package_id: int | None = None
    package_name: str | None = None
    list_price: Decimal | None = None
    deductions: Decimal = ZERO
    final_charge: Decimal = ZERO
    exclusions: tuple[ExcludedBookOutput, ...] = ()


@dataclass(frozen=True)
class InvoiceCalculationInput:
    enrollment: EnrollmentSnapshot
    invoice_date: date
    default_due_days: int
    due_date: date | None = None
    monthly_fee: MonthlyFeeInput | None = None
    paper_money: Decimal | None = None
    custom_charges: tuple[CustomChargeInput, ...] = ()
    books: BookSelection = field(default_factory=BookSelectionNone)
    package_snapshot: PackageSnapshot | None = None
    all_books_by_id: dict[int, BookSnapshot] = field(default_factory=dict)
    already_invoiced_book_ids: frozenset[int] = frozenset()
    already_invoiced_package_ids: frozenset[int] = frozenset()


@dataclass(frozen=True)
class InvoiceCalculationResult:
    lines: tuple[CalculatedLine, ...]
    warnings: tuple[str, ...]
    total_amount: Decimal
    billing_month: int | None
    billing_year: int | None
    due_date: date
    book_breakdown: BookBreakdownOutput


def calculate_invoice(
    inp: InvoiceCalculationInput, *, allow_empty: bool = False
) -> InvoiceCalculationResult:
    """Pure invoice calculator implementing rules R1-R9."""
    # R8: Eligibility
    if inp.enrollment.student_status != "active":
        raise DomainError(
            code="STUDENT_NOT_ACTIVE",
            message="Invoices can only be created for active students.",
        )
    if inp.enrollment.enrollment_status != "active":
        raise DomainError(
            code="ENROLLMENT_NOT_ACTIVE",
            message="Invoices can only be created for active enrollments.",
        )

    # R9: Due date
    effective_due_date = inp.due_date or (inp.invoice_date + timedelta(days=inp.default_due_days))
    if effective_due_date < inp.invoice_date:
        raise DomainError(
            code="VALIDATION_ERROR",
            message="Due date cannot be earlier than invoice date.",
            details={"fields": [{"path": "due_date", "message": "Must be >= invoice_date"}]},
        )

    lines: list[CalculatedLine] = []
    warnings: list[str] = []

    # R1: Monthly fee
    billing_month: int | None = None
    billing_year: int | None = None
    if inp.monthly_fee is not None:
        m = inp.monthly_fee.month
        y = inp.monthly_fee.year
        if not (1 <= m <= 12):
            raise DomainError(
                code="VALIDATION_ERROR",
                message="Billing month must be between 1 and 12.",
                details={"fields": [{"path": "monthly_fee.month", "message": "Must be 1..12"}]},
            )
        if not (2000 <= y <= 2200):
            raise DomainError(
                code="VALIDATION_ERROR",
                message="Billing year must be between 2000 and 2200.",
                details={"fields": [{"path": "monthly_fee.year", "message": "Must be 2000..2200"}]},
            )
        monthly_amt = quantize_2dp(inp.enrollment.monthly_fee)
        if monthly_amt <= ZERO:
            raise DomainError(
                code="VALIDATION_ERROR",
                message="Student enrollment monthly fee is zero; cannot add monthly fee line.",
                details={"fields": [{"path": "monthly_fee", "message": "Monthly fee must be > 0"}]},
            )
        month_name = calendar.month_name[m]
        lines.append(
            CalculatedLine(
                fee_type_code="MONTHLY",
                description=f"Monthly Fee - {month_name} {y}",
                quantity=1,
                unit_price=monthly_amt,
                amount=monthly_amt,
            )
        )
        billing_month = m
        billing_year = y

    # R2: Paper money
    if inp.paper_money is not None:
        paper_amt = quantize_2dp(inp.paper_money)
        if paper_amt <= ZERO:
            raise DomainError(
                code="VALIDATION_ERROR",
                message="Paper money must be greater than zero.",
                details={"fields": [{"path": "paper_money", "message": "Must be > 0"}]},
            )
        lines.append(
            CalculatedLine(
                fee_type_code="PAPER",
                description="Paper Money",
                quantity=1,
                unit_price=paper_amt,
                amount=paper_amt,
            )
        )

    # R3: Custom charges
    for idx, charge in enumerate(inp.custom_charges):
        desc = charge.description.strip()
        if not desc:
            raise DomainError(
                code="VALIDATION_ERROR",
                message="Custom charge description is required.",
                details={
                    "fields": [{"path": f"custom_charges.{idx}.description", "message": "Required"}]
                },
            )
        if charge.quantity <= 0:
            raise DomainError(
                code="VALIDATION_ERROR",
                message="Custom charge quantity must be positive.",
                details={
                    "fields": [{"path": f"custom_charges.{idx}.quantity", "message": "Must be > 0"}]
                },
            )
        unit_price = quantize_2dp(charge.unit_price)
        if unit_price <= ZERO:
            raise DomainError(
                code="VALIDATION_ERROR",
                message="Zero-value lines are not allowed.",
                details={
                    "fields": [
                        {"path": f"custom_charges.{idx}.unit_price", "message": "Must be > 0"}
                    ]
                },
            )
        line_amount = quantize_2dp(unit_price * charge.quantity)
        lines.append(
            CalculatedLine(
                fee_type_code="OTHER",
                description=desc,
                quantity=charge.quantity,
                unit_price=unit_price,
                amount=line_amount,
            )
        )

    # R4 & R5: Books
    book_breakdown = BookBreakdownOutput(mode="none")

    if isinstance(inp.books, BookSelectionPackage):
        pkg = inp.package_snapshot
        if pkg is None or pkg.package_id != inp.books.package_id:
            raise DomainError(
                code="NOT_FOUND",
                message=f"Book package {inp.books.package_id} not found.",
                status_code=404,
            )
        if not pkg.is_active:
            raise DomainError(
                code="VALIDATION_ERROR",
                message="Selected book package is inactive.",
                details={
                    "fields": [{"path": "books.package_id", "message": "Package is inactive"}]
                },
            )
        if (
            pkg.class_id != inp.enrollment.class_id
            or pkg.academic_year_id != inp.enrollment.academic_year_id
        ):
            raise DomainError(
                code="BOOK_WRONG_CLASS",
                message="Selected book package does not belong to the student's class and academic year.",
            )

        unique_excluded = list(dict.fromkeys(inp.books.excluded_book_ids))
        for bid in unique_excluded:
            if bid not in pkg.books:
                catalog_book = inp.all_books_by_id.get(bid)
                if catalog_book is not None and catalog_book.class_id != inp.enrollment.class_id:
                    raise DomainError(
                        code="BOOK_WRONG_CLASS",
                        message=f"Book '{catalog_book.book_name}' belongs to another class.",
                        details={"book_id": bid},
                    )
                raise DomainError(
                    code="BOOK_NOT_IN_PACKAGE",
                    message=f"Book {bid} is not part of package '{pkg.package_name}'.",
                    details={"book_id": bid, "package_id": pkg.package_id},
                )

        pkg_price = quantize_2dp(pkg.package_price)

        # R4a: All books excluded -> treated as none (no book line, no error)
        if len(pkg.books) > 0 and set(unique_excluded) == set(pkg.books.keys()):
            book_breakdown = BookBreakdownOutput(
                mode="none",
                package_id=pkg.package_id,
                package_name=pkg.package_name,
                list_price=pkg_price,
                deductions=ZERO,
                final_charge=ZERO,
                exclusions=(),
            )
        else:
            exclusions: list[ExcludedBookOutput] = []
            deductions = ZERO
            for bid in unique_excluded:
                b = pkg.books[bid]
                b_price = quantize_2dp(b.individual_price)
                deductions = quantize_2dp(deductions + b_price)
                exclusions.append(
                    ExcludedBookOutput(
                        book_id=b.book_id,
                        book_name=b.book_name,
                        deducted_amount=b_price,
                    )
                )

            if deductions > pkg_price:
                raise DomainError(
                    code="BOOK_DEDUCTION_EXCEEDS_PACKAGE",
                    message=(
                        f"Excluded books ({format_rs(deductions)}) exceed the package price "
                        f"({format_rs(pkg_price)})."
                    ),
                    details={
                        "package_price": f"{pkg_price:.2f}",
                        "deductions": f"{deductions:.2f}",
                    },
                )

            final_charge = quantize_2dp(pkg_price - deductions)
            book_breakdown = BookBreakdownOutput(
                mode="package",
                package_id=pkg.package_id,
                package_name=pkg.package_name,
                list_price=pkg_price,
                deductions=deductions,
                final_charge=final_charge,
                exclusions=tuple(exclusions),
            )

            if final_charge == ZERO:
                warnings.append("BOOK_CHARGE_ZERO")
            else:
                lines.append(
                    CalculatedLine(
                        fee_type_code="BOOKS",
                        description=f"Course Books - {pkg.package_name}",
                        quantity=1,
                        unit_price=final_charge,
                        amount=final_charge,
                        list_price=pkg_price,
                        package_id=pkg.package_id,
                        excluded_books=tuple(exclusions),
                    )
                )
                included_ids = set(pkg.books.keys()) - set(unique_excluded)
                if pkg.package_id in inp.already_invoiced_package_ids or bool(
                    included_ids & inp.already_invoiced_book_ids
                ):
                    warnings.append("BOOK_ALREADY_INVOICED")

    elif isinstance(inp.books, BookSelectionIndividual):
        if len(inp.books.book_ids) != len(set(inp.books.book_ids)):
            raise DomainError(
                code="VALIDATION_ERROR",
                message="Duplicate individual book selected.",
                details={"fields": [{"path": "books.book_ids", "message": "Duplicate books"}]},
            )
        ind_total = ZERO
        warn_already = False
        for bid in inp.books.book_ids:
            book = inp.all_books_by_id.get(bid)
            if book is None:
                raise DomainError(
                    code="NOT_FOUND",
                    message=f"Book {bid} not found.",
                    status_code=404,
                )
            if book.class_id != inp.enrollment.class_id:
                raise DomainError(
                    code="BOOK_WRONG_CLASS",
                    message=f"Book '{book.book_name}' belongs to another class.",
                    details={"book_id": bid},
                )
            if not book.is_active:
                raise DomainError(
                    code="VALIDATION_ERROR",
                    message=f"Book '{book.book_name}' is inactive.",
                    details={"fields": [{"path": "books.book_ids", "message": "Inactive book"}]},
                )
            price = quantize_2dp(book.individual_price)
            if price <= ZERO:
                raise DomainError(
                    code="VALIDATION_ERROR",
                    message=f"Book '{book.book_name}' has zero price; zero-value lines are rejected.",
                    details={
                        "fields": [{"path": "books.book_ids", "message": "Book price must be > 0"}]
                    },
                )
            lines.append(
                CalculatedLine(
                    fee_type_code="BOOKS",
                    description=book.book_name,
                    quantity=1,
                    unit_price=price,
                    amount=price,
                    book_id=book.book_id,
                )
            )
            ind_total = quantize_2dp(ind_total + price)
            if bid in inp.already_invoiced_book_ids:
                warn_already = True
        if warn_already:
            warnings.append("BOOK_ALREADY_INVOICED")
        book_breakdown = BookBreakdownOutput(
            mode="individual",
            final_charge=ind_total,
        )

    # R7: Totals
    total = quantize_2dp(sum((line.amount for line in lines), ZERO))
    if (not lines or total <= ZERO) and not allow_empty:
        raise DomainError(
            code="INVOICE_TOTAL_NOT_POSITIVE",
            message="Invoice must contain at least one positive charge line.",
        )

    return InvoiceCalculationResult(
        lines=tuple(lines),
        warnings=tuple(dict.fromkeys(warnings)),
        total_amount=total,
        billing_month=billing_month,
        billing_year=billing_year,
        due_date=effective_due_date,
        book_breakdown=book_breakdown,
    )
