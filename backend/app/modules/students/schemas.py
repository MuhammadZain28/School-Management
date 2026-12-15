from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.money import Money
from app.modules.fees.schemas import BookSelectionInput, InvoiceDetailRead, InvoiceSummaryRead

GenderType = Literal["male", "female", "other"]
StudentStatus = Literal["active", "left", "graduated"]
EnrollmentStatus = Literal["active", "promoted", "left", "completed"]


class StudentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    admission_no: str
    full_name: str
    father_name: str
    contact_number: str | None
    address: str | None
    date_of_birth: date | None
    gender: GenderType | None
    admission_date: date
    status: StudentStatus
    voice_command_id: int | None = None
    created_at: datetime
    updated_at: datetime


class EnrollmentRead(BaseModel):
    id: int
    student_id: int
    class_id: int
    class_name: str
    academic_year_id: int
    year_name: str
    roll_number: int
    monthly_fee: Money
    admission_fee: Money
    enrollment_date: date
    status: EnrollmentStatus
    created_at: datetime


class AdmissionCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=150)
    father_name: str = Field(min_length=1, max_length=150)
    contact_number: str | None = Field(default=None, max_length=30)
    address: str | None = None
    date_of_birth: date | None = None
    gender: GenderType | None = None
    admission_date: date
    class_id: int
    monthly_fee: Money = Field(ge=Decimal("0"))
    admission_fee: Money = Field(default=Decimal("0.00"), ge=Decimal("0"))
    generate_admission_invoice: bool = True
    books: BookSelectionInput = Field(default_factory=BookSelectionInput)


class AdmissionCreateResponse(BaseModel):
    student: StudentRead
    enrollment: EnrollmentRead
    invoice: InvoiceDetailRead | None = None


class StudentListItem(BaseModel):
    id: int
    admission_no: str
    full_name: str
    father_name: str
    contact_number: str | None
    admission_date: date
    status: StudentStatus
    current_enrollment_id: int | None = None
    current_class_id: int | None = None
    current_class_name: str | None = None
    current_academic_year_id: int | None = None
    current_year_name: str | None = None
    current_roll_number: int | None = None
    current_monthly_fee: Money | None = None


class StudentListResponse(BaseModel):
    items: list[StudentListItem]
    total: int
    page: int
    page_size: int


class StudentDetailRead(StudentRead):
    current_enrollment: EnrollmentRead | None = None


class StudentUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    father_name: str | None = Field(default=None, min_length=1, max_length=150)
    contact_number: str | None = Field(default=None, max_length=30)
    address: str | None = None
    date_of_birth: date | None = None
    gender: GenderType | None = None


class StudentStatusChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: StudentStatus
    class_id: int | None = None
    monthly_fee: Money | None = Field(default=None, ge=Decimal("0"))


class EnrollmentUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    class_id: int | None = None
    monthly_fee: Money | None = Field(default=None, ge=Decimal("0"))


class StudentAttendanceHistoryItem(BaseModel):
    id: int
    enrollment_id: int
    academic_year_id: int
    year_name: str
    class_name: str
    attendance_date: date
    status: Literal["present", "absent", "late", "leave"]
    remarks: str | None
    created_at: datetime


class StudentInvoicesResponse(BaseModel):
    items: list[InvoiceSummaryRead]
