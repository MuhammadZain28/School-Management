from datetime import date
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.core.errors import DomainError
from app.core.money import ZERO, quantize_2dp
from app.core.sequences import format_sequence
from app.modules.fees.calculator import (
    BookSelectionIndividual,
    BookSelectionNone,
    BookSelectionPackage,
    BookSnapshot,
    CustomChargeInput,
    EnrollmentSnapshot,
    InvoiceCalculationInput,
    MonthlyFeeInput,
    PackageSnapshot,
    calculate_invoice,
)


def _sample_enrollment(class_id: int = 5) -> EnrollmentSnapshot:
    return EnrollmentSnapshot(
        enrollment_id=101,
        student_id=11,
        student_status="active",
        enrollment_status="active",
        class_id=class_id,
        academic_year_id=1,
        monthly_fee=Decimal("2000.00"),
    )


def _class5_books() -> dict[int, BookSnapshot]:
    return {
        1: BookSnapshot(1, 5, "Math", Decimal("400.00"), True),
        2: BookSnapshot(2, 5, "English", Decimal("350.00"), True),
        3: BookSnapshot(3, 5, "Science", Decimal("450.00"), True),
        4: BookSnapshot(4, 5, "Urdu", Decimal("300.00"), True),
        5: BookSnapshot(5, 5, "Computer", Decimal("500.00"), True),
    }


def test_at01_package_exclusions_with_monthly_and_paper() -> None:
    books = _class5_books()
    pkg = PackageSnapshot(
        package_id=10,
        class_id=5,
        academic_year_id=1,
        package_name="Class 5 Course",
        package_price=Decimal("1800.00"),
        is_active=True,
        books=books,
    )
    res = calculate_invoice(
        InvoiceCalculationInput(
            enrollment=_sample_enrollment(5),
            invoice_date=date(2026, 11, 1),
            default_due_days=10,
            monthly_fee=MonthlyFeeInput(month=11, year=2026),
            paper_money=Decimal("500.00"),
            books=BookSelectionPackage(package_id=10, excluded_book_ids=(1, 2)),
            package_snapshot=pkg,
            all_books_by_id=books,
        )
    )
    assert res.total_amount == Decimal("3550.00")
    assert res.billing_month == 11
    assert res.billing_year == 2026
    assert res.book_breakdown.list_price == Decimal("1800.00")
    assert res.book_breakdown.deductions == Decimal("750.00")
    assert res.book_breakdown.final_charge == Decimal("1050.00")
    assert [e.book_name for e in res.book_breakdown.exclusions] == ["Math", "English"]


def test_at02_exclude_all_five_books_leaves_no_book_line() -> None:
    books = _class5_books()
    pkg = PackageSnapshot(
        package_id=10,
        class_id=5,
        academic_year_id=1,
        package_name="Class 5 Course",
        package_price=Decimal("1800.00"),
        is_active=True,
        books=books,
    )
    res = calculate_invoice(
        InvoiceCalculationInput(
            enrollment=_sample_enrollment(5),
            invoice_date=date(2026, 11, 1),
            default_due_days=10,
            monthly_fee=MonthlyFeeInput(month=11, year=2026),
            paper_money=Decimal("500.00"),
            books=BookSelectionPackage(package_id=10, excluded_book_ids=(1, 2, 3, 4, 5)),
            package_snapshot=pkg,
            all_books_by_id=books,
        )
    )
    assert res.total_amount == Decimal("2500.00")
    assert all(line.fee_type_code != "BOOKS" for line in res.lines)


def test_at03_deductions_exceeding_package_price_rejected() -> None:
    books = {
        1: BookSnapshot(1, 5, "A", Decimal("600.00"), True),
        2: BookSnapshot(2, 5, "B", Decimal("600.00"), True),
        3: BookSnapshot(3, 5, "C", Decimal("300.00"), True),
    }
    pkg = PackageSnapshot(10, 5, 1, "Pkg", Decimal("1000.00"), True, books)
    with pytest.raises(DomainError) as exc:
        calculate_invoice(
            InvoiceCalculationInput(
                enrollment=_sample_enrollment(5),
                invoice_date=date(2026, 11, 1),
                default_due_days=10,
                monthly_fee=MonthlyFeeInput(11, 2026),
                books=BookSelectionPackage(package_id=10, excluded_book_ids=(1, 2)),
                package_snapshot=pkg,
                all_books_by_id=books,
            )
        )
    assert exc.value.code == "BOOK_DEDUCTION_EXCEEDS_PACKAGE"


def test_at04_book_not_in_package_and_wrong_class() -> None:
    books = _class5_books()
    other_class_book = BookSnapshot(99, 6, "Class 6 Civics", Decimal("200.00"), True)
    not_in_pkg_book = BookSnapshot(88, 5, "Extra Drawing", Decimal("150.00"), True)
    all_books = {**books, 99: other_class_book, 88: not_in_pkg_book}
    pkg = PackageSnapshot(10, 5, 1, "Pkg", Decimal("1800.00"), True, books)

    with pytest.raises(DomainError) as exc1:
        calculate_invoice(
            InvoiceCalculationInput(
                enrollment=_sample_enrollment(5),
                invoice_date=date(2026, 11, 1),
                default_due_days=10,
                monthly_fee=MonthlyFeeInput(11, 2026),
                books=BookSelectionPackage(package_id=10, excluded_book_ids=(88,)),
                package_snapshot=pkg,
                all_books_by_id=all_books,
            )
        )
    assert exc1.value.code == "BOOK_NOT_IN_PACKAGE"

    with pytest.raises(DomainError) as exc2:
        calculate_invoice(
            InvoiceCalculationInput(
                enrollment=_sample_enrollment(5),
                invoice_date=date(2026, 11, 1),
                default_due_days=10,
                monthly_fee=MonthlyFeeInput(11, 2026),
                books=BookSelectionPackage(package_id=10, excluded_book_ids=(99,)),
                package_snapshot=pkg,
                all_books_by_id=all_books,
            )
        )
    assert exc2.value.code == "BOOK_WRONG_CLASS"


def test_at05_individual_books_without_package() -> None:
    books = _class5_books()
    res = calculate_invoice(
        InvoiceCalculationInput(
            enrollment=_sample_enrollment(5),
            invoice_date=date(2026, 11, 1),
            default_due_days=10,
            books=BookSelectionIndividual(book_ids=(1, 4)),
            all_books_by_id=books,
        )
    )
    assert res.billing_month is None
    assert len(res.lines) == 2
    assert res.total_amount == Decimal("700.00")


def test_r1_paper_money_only_does_not_set_billing_month() -> None:
    res = calculate_invoice(
        InvoiceCalculationInput(
            enrollment=_sample_enrollment(5),
            invoice_date=date(2026, 11, 1),
            default_due_days=10,
            paper_money=Decimal("500.00"),
            books=BookSelectionNone(),
        )
    )
    assert res.billing_month is None
    assert res.billing_year is None
    assert res.total_amount == Decimal("500.00")


def test_money_and_sequence_helpers() -> None:
    assert quantize_2dp("10.125") == Decimal("10.13")
    with pytest.raises(ValueError):
        quantize_2dp(10.5)  # type: ignore[arg-type]
    assert format_sequence("INV-", 23, 6, True, 2026) == "INV-2026-000023"
    assert format_sequence("ADM-", 5, 5, False, 2026) == "ADM-00005"


@given(
    monthly=st.decimals(min_value=Decimal("100"), max_value=Decimal("10000"), places=2),
    paper=st.decimals(min_value=Decimal("0"), max_value=Decimal("2000"), places=2),
    pkg_price=st.decimals(min_value=Decimal("500"), max_value=Decimal("5000"), places=2),
    b1=st.decimals(min_value=Decimal("10"), max_value=Decimal("500"), places=2),
    b2=st.decimals(min_value=Decimal("10"), max_value=Decimal("500"), places=2),
    exclude_first=st.booleans(),
)
def test_calculator_properties(
    monthly: Decimal,
    paper: Decimal,
    pkg_price: Decimal,
    b1: Decimal,
    b2: Decimal,
    exclude_first: bool,
) -> None:
    books = {
        1: BookSnapshot(1, 5, "Book 1", b1, True),
        2: BookSnapshot(2, 5, "Book 2", b2, True),
    }
    pkg = PackageSnapshot(1, 5, 1, "Pkg", pkg_price, True, books)
    excluded = (1,) if exclude_first else ()
    if exclude_first and b1 > pkg_price:
        return

    res = calculate_invoice(
        InvoiceCalculationInput(
            enrollment=EnrollmentSnapshot(1, 1, "active", "active", 5, 1, monthly),
            invoice_date=date(2026, 11, 1),
            default_due_days=10,
            monthly_fee=MonthlyFeeInput(11, 2026),
            paper_money=paper if paper > ZERO else None,
            custom_charges=(CustomChargeInput("Lab", 2, Decimal("50.00")),),
            books=BookSelectionPackage(package_id=1, excluded_book_ids=excluded),
            package_snapshot=pkg,
            all_books_by_id=books,
        )
    )
    assert res.total_amount == sum((line.amount for line in res.lines), ZERO)
    assert ZERO <= res.book_breakdown.final_charge <= pkg_price
