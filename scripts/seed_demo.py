"""Seed an initial academic year and sample books/students into the dev database if empty."""

from datetime import date
from decimal import Decimal

from sqlalchemy import select

from app.core.db import unit_of_work
from app.core.deps import ActionContext, Actor
from app.modules.academic.models import AcademicYear, SchoolClass
from app.modules.academic.schemas import AcademicYearCreate
from app.modules.academic.service import create_academic_year
from app.modules.books.schemas import BookCreate, BookPackageCreate
from app.modules.books.service import create_book, create_package

CTX = ActionContext(actor=Actor(), source="system")


def main() -> None:
    with unit_of_work() as db:
        existing = db.scalar(select(AcademicYear.id).limit(1))
        if existing is not None:
            print("Database already has academic years; skipping seed.")
            return

        yr = create_academic_year(
            AcademicYearCreate(
                year_name="2026-2027",
                start_date=date(2026, 4, 1),
                end_date=date(2027, 3, 31),
                is_current=True,
            ),
            CTX,
            session=db,
        )
        cls5 = db.scalar(select(SchoolClass).where(SchoolClass.sort_order == 5))
        if cls5 is not None:
            books = [
                create_book(
                    BookCreate(
                        class_id=cls5.id,
                        book_name=name,
                        individual_price=Decimal(price),
                    ),
                    CTX,
                    session=db,
                )
                for name, price in (
                    ("Mathematics", "400.00"),
                    ("English", "350.00"),
                    ("Science", "450.00"),
                    ("Urdu", "300.00"),
                    ("Computer", "500.00"),
                )
            ]
            create_package(
                BookPackageCreate(
                    class_id=cls5.id,
                    academic_year_id=yr.id,
                    package_name="Class 5 Complete Course",
                    package_price=Decimal("1800.00"),
                    book_ids=[b.id for b in books],
                ),
                CTX,
                session=db,
            )
        print("Seeded 2026-2027 academic year and Class 5 sample course package.")


if __name__ == "__main__":
    main()
