from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, InternalError, ProgrammingError


class DomainError(Exception):
    """Base exception for all service-layer business rule errors."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_422_UNPROCESSABLE_CONTENT,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class NotFoundError(DomainError):
    def __init__(
        self,
        message: str = "Record not found",
        code: str = "NOT_FOUND",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            details=details,
        )


class ConflictError(DomainError):
    def __init__(
        self,
        code: str = "CONFLICT",
        message: str = "Conflict with existing data",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            details=details,
        )


class ForbiddenError(DomainError):
    def __init__(
        self,
        code: str = "FORBIDDEN",
        message: str = "Operation not permitted",
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            details=details,
        )


# Constraint name -> (status_code, domain_code, message)
CONSTRAINT_ERROR_MAP: dict[str, tuple[int, str, str]] = {
    "uq_current_academic_year": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "Another academic year is already marked as current.",
    ),
    "classes_class_name_key": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "A class with this name already exists.",
    ),
    "classes_sort_order_key": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "Another class already uses this sort order.",
    ),
    "chk_class_monthly_fee": (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "VALIDATION_ERROR",
        "Class monthly fee cannot be negative.",
    ),
    "chk_class_admission_fee": (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "VALIDATION_ERROR",
        "Class admission fee cannot be negative.",
    ),
    "uq_student_academic_year": (
        status.HTTP_409_CONFLICT,
        "PROMOTION_TARGET_EXISTS",
        "Student already has an enrollment in this academic year.",
    ),
    "uq_enrollment_class_year_roll": (
        status.HTTP_409_CONFLICT,
        "DUPLICATE_ROLL_NUMBER",
        "Roll number is already assigned in this class for the academic year.",
    ),
    "chk_enrollment_roll_number": (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "VALIDATION_ERROR",
        "Roll number must be a positive integer starting from 1.",
    ),
    "uq_monthly_student_invoice": (
        status.HTTP_409_CONFLICT,
        "MONTHLY_INVOICE_EXISTS",
        "A non-cancelled monthly invoice already exists for this enrollment and billing month.",
    ),
    "uq_admission_invoice": (
        status.HTTP_409_CONFLICT,
        "ADMISSION_INVOICE_EXISTS",
        "A non-cancelled admission invoice already exists for this enrollment.",
    ),
    "payments_invoice_id_key": (
        status.HTTP_409_CONFLICT,
        "INVOICE_ALREADY_PAID",
        "This invoice has already been paid.",
    ),
    "uq_payments_invoice_id": (
        status.HTTP_409_CONFLICT,
        "INVOICE_ALREADY_PAID",
        "This invoice has already been paid.",
    ),
    "fk_payment_invoice_total": (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "PAYMENT_AMOUNT_MISMATCH",
        "Payment amount must equal the invoice total.",
    ),
    "fk_package_item_book": (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "BOOK_WRONG_CLASS",
        "Book does not belong to the package's class.",
    ),
    "fk_package_item_package": (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "BOOK_WRONG_CLASS",
        "Package does not match the specified class.",
    ),
    "uq_book_class_name": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "A book with this name already exists for this class.",
    ),
    "uq_package_class_year": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "A package with this name already exists for this class and academic year.",
    ),
    "uq_package_book": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "This book is already in the package.",
    ),
    "uq_student_attendance": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "Attendance already exists for this student on this date.",
    ),
    "uq_teacher_attendance": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "Attendance already exists for this teacher on this date.",
    ),
    "uq_voice_open_command": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "An active voice command is already open in this session.",
    ),
    "uq_academic_years_year_name": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "An academic year with this name already exists.",
    ),
    "academic_years_year_name_key": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "An academic year with this name already exists.",
    ),
    "uq_fee_type_code": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "A fee type with this code already exists.",
    ),
    "fee_types_name_key": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "A fee type with this name already exists.",
    ),
    "uq_teacher_no": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "Teacher number already exists.",
    ),
    "students_admission_no_key": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "Admission number already exists.",
    ),
    "fee_invoices_invoice_no_key": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "Invoice number already exists.",
    ),
    "payments_receipt_no_key": (
        status.HTTP_409_CONFLICT,
        "CONFLICT",
        "Receipt number already exists.",
    ),
}


def map_db_exception(exc: Exception) -> DomainError:
    """Translate a SQLAlchemy/PostgreSQL IntegrityError or trigger error into a DomainError."""
    raw = str(exc)
    orig = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    constraint_name = getattr(diag, "constraint_name", None)

    if constraint_name and constraint_name in CONSTRAINT_ERROR_MAP:
        http_status, code, msg = CONSTRAINT_ERROR_MAP[constraint_name]
        return DomainError(
            code=code,
            message=msg,
            status_code=http_status,
            details={"constraint": constraint_name},
        )

    for known_constraint, (http_status, code, msg) in CONSTRAINT_ERROR_MAP.items():
        if known_constraint in raw:
            return DomainError(
                code=code,
                message=msg,
                status_code=http_status,
                details={"constraint": known_constraint},
            )

    if "INVOICE_IMMUTABLE" in raw:
        return DomainError(
            code="INVOICE_IMMUTABLE",
            message="Issued, paid, or cancelled invoices cannot be modified.",
            status_code=status.HTTP_409_CONFLICT,
        )
    if "INVALID_STATUS_TRANSITION" in raw:
        return DomainError(
            code="INVALID_STATUS_TRANSITION",
            message="Invalid invoice status transition.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    if "Deleting from" in raw and "is not allowed" in raw:
        return DomainError(
            code="INVOICE_IMMUTABLE",
            message="Deleting protected financial or student records is not allowed.",
            status_code=status.HTTP_409_CONFLICT,
        )
    if "rows are immutable" in raw:
        return DomainError(
            code="INVOICE_IMMUTABLE",
            message="Payment records are immutable.",
            status_code=status.HTTP_409_CONFLICT,
        )

    return DomainError(
        code="CONFLICT",
        message="Database constraint violation.",
        status_code=status.HTTP_409_CONFLICT,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register domain, validation, and database error handlers on the FastAPI app."""

    @app.exception_handler(DomainError)
    def handle_domain_error(_request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        )

    @app.exception_handler(RequestValidationError)
    def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [
            {
                "path": ".".join(str(part) for part in err.get("loc", []) if part != "body"),
                "message": err.get("msg", "Invalid value"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed.",
                "details": {"fields": fields},
            },
        )

    @app.exception_handler(IntegrityError)
    def handle_integrity_error(_request: Request, exc: IntegrityError) -> JSONResponse:
        domain_err = map_db_exception(exc)
        return JSONResponse(
            status_code=domain_err.status_code,
            content={
                "code": domain_err.code,
                "message": domain_err.message,
                "details": domain_err.details,
            },
        )

    @app.exception_handler(InternalError)
    def handle_internal_db_error(_request: Request, exc: InternalError) -> JSONResponse:
        domain_err = map_db_exception(exc)
        return JSONResponse(
            status_code=domain_err.status_code,
            content={
                "code": domain_err.code,
                "message": domain_err.message,
                "details": domain_err.details,
            },
        )

    @app.exception_handler(ProgrammingError)
    def handle_programming_error(_request: Request, exc: ProgrammingError) -> JSONResponse:
        domain_err = map_db_exception(exc)
        return JSONResponse(
            status_code=domain_err.status_code,
            content={
                "code": domain_err.code,
                "message": domain_err.message,
                "details": domain_err.details,
            },
        )
