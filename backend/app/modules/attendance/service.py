from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.core import clock
from app.core.db import unit_of_work
from app.core.deps import ActionContext, write_audit_log
from app.core.errors import DomainError, NotFoundError
from app.modules.academic.models import AcademicYear, SchoolClass
from app.modules.attendance.models import StudentAttendance, TeacherAttendance
from app.modules.attendance.schemas import (
    AttendanceSaveResult,
    StudentAttendanceRosterItem,
    StudentAttendanceRosterResponse,
    StudentAttendanceSaveRequest,
    TeacherAttendanceRosterItem,
    TeacherAttendanceRosterResponse,
    TeacherAttendanceSaveRequest,
)
from app.modules.settings.service import get_settings
from app.modules.students.models import Student, StudentEnrollment
from app.modules.teachers.models import Teacher


def _resolve_academic_year_for_date(db: Session, target_date: date) -> AcademicYear:
    year = db.scalar(
        select(AcademicYear)
        .where(
            AcademicYear.start_date <= target_date,
            AcademicYear.end_date >= target_date,
        )
        .order_by(AcademicYear.is_current.desc(), AcademicYear.start_date.desc())
    )
    if year is None:
        year = db.scalar(select(AcademicYear).where(AcademicYear.is_current.is_(True)))
    if year is None:
        raise DomainError(
            code="NO_CURRENT_ACADEMIC_YEAR",
            message="No academic year is configured for attendance.",
        )
    return year


def _validate_attendance_date(db: Session, target_date: date) -> None:
    cfg = get_settings(session=db)
    if not cfg.attendance_allow_future_dates and target_date > clock.today(cfg.school_timezone):
        raise DomainError(
            code="FUTURE_DATE_NOT_ALLOWED",
            message="Marking attendance for future dates is disabled in settings.",
        )


def get_student_attendance_roster(
    class_id: int,
    attendance_date: date,
    session: Session | None = None,
) -> StudentAttendanceRosterResponse:
    with unit_of_work(session) as db:
        school_class = db.get(SchoolClass, class_id)
        if school_class is None:
            raise NotFoundError(f"Class {class_id} not found.")
        year = _resolve_academic_year_for_date(db, attendance_date)

        rows = db.execute(
            select(StudentEnrollment, Student, StudentAttendance)
            .join(Student, Student.id == StudentEnrollment.student_id)
            .outerjoin(
                StudentAttendance,
                (StudentAttendance.enrollment_id == StudentEnrollment.id)
                & (StudentAttendance.attendance_date == attendance_date),
            )
            .where(
                StudentEnrollment.class_id == class_id,
                StudentEnrollment.academic_year_id == year.id,
                StudentEnrollment.status == "active",
                Student.status == "active",
            )
            .order_by(StudentEnrollment.roll_number.asc(), Student.full_name.asc())
        ).all()

        return StudentAttendanceRosterResponse(
            class_id=school_class.id,
            class_name=school_class.class_name,
            academic_year_id=year.id,
            year_name=year.year_name,
            attendance_date=attendance_date,
            items=[
                StudentAttendanceRosterItem(
                    enrollment_id=enr.id,
                    student_id=st.id,
                    admission_no=st.admission_no,
                    roll_number=enr.roll_number,
                    full_name=st.full_name,
                    father_name=st.father_name,
                    status=att.status if att else None,  # type: ignore[arg-type]
                    remarks=att.remarks if att else None,
                )
                for enr, st, att in rows
            ],
        )


def save_student_attendance(
    payload: StudentAttendanceSaveRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> AttendanceSaveResult:
    with unit_of_work(session) as db:
        if db.get(SchoolClass, payload.class_id) is None:
            raise NotFoundError(f"Class {payload.class_id} not found.")
        _validate_attendance_date(db, payload.attendance_date)

        if not payload.records:
            return AttendanceSaveResult(saved_count=0, attendance_date=payload.attendance_date)

        enr_ids = [r.enrollment_id for r in payload.records]
        rows = db.execute(
            select(StudentEnrollment, Student)
            .join(Student, Student.id == StudentEnrollment.student_id)
            .where(StudentEnrollment.id.in_(enr_ids))
        ).all()
        by_enr_id = {enr.id: (enr, st) for enr, st in rows}

        values = []
        for rec in payload.records:
            pair = by_enr_id.get(rec.enrollment_id)
            if pair is None:
                raise NotFoundError(f"Enrollment {rec.enrollment_id} not found.")
            enr, st = pair
            if st.status != "active" or enr.status != "active":
                raise DomainError(
                    code="ENROLLMENT_NOT_ACTIVE",
                    message=f"Cannot mark attendance for inactive/left student {st.full_name}.",
                    details={"enrollment_id": enr.id, "student_id": st.id},
                )
            if enr.class_id != payload.class_id:
                raise DomainError(
                    code="CONFLICT",
                    message="Enrollment does not belong to the selected class.",
                    status_code=422,
                )
            values.append(
                {
                    "enrollment_id": rec.enrollment_id,
                    "attendance_date": payload.attendance_date,
                    "status": rec.status,
                    "remarks": rec.remarks.strip() if rec.remarks else None,
                }
            )

        stmt = pg_insert(StudentAttendance).values(values)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_student_attendance",
            set_={
                "status": stmt.excluded.status,
                "remarks": stmt.excluded.remarks,
            },
        )
        db.execute(stmt)
        write_audit_log(
            db,
            ctx,
            action="attendance.students.save",
            entity_type="student_attendance",
            details={
                "class_id": payload.class_id,
                "date": payload.attendance_date.isoformat(),
                "count": len(values),
            },
        )
        db.flush()
        return AttendanceSaveResult(
            saved_count=len(values), attendance_date=payload.attendance_date
        )


def get_teacher_attendance_roster(
    attendance_date: date,
    session: Session | None = None,
) -> TeacherAttendanceRosterResponse:
    with unit_of_work(session) as db:
        rows = db.execute(
            select(Teacher, TeacherAttendance)
            .outerjoin(
                TeacherAttendance,
                (TeacherAttendance.teacher_id == Teacher.id)
                & (TeacherAttendance.attendance_date == attendance_date),
            )
            .where(Teacher.status == "active")
            .order_by(Teacher.full_name.asc())
        ).all()
        return TeacherAttendanceRosterResponse(
            attendance_date=attendance_date,
            items=[
                TeacherAttendanceRosterItem(
                    teacher_id=t.id,
                    teacher_no=t.teacher_no,
                    full_name=t.full_name,
                    phone=t.phone,
                    status=att.status if att else None,  # type: ignore[arg-type]
                    remarks=att.remarks if att else None,
                )
                for t, att in rows
            ],
        )


def save_teacher_attendance(
    payload: TeacherAttendanceSaveRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> AttendanceSaveResult:
    with unit_of_work(session) as db:
        _validate_attendance_date(db, payload.attendance_date)
        if not payload.records:
            return AttendanceSaveResult(saved_count=0, attendance_date=payload.attendance_date)

        t_ids = [r.teacher_id for r in payload.records]
        teachers = {t.id: t for t in db.scalars(select(Teacher).where(Teacher.id.in_(t_ids))).all()}

        values = []
        for rec in payload.records:
            t = teachers.get(rec.teacher_id)
            if t is None:
                raise NotFoundError(f"Teacher {rec.teacher_id} not found.")
            if t.status != "active":
                raise DomainError(
                    code="TEACHER_NOT_ACTIVE",
                    message=f"Teacher {t.full_name} is not active.",
                )
            values.append(
                {
                    "teacher_id": rec.teacher_id,
                    "attendance_date": payload.attendance_date,
                    "status": rec.status,
                    "remarks": rec.remarks.strip() if rec.remarks else None,
                }
            )

        stmt = pg_insert(TeacherAttendance).values(values)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_teacher_attendance",
            set_={
                "status": stmt.excluded.status,
                "remarks": stmt.excluded.remarks,
            },
        )
        db.execute(stmt)
        write_audit_log(
            db,
            ctx,
            action="attendance.teachers.save",
            entity_type="teacher_attendance",
            details={"date": payload.attendance_date.isoformat(), "count": len(values)},
        )
        db.flush()
        return AttendanceSaveResult(
            saved_count=len(values), attendance_date=payload.attendance_date
        )
