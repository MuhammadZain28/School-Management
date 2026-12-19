"""Seed one realistic academic year for local development and UAT."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core import models as orm_models
from app.core.db import unit_of_work
from app.core.deps import ActionContext, Actor
from app.modules.academic.models import AcademicYear, SchoolClass
from app.modules.academic.schemas import AcademicYearCreate, SchoolClassUpdate
from app.modules.academic.service import create_academic_year, update_class
from app.modules.attendance.schemas import (
    StudentAttendanceMarkInput,
    StudentAttendanceSaveRequest,
    TeacherAttendanceMarkInput,
    TeacherAttendanceSaveRequest,
)
from app.modules.attendance.service import save_student_attendance, save_teacher_attendance
from app.modules.books.models import Book
from app.modules.books.schemas import BookCreate, BookPackageCreate
from app.modules.books.service import create_book, create_package
from app.modules.fees.schemas import (
    BookSelectionInput,
    CancelInvoiceRequest,
    MonthlyGenerateRequest,
    PaymentCreateRequest,
)
from app.modules.fees.service import (
    cancel_invoice,
    generate_monthly_invoices,
    issue_invoice,
    pay_invoice,
)
from app.modules.settings.schemas import AppSettingsUpdate, SchoolProfile
from app.modules.settings.service import update_settings
from app.modules.students.models import Student, StudentEnrollment
from app.modules.students.schemas import (
    AdmissionCreateRequest,
    StudentStatusChangeRequest,
)
from app.modules.students.service import admit_student, change_student_status
from app.modules.teachers.models import Teacher
from app.modules.teachers.schemas import TeacherCreate
from app.modules.teachers.service import create_teacher

_ORM_MODELS = orm_models

CTX = ActionContext(actor=Actor(), source="system")
YEAR_NAME = "2026-2027"
YEAR_START = date(2026, 4, 1)
YEAR_END = date(2027, 3, 31)
YEAR_MONTHS = (
    *((2026, month) for month in range(4, 13)),
    *((2027, month) for month in range(1, 4)),
)
Gender = Literal["male", "female", "other"]
AttendanceStatus = Literal["present", "absent", "late", "leave"]

CLASS_DEFAULTS: tuple[tuple[str, int, str, str], ...] = (
    ("PlayGroup", 1, "1800.00", "3000.00"),
    ("Nursery", 2, "2200.00", "3500.00"),
    ("Prep", 3, "2500.00", "4000.00"),
    ("Class 1", 4, "2800.00", "4500.00"),
    ("Class 2", 5, "3000.00", "4500.00"),
    ("Class 3", 6, "3200.00", "5000.00"),
    ("Class 4", 7, "3500.00", "5000.00"),
    ("Class 5", 8, "3800.00", "5500.00"),
    ("Class 6", 9, "4100.00", "5500.00"),
    ("Class 7", 10, "4400.00", "6000.00"),
    ("Class 8", 11, "4700.00", "6000.00"),
    ("Class 9", 12, "5000.00", "6500.00"),
    ("Class 10", 13, "5300.00", "7000.00"),
)

STUDENT_NAMES: tuple[tuple[str, str, Gender], ...] = (
    ("Ayaan Khan", "Imran Khan", "male"),
    ("Maham Noor", "Adnan Noor", "female"),
    ("Hamza Ali", "Tahir Ali", "male"),
    ("Zoya Ahmed", "Bilal Ahmed", "female"),
    ("Rayyan Malik", "Usman Malik", "male"),
    ("Areeba Shah", "Kashif Shah", "female"),
    ("Saad Raza", "Farhan Raza", "male"),
    ("Inaya Qureshi", "Sohail Qureshi", "female"),
    ("Muhammad Hassan", "Kamran Hassan", "male"),
    ("Hiba Siddiqui", "Naveed Siddiqui", "female"),
    ("Arham Javed", "Javed Iqbal", "male"),
    ("Manha Tariq", "Tariq Mahmood", "female"),
    ("Daniyal Hussain", "Faisal Hussain", "male"),
    ("Eman Fatima", "Noman Fatima", "female"),
    ("Umar Farooq", "Farooq Ahmed", "male"),
    ("Maryam Zaidi", "Hassan Zaidi", "female"),
    ("Ibrahim Saleem", "Saleem Akhtar", "male"),
    ("Sana Ilyas", "Ilyas Ahmed", "female"),
    ("Ayan Nawaz", "Nawaz Sharif", "male"),
    ("Laiba Mansoor", "Mansoor Ali", "female"),
    ("Talha Shahid", "Shahid Mahmood", "male"),
    ("Nida Aslam", "Aslam Khan", "female"),
    ("Rayan Butt", "Amjad Butt", "male"),
    ("Amna Khalid", "Khalid Mehmood", "female"),
    ("Abdullah Mirza", "Arsalan Mirza", "male"),
    ("Khadija Nadeem", "Nadeem Akbar", "female"),
    ("Ali Raza", "Raza Haider", "male"),
    ("Hania Akram", "Akram Sheikh", "female"),
    ("Musa Baig", "Shahbaz Baig", "male"),
    ("Noor Zahra", "Zahid Abbas", "female"),
    ("Shayan Sheikh", "Adeel Sheikh", "male"),
    ("Ayla Anwar", "Anwar Hussain", "female"),
    ("Zain Abbas", "Abbas Khan", "male"),
    ("Rabia Hanif", "Hanif Malik", "female"),
    ("Huzaifa Jamal", "Jamal Khan", "male"),
    ("Mehak Iqbal", "Iqbal Ahmed", "female"),
    ("Rohail Yousaf", "Yousaf Ali", "male"),
    ("Fatima Noor", "Noor Muhammad", "female"),
    ("Ahmed Naveed", "Naveed Akram", "male"),
)

TEACHERS: tuple[tuple[str, str, str, str], ...] = (
    ("Sana Tariq", "03001234501", "sana.tariq@example.test", "42000.00"),
    ("Usman Hafeez", "03001234502", "usman.hafeez@example.test", "47000.00"),
    ("Nadia Khalil", "03001234503", "nadia.khalil@example.test", "45000.00"),
    ("Bilal Saeed", "03001234504", "bilal.saeed@example.test", "44000.00"),
    ("Amina Farooq", "03001234505", "amina.farooq@example.test", "48000.00"),
    ("Kamran Jamil", "03001234506", "kamran.jamil@example.test", "52000.00"),
    ("Iqra Shah", "03001234507", "iqra.shah@example.test", "43000.00"),
    ("Haroon Rashid", "03001234508", "haroon.rashid@example.test", "50000.00"),
)


@dataclass(frozen=True)
class SeedSummary:
    students: int
    teachers: int
    books: int
    packages: int
    invoices: int
    payments: int
    attendance_records: int


def _set_clock(target_date: date) -> None:
    clock.set_clock_override(datetime.combine(target_date, datetime.min.time(), tzinfo=UTC))


def _class_books(class_name: str) -> tuple[str, ...]:
    if class_name in {"PlayGroup", "Nursery", "Prep"}:
        return ("English", "Urdu", "Mathematics", "General Knowledge")
    return (
        "English",
        "Urdu",
        "Mathematics",
        "General Science",
        "Computer Science",
    )


def _student_dob(class_order: int, index: int) -> date:
    age = max(4, class_order + 3)
    return date(YEAR_START.year - age, 2 + (index % 9), 3 + (index % 20))


def _attendance_dates() -> tuple[date, ...]:
    dates: list[date] = []
    for year, month in YEAR_MONTHS:
        dates.append(date(year, month, 5))
        dates.append(date(year, month, 15))
    return tuple(dates)


def _seed_classes(db: Session) -> dict[str, SchoolClass]:
    classes: dict[str, SchoolClass] = {}
    for name, sort_order, monthly_fee, admission_fee in CLASS_DEFAULTS:
        school_class = db.scalar(select(SchoolClass).where(SchoolClass.sort_order == sort_order))
        if school_class is None or school_class.class_name != name:
            raise RuntimeError(f"Expected seeded class '{name}' at sort order {sort_order}.")
        update_class(
            school_class.id,
            SchoolClassUpdate(
                monthly_fee=Decimal(monthly_fee),
                admission_fee=Decimal(admission_fee),
            ),
            CTX,
            session=db,
        )
        classes[name] = school_class
    return classes


def _seed_books_and_packages(
    db: Session,
    classes: dict[str, SchoolClass],
) -> dict[str, tuple[list[Book], int]]:
    result: dict[str, tuple[list[Book], int]] = {}
    academic_year_id = db.scalar(select(AcademicYear.id).where(AcademicYear.year_name == YEAR_NAME))
    if academic_year_id is None:
        raise RuntimeError(f"Academic year {YEAR_NAME} was not created.")

    for class_name, school_class in classes.items():
        books = [
            create_book(
                BookCreate(
                    class_id=school_class.id,
                    book_name=book_name,
                    individual_price=Decimal("300.00") + Decimal(index * 40),
                ),
                CTX,
                session=db,
            )
            for index, book_name in enumerate(_class_books(class_name))
        ]
        package_price = sum((book.individual_price for book in books), Decimal("0"))
        package = create_package(
            BookPackageCreate(
                class_id=school_class.id,
                academic_year_id=academic_year_id,
                package_name=f"{class_name} Complete Course",
                package_price=package_price - Decimal("100.00"),
                book_ids=[book.id for book in books],
            ),
            CTX,
            session=db,
        )
        result[class_name] = (books, package.id)
    return result


def _seed_students(
    db: Session,
    classes: dict[str, SchoolClass],
    course_data: dict[str, tuple[list[Book], int]],
) -> tuple[list[Student], list[StudentEnrollment]]:
    students: list[Student] = []
    enrollments: list[StudentEnrollment] = []

    for index, (full_name, father_name, gender) in enumerate(STUDENT_NAMES):
        class_name, _, monthly_fee, admission_fee = CLASS_DEFAULTS[index % len(CLASS_DEFAULTS)]
        school_class = classes[class_name]
        books, package_id = course_data[class_name]
        admission_date = YEAR_START + timedelta(days=(index % 15))
        _set_clock(admission_date)

        if index % 3 == 0:
            book_selection = BookSelectionInput(
                mode="package",
                package_id=package_id,
                excluded_book_ids=[books[-1].id] if index % 9 == 0 else [],
            )
        elif index % 3 == 1:
            book_selection = BookSelectionInput(
                mode="individual",
                book_ids=[books[0].id, books[1].id],
            )
        else:
            book_selection = BookSelectionInput(mode="none")

        result = admit_student(
            AdmissionCreateRequest(
                full_name=full_name,
                father_name=father_name,
                contact_number=f"0300{index + 1000000}",
                address=f"{index + 1} Model Town, Lahore",
                date_of_birth=_student_dob(index % len(CLASS_DEFAULTS) + 1, index),
                gender=gender,
                admission_date=admission_date,
                class_id=school_class.id,
                monthly_fee=Decimal(monthly_fee),
                admission_fee=Decimal(admission_fee),
                generate_admission_invoice=True,
                books=book_selection,
            ),
            CTX,
            session=db,
        )
        student = db.get(Student, result.student.id)
        enrollment = db.get(StudentEnrollment, result.enrollment.id)
        if student is None or enrollment is None:
            raise RuntimeError("Seeded student or enrollment could not be reloaded.")
        students.append(student)
        enrollments.append(enrollment)

        if result.invoice is not None and index % 5 < 3:
            _set_clock(admission_date + timedelta(days=2))
            pay_invoice(
                result.invoice.id,
                PaymentCreateRequest(payment_method="cash"),
                CTX,
                session=db,
            )

    for student in (students[8], students[21]):
        _set_clock(date(2026, 10, 1))
        change_student_status(
            student.id,
            StudentStatusChangeRequest(status="left"),
            CTX,
            session=db,
        )

    return students, enrollments


def _seed_teachers(db: Session) -> list[Teacher]:
    teachers = [
        create_teacher(
            TeacherCreate(
                full_name=name,
                phone=phone,
                email=email,
                address=f"{index + 1} Gulberg, Lahore",
                salary=Decimal(salary),
                joining_date=date(2026, 3, 1 + index),
            ),
            CTX,
            session=db,
        )
        for index, (name, phone, email, salary) in enumerate(TEACHERS)
    ]
    return teachers


def _seed_attendance(
    db: Session,
    classes: dict[str, SchoolClass],
    enrollments: list[StudentEnrollment],
    teachers: list[Teacher],
) -> int:
    active_enrollments = [item for item in enrollments if item.status == "active"]
    by_class: dict[int, list[StudentEnrollment]] = {}
    for enrollment in active_enrollments:
        by_class.setdefault(enrollment.class_id, []).append(enrollment)

    records = 0
    for attendance_date in _attendance_dates():
        _set_clock(attendance_date)
        for school_class in classes.values():
            class_enrollments = by_class.get(school_class.id, [])
            if not class_enrollments:
                continue
            save_student_attendance(
                StudentAttendanceSaveRequest(
                    class_id=school_class.id,
                    attendance_date=attendance_date,
                    records=[
                        StudentAttendanceMarkInput(
                            enrollment_id=enrollment.id,
                            status=_attendance_status(index, attendance_date.day),
                            remarks=(
                                "Late arrival"
                                if _attendance_status(index, attendance_date.day) == "late"
                                else None
                            ),
                        )
                        for index, enrollment in enumerate(class_enrollments)
                    ],
                ),
                CTX,
                session=db,
            )
            records += len(class_enrollments)

        save_teacher_attendance(
            TeacherAttendanceSaveRequest(
                attendance_date=attendance_date,
                records=[
                    TeacherAttendanceMarkInput(
                        teacher_id=teacher.id,
                        status=_attendance_status(index, attendance_date.day),
                        remarks=None,
                    )
                    for index, teacher in enumerate(teachers)
                ],
            ),
            CTX,
            session=db,
        )
        records += len(teachers)
    return records


def _attendance_status(index: int, day: int) -> AttendanceStatus:
    value = index + day
    if value % 23 == 0:
        return "leave"
    if value % 17 == 0:
        return "absent"
    if value % 11 == 0:
        return "late"
    return "present"


def _seed_monthly_invoices(db: Session) -> tuple[int, int, int]:
    invoice_count = 0
    payment_count = 0
    cancelled_count = 0

    for year, month in YEAR_MONTHS:
        invoice_date = date(year, month, 5)
        _set_clock(invoice_date)
        result = generate_monthly_invoices(
            MonthlyGenerateRequest(
                month=month,
                year=year,
                dry_run=False,
                paper_money=Decimal("500.00")
                if (month, year) in {(4, 2026), (8, 2026), (12, 2026)}
                else None,
            ),
            CTX,
            session=db,
        )
        invoice_count += result.created

        for index, invoice_id in enumerate(result.invoice_ids):
            _set_clock(invoice_date)
            issue_invoice(invoice_id, CTX, session=db)
            if index == 0 and month == 6:
                cancel_invoice(
                    invoice_id,
                    CancelInvoiceRequest(reason="Demo cancellation for report testing."),
                    CTX,
                    session=db,
                )
                cancelled_count += 1
                continue
            if (index + month) % 10 < 7:
                _set_clock(invoice_date + timedelta(days=2))
                pay_invoice(
                    invoice_id,
                    PaymentCreateRequest(
                        payment_method=("cash", "bank_transfer", "card")[index % 3],
                        notes="Seeded demo payment.",
                    ),
                    CTX,
                    session=db,
                )
                payment_count += 1

    return invoice_count, payment_count, cancelled_count


def seed_demo(db: Session) -> SeedSummary:
    update_settings(
        AppSettingsUpdate(
            school_profile=SchoolProfile(
                name="Al-Noor Grammar School",
                address="Model Town, Lahore",
                phone="042-111-222-333",
                email="office@alnoor.example.test",
            )
        ),
        CTX,
        session=db,
    )
    create_academic_year(
        AcademicYearCreate(
            year_name=YEAR_NAME,
            start_date=YEAR_START,
            end_date=YEAR_END,
            is_current=True,
        ),
        CTX,
        session=db,
    )
    classes = _seed_classes(db)
    course_data = _seed_books_and_packages(db, classes)
    students, enrollments = _seed_students(db, classes, course_data)
    teachers = _seed_teachers(db)
    attendance_count = _seed_attendance(db, classes, enrollments, teachers)
    invoice_count, payment_count, _ = _seed_monthly_invoices(db)

    return SeedSummary(
        students=len(students),
        teachers=len(teachers),
        books=int(db.scalar(select(func.count()).select_from(Book)) or 0),
        packages=len(course_data),
        invoices=invoice_count,
        payments=payment_count,
        attendance_records=attendance_count,
    )


def main() -> None:
    with unit_of_work() as db:
        existing = db.scalar(select(AcademicYear.id).where(AcademicYear.year_name == YEAR_NAME))
        if existing is not None:
            print(f"Academic year {YEAR_NAME} is already seeded; skipping.")
            return

        try:
            summary = seed_demo(db)
        finally:
            clock.set_clock_override(None)

        print(
            f"Seeded {YEAR_NAME}: {summary.students} students, {summary.teachers} teachers, "
            f"{summary.books} books, {summary.packages} packages, {summary.invoices} monthly "
            f"invoices, {summary.payments} monthly payments, and "
            f"{summary.attendance_records} attendance records."
        )


if __name__ == "__main__":
    main()
