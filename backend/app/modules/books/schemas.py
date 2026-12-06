from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.core.money import Money


class BookRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    class_id: int
    book_name: str
    individual_price: Money
    is_active: bool
    created_at: datetime


class BookCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    class_id: int
    book_name: str = Field(min_length=1, max_length=150)
    individual_price: Money = Field(ge=Decimal("0"))
    is_active: bool = True


class BookUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    book_name: str | None = Field(default=None, min_length=1, max_length=150)
    individual_price: Money | None = Field(default=None, ge=Decimal("0"))
    is_active: bool | None = None


class PackageItemBookRead(BaseModel):
    book_id: int
    book_name: str
    individual_price: Money
    is_active: bool


class BookPackageRead(BaseModel):
    id: int
    class_id: int
    class_name: str
    academic_year_id: int
    year_name: str
    package_name: str
    package_price: Money
    is_active: bool
    created_at: datetime
    items: list[PackageItemBookRead]


class BookPackageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    class_id: int
    academic_year_id: int
    package_name: str = Field(min_length=1, max_length=150)
    package_price: Money = Field(ge=Decimal("0"))
    is_active: bool = True
    book_ids: list[int] = Field(default_factory=list)


class BookPackageUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    package_name: str | None = Field(default=None, min_length=1, max_length=150)
    package_price: Money | None = Field(default=None, ge=Decimal("0"))
    is_active: bool | None = None


class BookPackageItemsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    book_ids: list[int]


class CopyPackagesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    from_year_id: int
    to_year_id: int
    price_adjustment: Money = Decimal("0.00")


class CopyPackagesResult(BaseModel):
    copied: int
    skipped: int


class ClassBookOptionsResponse(BaseModel):
    class_id: int
    academic_year_id: int
    packages: list[BookPackageRead]
    books: list[BookRead]
