from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.money import Money

TeacherStatus = Literal["active", "inactive", "resigned"]


class TeacherRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    teacher_no: str
    full_name: str
    phone: str | None
    email: str | None
    address: str | None
    salary: Money
    joining_date: date | None
    status: TeacherStatus
    created_at: datetime
    updated_at: datetime


class TeacherCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=150)
    address: str | None = None
    salary: Money = Field(default=Decimal("0.00"), ge=Decimal("0"))
    joining_date: date | None = None


class TeacherUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=150)
    address: str | None = None
    salary: Money | None = Field(default=None, ge=Decimal("0"))
    joining_date: date | None = None


class TeacherStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TeacherStatus


class TeacherListResponse(BaseModel):
    items: list[TeacherRead]
    total: int
    page: int
    page_size: int


class TeacherAttendanceHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    attendance_date: date
    status: Literal["present", "absent", "late", "leave"]
    remarks: str | None
    created_at: datetime
