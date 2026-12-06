from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime

import pytest
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import DomainError
from app.modules.fees.schemas import MonthlyGenerateRequest, PaymentCreateRequest
from app.modules.fees.service import generate_monthly_invoices, pay_invoice
from tests.factories import DEFAULT_CTX, make_academic_year, make_student


@pytest.mark.concurrency
def test_at09_concurrent_payments_only_one_succeeds(db_session: Session) -> None:
    make_academic_year(db_session)
    adm = make_student(
        db_session,
        full_name="Race Student",
        admission_fee="3000.00",
        generate_admission_invoice=True,
    )
    assert adm.invoice is not None
    invoice_id = adm.invoice.id
    db_session.commit()

    def _attempt_pay(_idx: int) -> str:
        try:
            pay_invoice(invoice_id, PaymentCreateRequest(payment_method="cash"), DEFAULT_CTX)
            return "SUCCESS"
        except DomainError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_attempt_pay, range(4)))

    assert results.count("SUCCESS") == 1
    assert results.count("INVOICE_ALREADY_PAID") == 3


@pytest.mark.concurrency
def test_at12_concurrent_monthly_generation_creates_no_duplicates(db_session: Session) -> None:
    make_academic_year(db_session)
    clock.set_clock_override(datetime(2026, 11, 2, 10, 0, tzinfo=UTC))
    make_student(db_session, full_name="S1", monthly_fee="2000.00", admission_date=date(2026, 4, 1))
    make_student(db_session, full_name="S2", monthly_fee="2200.00", admission_date=date(2026, 4, 1))
    db_session.commit()

    def _run(_idx: int) -> int:
        res = generate_monthly_invoices(
            MonthlyGenerateRequest(month=11, year=2026, dry_run=False),
            DEFAULT_CTX,
        )
        return res.created

    with ThreadPoolExecutor(max_workers=3) as pool:
        counts = list(pool.map(_run, range(3)))

    assert sum(counts) == 2
    assert sorted(counts) == [0, 0, 2]
