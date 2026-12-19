import subprocess
import sys
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.academic.models import AcademicYear
from app.modules.attendance.models import StudentAttendance, TeacherAttendance
from app.modules.books.models import Book, BookPackage
from app.modules.fees.models import FeeInvoice, Payment
from app.modules.students.models import Student
from app.modules.teachers.models import Teacher
from scripts.seed_demo import seed_demo


def test_seed_demo_registers_all_orm_models() -> None:
    backend_dir = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from scripts.seed_demo import seed_demo; "
                "from app.core.db import Base; "
                "assert 'voice_commands' in Base.metadata.tables;"
                "assert seed_demo is not None"
            ),
        ],
        cwd=backend_dir,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr


def test_seed_demo_creates_realistic_one_year_dataset(db_session: Session) -> None:
    summary = seed_demo(db_session)

    assert summary.students == 39
    assert summary.teachers == 8
    assert summary.books == 62
    assert summary.packages == 13
    assert summary.invoices == 444
    assert summary.payments > 0
    assert summary.attendance_records == 1080

    assert (
        db_session.scalar(
            select(func.count())
            .select_from(AcademicYear)
            .where(AcademicYear.year_name == "2026-2027")
        )
        == 1
    )
    assert db_session.scalar(select(func.count()).select_from(Student)) == 39
    assert db_session.scalar(select(func.count()).select_from(Teacher)) == 8
    assert db_session.scalar(select(func.count()).select_from(Book)) == 62
    assert db_session.scalar(select(func.count()).select_from(BookPackage)) == 13
    assert db_session.scalar(select(func.count()).select_from(FeeInvoice)) == 483
    assert db_session.scalar(select(func.count()).select_from(Payment)) == summary.payments + 24
    assert db_session.scalar(select(func.count()).select_from(StudentAttendance)) == 888
    assert db_session.scalar(select(func.count()).select_from(TeacherAttendance)) == 192
