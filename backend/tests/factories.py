from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import ActionContext, Actor
from app.modules.academic.models import AcademicYear, SchoolClass
from app.modules.academic.schemas import AcademicYearCreate
from app.modules.academic.service import create_academic_year
from app.modules.books.models import Book
from app.modules.books.schemas import BookCreate, BookPackageCreate, BookPackageRead
from app.modules.books.service import create_book, create_package
from app.modules.students.schemas import AdmissionCreateRequest, AdmissionCreateResponse
from app.modules.students.service import admit_student
from app.modules.teachers.models import Teacher
from app.modules.teachers.schemas import TeacherCreate
from app.modules.teachers.service import create_teacher

DEFAULT_CTX = ActionContext(actor=Actor(), source="ui", voice_command_id=None)


def make_academic_year(
    db: Session,
    year_name: str = "2026-2027",
    start_date: date = date(2026, 4, 1),
    end_date: date = date(2027, 3, 31),
    is_current: bool = True,
) -> AcademicYear:
    return create_academic_year(
        AcademicYearCreate(
            year_name=year_name,
            start_date=start_date,
            end_date=end_date,
            is_current=is_current,
        ),
        DEFAULT_CTX,
        session=db,
    )


def get_class_by_order(db: Session, sort_order: int) -> SchoolClass:
    cls = db.scalar(select(SchoolClass).where(SchoolClass.sort_order == sort_order + 3))
    assert cls is not None
    return cls


def make_book(
    db: Session,
    class_id: int,
    name: str,
    price: str | Decimal,
) -> Book:
    return create_book(
        BookCreate(class_id=class_id, book_name=name, individual_price=Decimal(price)),
        DEFAULT_CTX,
        session=db,
    )


def make_package(
    db: Session,
    class_id: int,
    academic_year_id: int,
    name: str,
    price: str | Decimal,
    book_ids: list[int],
) -> BookPackageRead:
    return create_package(
        BookPackageCreate(
            class_id=class_id,
            academic_year_id=academic_year_id,
            package_name=name,
            package_price=Decimal(price),
            book_ids=book_ids,
        ),
        DEFAULT_CTX,
        session=db,
    )


def make_student(
    db: Session,
    *,
    full_name: str = "Ali Ahmed",
    father_name: str = "Ahmed Raza",
    class_order: int = 5,
    monthly_fee: str = "2000.00",
    admission_fee: str = "5000.00",
    admission_date: date = date(2026, 4, 5),
    generate_admission_invoice: bool = False,
) -> AdmissionCreateResponse:
    cls = get_class_by_order(db, class_order)
    return admit_student(
        AdmissionCreateRequest(
            full_name=full_name,
            father_name=father_name,
            contact_number="03001234567",
            address="Lahore",
            date_of_birth=date(2015, 3, 15),
            gender="male",
            admission_date=admission_date,
            class_id=cls.id,
            monthly_fee=Decimal(monthly_fee),
            admission_fee=Decimal(admission_fee),
            generate_admission_invoice=generate_admission_invoice,
        ),
        DEFAULT_CTX,
        session=db,
    )


def make_teacher(db: Session, full_name: str = "Sana Tariq") -> Teacher:
    return create_teacher(
        TeacherCreate(
            full_name=full_name,
            phone="03219876543",
            salary=Decimal("35000.00"),
            joining_date=date(2026, 1, 10),
        ),
        DEFAULT_CTX,
        session=db,
    )
