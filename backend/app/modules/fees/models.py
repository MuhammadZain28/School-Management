from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class FeeType(Base):
    __tablename__ = "fee_types"
    __table_args__ = (
        CheckConstraint(
            "frequency IN ('once', 'monthly', 'yearly', 'ad_hoc')",
            name="chk_fee_frequency",
        ),
        UniqueConstraint("code", name="uq_fee_type_code"),
    )

    id: Mapped[int] = mapped_column(SmallInteger, Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    frequency: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'ad_hoc'")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class FeeInvoice(Base):
    __tablename__ = "fee_invoices"
    __table_args__ = (
        ForeignKeyConstraint(
            ["enrollment_id", "student_id"],
            ["student_enrollments.id", "student_enrollments.student_id"],
            name="fk_invoice_enrollment",
        ),
        CheckConstraint(
            "billing_month IS NULL OR billing_month BETWEEN 1 AND 12",
            name="chk_invoice_billing_month",
        ),
        CheckConstraint(
            "billing_year IS NULL OR billing_year BETWEEN 2000 AND 2200",
            name="chk_invoice_billing_year",
        ),
        CheckConstraint(
            "due_date IS NULL OR due_date >= invoice_date",
            name="chk_invoice_due_date",
        ),
        CheckConstraint(
            "status IN ('draft', 'issued', 'paid', 'cancelled')",
            name="chk_invoice_status",
        ),
        CheckConstraint(
            "invoice_type IN ('admission', 'regular')",
            name="chk_invoice_type",
        ),
        CheckConstraint(
            "total_amount IS NULL OR total_amount > 0",
            name="chk_total_positive",
        ),
        CheckConstraint(
            "status = 'draft' OR total_amount IS NOT NULL",
            name="chk_issued_has_total",
        ),
        CheckConstraint(
            "invoice_type <> 'admission' OR billing_month IS NULL",
            name="chk_admission_no_month",
        ),
        UniqueConstraint("id", "total_amount", name="uq_invoice_total"),
        Index(
            "uq_monthly_student_invoice",
            "enrollment_id",
            "billing_year",
            "billing_month",
            unique=True,
            postgresql_where=text("billing_month IS NOT NULL AND status <> 'cancelled'"),
        ),
        Index(
            "uq_admission_invoice",
            "enrollment_id",
            unique=True,
            postgresql_where=text("invoice_type = 'admission' AND status <> 'cancelled'"),
        ),
        Index(
            "idx_invoices_outstanding",
            "invoice_date",
            postgresql_where=text("status = 'issued'"),
        ),
        Index(
            "uq_invoices_voice_command",
            "voice_command_id",
            unique=True,
            postgresql_where=text("voice_command_id IS NOT NULL"),
        ),
        Index("idx_invoices_student", "student_id"),
        Index("idx_invoices_enrollment", "enrollment_id"),
        Index("idx_invoices_date", "invoice_date"),
        Index("idx_invoices_status", "status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    invoice_no: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    student_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    enrollment_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    invoice_type: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'regular'")
    )
    invoice_date: Mapped[date] = mapped_column(
        Date, nullable=False, server_default=text("CURRENT_DATE")
    )
    due_date: Mapped[date | None] = mapped_column(Date)
    billing_month: Mapped[int | None] = mapped_column(SmallInteger)
    billing_year: Mapped[int | None] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'draft'"))
    total_amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    notes: Mapped[str | None] = mapped_column(Text)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    voice_command_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("voice_commands.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    items: Mapped[list["FeeInvoiceItem"]] = relationship(
        back_populates="invoice", order_by="FeeInvoiceItem.id"
    )
    payment: Mapped["Payment | None"] = relationship(back_populates="invoice")


class FeeInvoiceItem(Base):
    __tablename__ = "fee_invoice_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="chk_invoice_item_quantity"),
        CheckConstraint("unit_price >= 0", name="chk_invoice_item_price"),
        CheckConstraint(
            "NOT (book_id IS NOT NULL AND package_id IS NOT NULL)",
            name="chk_invoice_item_book_package",
        ),
        CheckConstraint(
            "list_price IS NULL OR list_price >= unit_price",
            name="chk_item_list_price",
        ),
        Index("idx_invoice_items_invoice", "invoice_id"),
        Index(
            "idx_invoice_items_book",
            "book_id",
            postgresql_where=text("book_id IS NOT NULL"),
        ),
        Index(
            "idx_invoice_items_package",
            "package_id",
            postgresql_where=text("package_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    invoice_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("fee_invoices.id", name="fk_invoice_item_invoice"), nullable=False
    )
    fee_type_id: Mapped[int] = mapped_column(
        SmallInteger,
        ForeignKey("fee_types.id", name="fk_invoice_item_fee_type"),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    amount: Mapped[Decimal] = mapped_column(
        Numeric(14, 2), Computed("quantity * unit_price", persisted=True)
    )
    list_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    book_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("books.id", name="fk_invoice_item_book")
    )
    package_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("book_packages.id", name="fk_invoice_item_package")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    invoice: Mapped[FeeInvoice] = relationship(back_populates="items")
    excluded_books: Mapped[list["InvoiceItemExcludedBook"]] = relationship(
        back_populates="invoice_item", order_by="InvoiceItemExcludedBook.id"
    )


class InvoiceItemExcludedBook(Base):
    __tablename__ = "invoice_item_excluded_books"
    __table_args__ = (
        UniqueConstraint("invoice_item_id", "book_id", name="uq_excluded_item_book"),
        CheckConstraint(
            "deducted_amount >= 0", name="invoice_item_excluded_books_deducted_amount_check"
        ),
        Index("idx_excluded_books_item", "invoice_item_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    invoice_item_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("fee_invoice_items.id"), nullable=False
    )
    book_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("books.id"), nullable=False)
    book_name: Mapped[str] = mapped_column(String(150), nullable=False)
    deducted_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    invoice_item: Mapped[FeeInvoiceItem] = relationship(back_populates="excluded_books")


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["invoice_id", "amount_paid"],
            ["fee_invoices.id", "fee_invoices.total_amount"],
            name="fk_payment_invoice_total",
        ),
        CheckConstraint("amount_paid > 0", name="chk_payment_amount"),
        CheckConstraint(
            "payment_method IN ('cash', 'bank_transfer', 'card', 'other')",
            name="chk_payment_method",
        ),
        Index("idx_payments_date", "payment_date"),
        Index(
            "uq_payments_voice_command",
            "voice_command_id",
            unique=True,
            postgresql_where=text("voice_command_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    invoice_id: Mapped[int] = mapped_column(BigInteger, nullable=False, unique=True)
    receipt_no: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    amount_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    payment_method: Mapped[str] = mapped_column(
        String(30), nullable=False, server_default=text("'cash'")
    )
    payment_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    notes: Mapped[str | None] = mapped_column(Text)
    voice_command_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("voice_commands.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    invoice: Mapped[FeeInvoice] = relationship(back_populates="payment")
