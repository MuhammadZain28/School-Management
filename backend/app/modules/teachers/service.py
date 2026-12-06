from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.db import unit_of_work
from app.core.deps import ActionContext, write_audit_log
from app.core.errors import NotFoundError
from app.core.money import quantize_2dp
from app.core.sequences import next_number
from app.modules.attendance.models import TeacherAttendance
from app.modules.teachers.models import Teacher
from app.modules.teachers.schemas import (
    TeacherCreate,
    TeacherListResponse,
    TeacherRead,
    TeacherStatusUpdate,
    TeacherUpdate,
)


def list_teachers(
    q: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
    session: Session | None = None,
) -> TeacherListResponse:
    with unit_of_work(session) as db:
        stmt = select(Teacher)
        count_stmt = select(func.count()).select_from(Teacher)

        if q and q.strip():
            term = f"%{q.strip()}%"
            cond = or_(
                Teacher.full_name.ilike(term),
                Teacher.phone.ilike(term),
                Teacher.teacher_no.ilike(term),
            )
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)
        if status:
            stmt = stmt.where(Teacher.status == status)
            count_stmt = count_stmt.where(Teacher.status == status)

        total = int(db.scalar(count_stmt) or 0)
        offset = (page - 1) * page_size
        rows = list(
            db.scalars(stmt.order_by(Teacher.full_name.asc()).offset(offset).limit(page_size)).all()
        )
        return TeacherListResponse(
            items=[TeacherRead.model_validate(r) for r in rows],
            total=total,
            page=page,
            page_size=page_size,
        )


def get_teacher(teacher_id: int, session: Session | None = None) -> Teacher:
    with unit_of_work(session) as db:
        teacher = db.get(Teacher, teacher_id)
        if teacher is None:
            raise NotFoundError(f"Teacher {teacher_id} not found.")
        return teacher


def create_teacher(
    payload: TeacherCreate,
    ctx: ActionContext,
    session: Session | None = None,
) -> Teacher:
    with unit_of_work(session) as db:
        teacher_no = next_number(db, "teacher", clock.today())
        teacher = Teacher(
            teacher_no=teacher_no,
            full_name=payload.full_name.strip(),
            phone=payload.phone.strip() if payload.phone else None,
            email=payload.email.strip() if payload.email else None,
            address=payload.address.strip() if payload.address else None,
            salary=quantize_2dp(payload.salary),
            joining_date=payload.joining_date,
            status="active",
        )
        db.add(teacher)
        db.flush()
        write_audit_log(
            db,
            ctx,
            action="teacher.create",
            entity_type="teachers",
            entity_id=teacher.id,
            details={"teacher_no": teacher.teacher_no},
        )
        return teacher


def update_teacher(
    teacher_id: int,
    payload: TeacherUpdate,
    ctx: ActionContext,
    session: Session | None = None,
) -> Teacher:
    with unit_of_work(session) as db:
        teacher = db.get(Teacher, teacher_id)
        if teacher is None:
            raise NotFoundError(f"Teacher {teacher_id} not found.")
        if payload.full_name is not None:
            teacher.full_name = payload.full_name.strip()
        if payload.phone is not None:
            teacher.phone = payload.phone.strip() or None
        if payload.email is not None:
            teacher.email = payload.email.strip() or None
        if payload.address is not None:
            teacher.address = payload.address.strip() or None
        if payload.salary is not None:
            teacher.salary = quantize_2dp(payload.salary)
        if payload.joining_date is not None:
            teacher.joining_date = payload.joining_date
        write_audit_log(
            db,
            ctx,
            action="teacher.update",
            entity_type="teachers",
            entity_id=teacher.id,
        )
        db.flush()
        return teacher


def update_teacher_status(
    teacher_id: int,
    payload: TeacherStatusUpdate,
    ctx: ActionContext,
    session: Session | None = None,
) -> Teacher:
    with unit_of_work(session) as db:
        teacher = db.get(Teacher, teacher_id)
        if teacher is None:
            raise NotFoundError(f"Teacher {teacher_id} not found.")
        old_status = teacher.status
        teacher.status = payload.status
        write_audit_log(
            db,
            ctx,
            action="teacher.status",
            entity_type="teachers",
            entity_id=teacher.id,
            details={"from": old_status, "to": payload.status},
        )
        db.flush()
        return teacher


def list_teacher_attendance(
    teacher_id: int,
    session: Session | None = None,
) -> list[TeacherAttendance]:
    with unit_of_work(session) as db:
        if db.get(Teacher, teacher_id) is None:
            raise NotFoundError(f"Teacher {teacher_id} not found.")
        return list(
            db.scalars(
                select(TeacherAttendance)
                .where(TeacherAttendance.teacher_id == teacher_id)
                .order_by(TeacherAttendance.attendance_date.desc())
            ).all()
        )
