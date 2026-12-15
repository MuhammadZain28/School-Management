from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.money import Money

FeeFrequency = Literal["once", "monthly", "yearly", "ad_hoc"]
InvoiceStatus = Literal["draft", "issued", "paid", "cancelled"]
InvoiceType = Literal["admission", "regular"]
PaymentMethod = Literal["cash", "bank_transfer", "card", "other"]


class FeeTypeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    frequency: FeeFrequency
    is_active: bool
    created_at: datetime


class FeeTypeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    code: str = Field(min_length=2, max_length=30, pattern=r"^[A-Z0-9_]+$")
    frequency: FeeFrequency = "ad_hoc"


class FeeTypeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    frequency: FeeFrequency | None = None
    is_active: bool | None = None


class MonthlyFeeSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    month: int = Field(ge=1, le=12)
    year: int = Field(ge=2000, le=2200)


class CustomChargeInputSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    description: str = Field(min_length=1, max_length=255)
    quantity: int = Field(default=1, ge=1)
    unit_price: Money = Field(gt=Decimal("0"))


class BookSelectionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["none", "package", "individual"] = "none"
    package_id: int | None = None
    excluded_book_ids: list[int] = Field(default_factory=list)
    book_ids: list[int] = Field(default_factory=list)


class InvoicePreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enrollment_id: int
    invoice_date: date | None = None
    due_date: date | None = None
    monthly_fee: MonthlyFeeSelection | None = None
    paper_money: Money | None = Field(default=None, gt=Decimal("0"))
    custom_charges: list[CustomChargeInputSchema] = Field(default_factory=list)
    books: BookSelectionInput = Field(default_factory=BookSelectionInput)
    notes: str | None = None


class ExcludedBookRead(BaseModel):
    book_id: int
    book_name: str
    deducted_amount: Money


class PreviewLineRead(BaseModel):
    fee_type_code: str
    description: str
    quantity: int
    unit_price: Money
    amount: Money
    list_price: Money | None = None
    book_id: int | None = None
    package_id: int | None = None
    excluded_books: list[ExcludedBookRead] = Field(default_factory=list)


class BookBreakdownRead(BaseModel):
    mode: Literal["none", "package", "individual"]
    package_id: int | None = None
    package_name: str | None = None
    list_price: Money | None = None
    deductions: Money
    final_charge: Money
    exclusions: list[ExcludedBookRead] = Field(default_factory=list)


class InvoicePreviewResponse(BaseModel):
    lines: list[PreviewLineRead]
    warnings: list[str]
    total_amount: Money
    billing_month: int | None
    billing_year: int | None
    due_date: date
    book_breakdown: BookBreakdownRead


class InvoiceItemRead(BaseModel):
    id: int
    fee_type_id: int
    fee_type_code: str
    fee_type_name: str
    description: str
    quantity: int
    unit_price: Money
    amount: Money
    list_price: Money | None = None
    book_id: int | None = None
    package_id: int | None = None
    excluded_books: list[ExcludedBookRead] = Field(default_factory=list)


class PaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_id: int
    receipt_no: str
    amount_paid: Money
    payment_method: PaymentMethod
    payment_date: datetime
    notes: str | None
    voice_command_id: int | None = None
    created_at: datetime


class InvoiceSummaryRead(BaseModel):
    id: int
    invoice_no: str
    student_id: int
    admission_no: str
    student_name: str
    father_name: str
    class_id: int
    class_name: str
    academic_year_id: int
    year_name: str
    enrollment_id: int
    roll_number: int | None = None
    invoice_type: InvoiceType
    invoice_date: date
    due_date: date | None
    billing_month: int | None
    billing_year: int | None
    status: InvoiceStatus
    total_amount: Money | None
    issued_at: datetime | None
    paid_at: datetime | None
    cancelled_at: datetime | None
    cancel_reason: str | None
    created_at: datetime


class InvoiceDetailRead(InvoiceSummaryRead):
    notes: str | None
    voice_command_id: int | None = None
    items: list[InvoiceItemRead]
    payment: PaymentRead | None = None


class InvoiceListResponse(BaseModel):
    items: list[InvoiceSummaryRead]
    total: int
    page: int
    page_size: int


class CancelInvoiceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=500)


class PaymentCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_method: PaymentMethod = "cash"
    amount_paid: Money | None = Field(default=None, gt=Decimal("0"))
    notes: str | None = None


class PaymentDetailRead(BaseModel):
    payment: PaymentRead
    invoice: InvoiceDetailRead


class PaymentListItemRead(BaseModel):
    id: int
    invoice_id: int
    invoice_no: str
    receipt_no: str
    student_id: int
    admission_no: str
    student_name: str
    class_name: str
    amount_paid: Money
    payment_method: PaymentMethod
    payment_date: datetime
    notes: str | None


class PaymentListResponse(BaseModel):
    items: list[PaymentListItemRead]
    total: int
    page: int
    page_size: int


class MonthlyGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    month: int = Field(ge=1, le=12)
    year: int = Field(ge=2000, le=2200)
    class_ids: list[int] | None = None
    dry_run: bool = False
    paper_money: Money | None = Field(default=None, gt=Decimal("0"))


class MonthlyGenerateResponse(BaseModel):
    month: int
    year: int
    dry_run: bool
    created: int
    would_create: int
    skipped_existing: int
    skipped_zero_fee: int
    invoice_ids: list[int]
