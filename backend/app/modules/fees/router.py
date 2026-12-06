from fastapi import APIRouter, Depends, Query

from app.core.deps import ActionContext, get_action_context
from app.modules.fees import service
from app.modules.fees.schemas import (
    CancelInvoiceRequest,
    FeeTypeCreate,
    FeeTypeRead,
    FeeTypeUpdate,
    InvoiceDetailRead,
    InvoiceListResponse,
    InvoicePreviewRequest,
    InvoicePreviewResponse,
    MonthlyGenerateRequest,
    MonthlyGenerateResponse,
    PaymentCreateRequest,
    PaymentDetailRead,
    PaymentListResponse,
)

router = APIRouter(tags=["fees"])


@router.get("/fee-types", response_model=list[FeeTypeRead])
def list_fee_types(active_only: bool = Query(default=False)) -> list[FeeTypeRead]:
    return [
        FeeTypeRead.model_validate(ft) for ft in service.list_fee_types(active_only=active_only)
    ]


@router.post("/fee-types", response_model=FeeTypeRead, status_code=201)
def create_fee_type(
    payload: FeeTypeCreate,
    ctx: ActionContext = Depends(get_action_context),
) -> FeeTypeRead:
    return FeeTypeRead.model_validate(service.create_fee_type(payload, ctx))


@router.patch("/fee-types/{fee_type_id}", response_model=FeeTypeRead)
def update_fee_type(
    fee_type_id: int,
    payload: FeeTypeUpdate,
    ctx: ActionContext = Depends(get_action_context),
) -> FeeTypeRead:
    return FeeTypeRead.model_validate(service.update_fee_type(fee_type_id, payload, ctx))


@router.post("/invoices/preview", response_model=InvoicePreviewResponse)
def preview_invoice(payload: InvoicePreviewRequest) -> InvoicePreviewResponse:
    return service.preview_invoice(payload)


@router.post("/invoices", response_model=InvoiceDetailRead, status_code=201)
def create_invoice_draft(
    payload: InvoicePreviewRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> InvoiceDetailRead:
    return service.create_invoice_draft(payload, ctx)


@router.get("/invoices", response_model=InvoiceListResponse)
def list_invoices(
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    student_id: int | None = Query(default=None),
    class_id: int | None = Query(default=None),
    billing_month: int | None = Query(default=None, ge=1, le=12),
    billing_year: int | None = Query(default=None, ge=2000, le=2200),
    outstanding_only: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
) -> InvoiceListResponse:
    return service.list_invoices(
        q=q,
        status=status,
        student_id=student_id,
        class_id=class_id,
        billing_month=billing_month,
        billing_year=billing_year,
        outstanding_only=outstanding_only,
        page=page,
        page_size=page_size,
    )


@router.get("/invoices/{invoice_id}", response_model=InvoiceDetailRead)
def get_invoice_detail(invoice_id: int) -> InvoiceDetailRead:
    return service.get_invoice_detail(invoice_id)


@router.patch("/invoices/{invoice_id}", response_model=InvoiceDetailRead)
def update_invoice_draft(
    invoice_id: int,
    payload: InvoicePreviewRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> InvoiceDetailRead:
    return service.update_invoice_draft(invoice_id, payload, ctx)


@router.post("/invoices/{invoice_id}/issue", response_model=InvoiceDetailRead)
def issue_invoice(
    invoice_id: int,
    ctx: ActionContext = Depends(get_action_context),
) -> InvoiceDetailRead:
    return service.issue_invoice(invoice_id, ctx)


@router.post("/invoices/{invoice_id}/cancel", response_model=InvoiceDetailRead)
def cancel_invoice(
    invoice_id: int,
    payload: CancelInvoiceRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> InvoiceDetailRead:
    return service.cancel_invoice(invoice_id, payload, ctx)


@router.post("/invoices/monthly/generate", response_model=MonthlyGenerateResponse)
def generate_monthly_invoices(
    payload: MonthlyGenerateRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> MonthlyGenerateResponse:
    return service.generate_monthly_invoices(payload, ctx)


@router.post("/invoices/{invoice_id}/payments", response_model=PaymentDetailRead, status_code=201)
def pay_invoice(
    invoice_id: int,
    payload: PaymentCreateRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> PaymentDetailRead:
    return service.pay_invoice(invoice_id, payload, ctx)


@router.get("/payments", response_model=PaymentListResponse)
def list_payments(
    q: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
) -> PaymentListResponse:
    return service.list_payments(q=q, page=page, page_size=page_size)


@router.get("/payments/{payment_id}", response_model=PaymentDetailRead)
def get_payment_detail(payment_id: int) -> PaymentDetailRead:
    return service.get_payment_detail(payment_id)
