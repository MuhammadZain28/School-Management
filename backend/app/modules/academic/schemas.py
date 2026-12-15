from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.money import Money


class SchoolClassRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    class_name: str
    sort_order: int
    monthly_fee: Money
    admission_fee: Money
    is_active: bool


class SchoolClassCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    class_name: str = Field(min_length=1, max_length=30)
    sort_order: int = Field(ge=1, le=32767)
    monthly_fee: Money = Field(default=Decimal("0.00"), ge=Decimal("0"))
    admission_fee: Money = Field(default=Decimal("0.00"), ge=Decimal("0"))
    is_active: bool = True


class SchoolClassUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    class_name: str | None = Field(default=None, min_length=1, max_length=30)
    sort_order: int | None = Field(default=None, ge=1, le=32767)
    monthly_fee: Money | None = Field(default=None, ge=Decimal("0"))
    admission_fee: Money | None = Field(default=None, ge=Decimal("0"))
    is_active: bool | None = None


class AcademicYearRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    year_name: str
    start_date: date
    end_date: date
    is_current: bool
    created_at: datetime


class AcademicYearCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    year_name: str = Field(min_length=2, max_length=20)
    start_date: date
    end_date: date
    is_current: bool = False

    @model_validator(mode="after")
    def validate_dates(self) -> "AcademicYearCreate":
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date")
        return self


class AcademicYearUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    year_name: str | None = Field(default=None, min_length=2, max_length=20)
    start_date: date | None = None
    end_date: date | None = None


PromotionAction = Literal["promote", "repeat", "left", "graduate"]


class PromotionPreviewItem(BaseModel):
    enrollment_id: int
    student_id: int
    admission_no: str
    full_name: str
    father_name: str
    current_class_id: int
    current_class_name: str
    current_sort_order: int
    current_roll_number: int
    current_monthly_fee: Money
    proposed_action: PromotionAction
    proposed_class_id: int | None
    proposed_class_name: str | None
    proposed_monthly_fee: Money
    already_enrolled_in_target: bool


class PromotionPreviewResponse(BaseModel):
    from_year_id: int
    from_year_name: str
    target_year_id: int
    target_year_name: str
    items: list[PromotionPreviewItem]


class PromotionCommitItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    student_id: int
    action: PromotionAction
    target_class_id: int | None = None
    monthly_fee: Money | None = Field(default=None, ge=0)


class PromotionCommitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    from_year_id: int
    items: list[PromotionCommitItem]


class PromotionCommitResult(BaseModel):
    promoted: int
    repeated: int
    left: int
    graduated: int
    skipped: list[int]
