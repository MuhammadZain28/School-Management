from decimal import Decimal

from sqlalchemy import ColumnElement, func, or_, select, text
from sqlalchemy.orm import Session

from app.core import clock
from app.core.db import unit_of_work
from app.core.deps import ActionContext, write_audit_log
from app.core.errors import ConflictError, DomainError, NotFoundError
from app.core.money import ZERO, quantize_2dp
from app.core.sequences import next_number
from app.modules.academic.models import AcademicYear, SchoolClass
from app.modules.attendance.models import StudentAttendance
from app.modules.fees.schemas import InvoiceSummaryRead
from app.modules.fees.service import (
    create_admission_invoice_in_tx,
    get_invoice_detail,
    list_invoices,
)
from app.modules.students.models import Student, StudentEnrollment
from app.modules.students.schemas import (
    AdmissionCreateRequest,
    AdmissionCreateResponse,
    EnrollmentRead,
    EnrollmentUpdateRequest,
    StudentAttendanceHistoryItem,
    StudentDetailRead,
    StudentListItem,
    StudentListResponse,
    StudentRead,
    StudentStatusChangeRequest,
    StudentUpdateRequest,
)


def allocate_next_roll_number(db: Session, *, academic_year_id: int, class_id: int) -> int:
    """Allocate the next sequential numeric roll number (starting from 1) for a class & year."""
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
        {"lock_key": f"roll_no:{academic_year_id}:{class_id}"},
    )
    max_roll = db.scalar(
        select(func.max(StudentEnrollment.roll_number)).where(
            StudentEnrollment.academic_year_id == academic_year_id,
            StudentEnrollment.class_id == class_id,
        )
    )
    return int(max_roll or 0) + 1


def _to_enrollment_read(enr: StudentEnrollment, class_name: str, year_name: str) -> EnrollmentRead:
    return EnrollmentRead(
        id=enr.id,
        student_id=enr.student_id,
        class_id=enr.class_id,
        class_name=class_name,
        academic_year_id=enr.academic_year_id,
        year_name=year_name,
        roll_number=enr.roll_number,
        monthly_fee=quantize_2dp(enr.monthly_fee),
        admission_fee=quantize_2dp(enr.admission_fee),
        enrollment_date=enr.enrollment_date,
        status=enr.status,  # type: ignore[arg-type]
        created_at=enr.created_at,
    )


def admit_student(
    payload: AdmissionCreateRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> AdmissionCreateResponse:
    with unit_of_work(session) as db:
        current_year = db.scalar(select(AcademicYear).where(AcademicYear.is_current.is_(True)))
        if current_year is None:
            raise DomainError(
                code="NO_CURRENT_ACADEMIC_YEAR",
                message="Please create and set a current academic year before admitting students.",
            )

        school_class = db.get(SchoolClass, payload.class_id)
        if school_class is None or not school_class.is_active:
            raise NotFoundError(f"Active class {payload.class_id} not found.")

        admission_no = next_number(db, "admission", payload.admission_date)

        student = Student(
            admission_no=admission_no,
            full_name=payload.full_name.strip(),
            father_name=payload.father_name.strip(),
            contact_number=payload.contact_number.strip() if payload.contact_number else None,
            address=payload.address.strip() if payload.address else None,
            date_of_birth=payload.date_of_birth,
            gender=payload.gender,
            admission_date=payload.admission_date,
            status="active",
            voice_command_id=ctx.voice_command_id,
        )
        db.add(student)
        db.flush()

        monthly_fee = quantize_2dp(payload.monthly_fee)
        admission_fee = quantize_2dp(payload.admission_fee)
        roll_number = allocate_next_roll_number(
            db, academic_year_id=current_year.id, class_id=school_class.id
        )

        enrollment = StudentEnrollment(
            student_id=student.id,
            class_id=school_class.id,
            academic_year_id=current_year.id,
            roll_number=roll_number,
            monthly_fee=monthly_fee,
            admission_fee=admission_fee,
            enrollment_date=payload.admission_date,
            status="active",
        )
        db.add(enrollment)
        db.flush()

        invoice_detail = None
        should_create_admission_invoice = (
            payload.generate_admission_invoice and admission_fee > ZERO
        ) or payload.books.mode != "none"
        if should_create_admission_invoice:
            inv = create_admission_invoice_in_tx(
                db,
                student_id=student.id,
                enrollment_id=enrollment.id,
                admission_fee=admission_fee if payload.generate_admission_invoice else ZERO,
                invoice_date=payload.admission_date,
                books=payload.books,
                ctx=ctx,
            )
            if inv is not None:
                invoice_detail = get_invoice_detail(inv.id, session=db)

        write_audit_log(
            db,
            ctx,
            action="student.admit",
            entity_type="students",
            entity_id=student.id,
            details={
                "admission_no": student.admission_no,
                "roll_number": enrollment.roll_number,
                "class_id": school_class.id,
                "academic_year_id": current_year.id,
                "invoice_id": invoice_detail.id if invoice_detail else None,
            },
        )
        db.refresh(student)
        db.refresh(enrollment)

        return AdmissionCreateResponse(
            student=StudentRead.model_validate(student),
            enrollment=_to_enrollment_read(
                enrollment, school_class.class_name, current_year.year_name
            ),
            invoice=invoice_detail,
        )


def list_students(
    q: str | None = None,
    class_id: int | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 25,
    session: Session | None = None,
) -> StudentListResponse:
    with unit_of_work(session) as db:
        # Subquery selecting the latest enrollment per student (preferring current academic year / latest id)
        latest_enr_sq = (
            select(
                StudentEnrollment.student_id,
                func.max(StudentEnrollment.id).label("max_enr_id"),
            )
            .group_by(StudentEnrollment.student_id)
            .subquery()
        )

        stmt = (
            select(Student, StudentEnrollment, SchoolClass, AcademicYear)
            .outerjoin(latest_enr_sq, latest_enr_sq.c.student_id == Student.id)
            .outerjoin(StudentEnrollment, StudentEnrollment.id == latest_enr_sq.c.max_enr_id)
            .outerjoin(SchoolClass, SchoolClass.id == StudentEnrollment.class_id)
            .outerjoin(AcademicYear, AcademicYear.id == StudentEnrollment.academic_year_id)
        )
        count_stmt = (
            select(func.count())
            .select_from(Student)
            .outerjoin(latest_enr_sq, latest_enr_sq.c.student_id == Student.id)
            .outerjoin(StudentEnrollment, StudentEnrollment.id == latest_enr_sq.c.max_enr_id)
        )

        conditions = []
        if q and q.strip():
            stripped_q = q.strip()
            term = f"%{stripped_q}%"
            search_clauses: list[ColumnElement[bool]] = [
                Student.admission_no.ilike(term),
                Student.full_name.ilike(term),
                Student.father_name.ilike(term),
                Student.contact_number.ilike(term),
            ]
            if stripped_q.isdigit():
                search_clauses.append(StudentEnrollment.roll_number == int(stripped_q))
            conditions.append(or_(*search_clauses))
        if status:
            conditions.append(Student.status == status)
        if class_id is not None:
            conditions.append(StudentEnrollment.class_id == class_id)

        for cond in conditions:
            stmt = stmt.where(cond)
            count_stmt = count_stmt.where(cond)

        total = int(db.scalar(count_stmt) or 0)
        offset = (page - 1) * page_size
        rows = db.execute(stmt.order_by(Student.id.desc()).offset(offset).limit(page_size)).all()

        items = []
        for st, enr, cls, yr in rows:
            items.append(
                StudentListItem(
                    id=st.id,
                    admission_no=st.admission_no,
                    full_name=st.full_name,
                    father_name=st.father_name,
                    contact_number=st.contact_number,
                    admission_date=st.admission_date,
                    status=st.status,  # type: ignore[arg-type]
                    current_enrollment_id=enr.id if enr else None,
                    current_class_id=cls.id if cls else None,
                    current_class_name=cls.class_name if cls else None,
                    current_academic_year_id=yr.id if yr else None,
                    current_year_name=yr.year_name if yr else None,
                    current_roll_number=enr.roll_number if enr else None,
                    current_monthly_fee=quantize_2dp(enr.monthly_fee) if enr else None,
                )
            )

        return StudentListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
        )


def get_student_detail(student_id: int, session: Session | None = None) -> StudentDetailRead:
    with unit_of_work(session) as db:
        student = db.get(Student, student_id)
        if student is None:
            raise NotFoundError(f"Student {student_id} not found.")

        enr_row = db.execute(
            select(StudentEnrollment, SchoolClass.class_name, AcademicYear.year_name)
            .join(SchoolClass, SchoolClass.id == StudentEnrollment.class_id)
            .join(AcademicYear, AcademicYear.id == StudentEnrollment.academic_year_id)
            .where(StudentEnrollment.student_id == student_id)
            .order_by(AcademicYear.is_current.desc(), StudentEnrollment.id.desc())
        ).first()

        current_enr = _to_enrollment_read(enr_row[0], enr_row[1], enr_row[2]) if enr_row else None
        base = StudentRead.model_validate(student)
        return StudentDetailRead(**base.model_dump(), current_enrollment=current_enr)


def update_student(
    student_id: int,
    payload: StudentUpdateRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> StudentDetailRead:
    with unit_of_work(session) as db:
        student = db.get(Student, student_id)
        if student is None:
            raise NotFoundError(f"Student {student_id} not found.")
        if payload.full_name is not None:
            student.full_name = payload.full_name.strip()
        if payload.father_name is not None:
            student.father_name = payload.father_name.strip()
        if payload.contact_number is not None:
            student.contact_number = payload.contact_number.strip() or None
        if payload.address is not None:
            student.address = payload.address.strip() or None
        if payload.date_of_birth is not None:
            student.date_of_birth = payload.date_of_birth
        if payload.gender is not None:
            student.gender = payload.gender
        write_audit_log(
            db,
            ctx,
            action="student.update",
            entity_type="students",
            entity_id=student.id,
        )
        db.flush()
        return get_student_detail(student.id, session=db)


def change_student_status(
    student_id: int,
    payload: StudentStatusChangeRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> StudentDetailRead:
    with unit_of_work(session) as db:
        student = db.scalar(select(Student).where(Student.id == student_id).with_for_update())
        if student is None:
            raise NotFoundError(f"Student {student_id} not found.")

        old_status = student.status
        new_status = payload.status
        if old_status == new_status:
            return get_student_detail(student.id, session=db)

        if old_status == "graduated":
            raise DomainError(
                code="INVALID_STATUS_TRANSITION",
                message="Graduated students cannot transition to another status.",
            )

        if old_status == "active" and new_status in ("left", "graduated"):
            student.status = new_status
            target_enr_status = "left" if new_status == "left" else "completed"
            active_enrollments = list(
                db.scalars(
                    select(StudentEnrollment).where(
                        StudentEnrollment.student_id == student.id,
                        StudentEnrollment.status == "active",
                    )
                ).all()
            )
            for enr in active_enrollments:
                enr.status = target_enr_status

        elif old_status == "left" and new_status == "active":
            current_year = db.scalar(select(AcademicYear).where(AcademicYear.is_current.is_(True)))
            if current_year is None:
                raise DomainError(
                    code="NO_CURRENT_ACADEMIC_YEAR",
                    message="Cannot reinstate student without a current academic year.",
                )
            student.status = "active"
            existing_curr = db.scalar(
                select(StudentEnrollment).where(
                    StudentEnrollment.student_id == student.id,
                    StudentEnrollment.academic_year_id == current_year.id,
                )
            )
            if existing_curr is not None:
                existing_curr.status = "active"
                if payload.class_id is not None and payload.class_id != existing_curr.class_id:
                    if db.get(SchoolClass, payload.class_id) is None:
                        raise NotFoundError(f"Class {payload.class_id} not found.")
                    existing_curr.class_id = payload.class_id
                    existing_curr.roll_number = allocate_next_roll_number(
                        db, academic_year_id=current_year.id, class_id=payload.class_id
                    )
                if payload.monthly_fee is not None:
                    existing_curr.monthly_fee = quantize_2dp(payload.monthly_fee)
            else:
                if payload.class_id is None:
                    raise DomainError(
                        code="VALIDATION_ERROR",
                        message="class_id is required to reinstate a student into the current academic year.",
                        details={"fields": [{"path": "class_id", "message": "Required"}]},
                    )
                if db.get(SchoolClass, payload.class_id) is None:
                    raise NotFoundError(f"Class {payload.class_id} not found.")
                roll_number = allocate_next_roll_number(
                    db, academic_year_id=current_year.id, class_id=payload.class_id
                )
                db.add(
                    StudentEnrollment(
                        student_id=student.id,
                        class_id=payload.class_id,
                        academic_year_id=current_year.id,
                        roll_number=roll_number,
                        monthly_fee=quantize_2dp(payload.monthly_fee or Decimal("0.00")),
                        admission_fee=Decimal("0.00"),
                        enrollment_date=clock.today(),
                        status="active",
                    )
                )
        else:
            raise DomainError(
                code="INVALID_STATUS_TRANSITION",
                message=f"Transition from '{old_status}' to '{new_status}' is not allowed.",
            )

        write_audit_log(
            db,
            ctx,
            action="student.status",
            entity_type="students",
            entity_id=student.id,
            details={"from": old_status, "to": new_status},
        )
        db.flush()
        return get_student_detail(student.id, session=db)


def list_student_enrollments(
    student_id: int, session: Session | None = None
) -> list[EnrollmentRead]:
    with unit_of_work(session) as db:
        if db.get(Student, student_id) is None:
            raise NotFoundError(f"Student {student_id} not found.")
        rows = db.execute(
            select(StudentEnrollment, SchoolClass.class_name, AcademicYear.year_name)
            .join(SchoolClass, SchoolClass.id == StudentEnrollment.class_id)
            .join(AcademicYear, AcademicYear.id == StudentEnrollment.academic_year_id)
            .where(StudentEnrollment.student_id == student_id)
            .order_by(AcademicYear.start_date.desc(), StudentEnrollment.id.desc())
        ).all()
        return [_to_enrollment_read(enr, cname, yname) for enr, cname, yname in rows]


def update_enrollment(
    enrollment_id: int,
    payload: EnrollmentUpdateRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> EnrollmentRead:
    with unit_of_work(session) as db:
        enr = db.scalar(
            select(StudentEnrollment).where(StudentEnrollment.id == enrollment_id).with_for_update()
        )
        if enr is None:
            raise NotFoundError(f"Enrollment {enrollment_id} not found.")
        if enr.status != "active":
            raise ConflictError(
                code="ENROLLMENT_NOT_ACTIVE",
                message="Only active enrollments can be updated.",
            )
        changes: dict[str, object] = {}
        if payload.class_id is not None and payload.class_id != enr.class_id:
            if db.get(SchoolClass, payload.class_id) is None:
                raise NotFoundError(f"Class {payload.class_id} not found.")
            changes["old_class_id"] = enr.class_id
            changes["new_class_id"] = payload.class_id
            changes["old_roll_number"] = enr.roll_number
            enr.class_id = payload.class_id
            enr.roll_number = allocate_next_roll_number(
                db, academic_year_id=enr.academic_year_id, class_id=payload.class_id
            )
            changes["new_roll_number"] = enr.roll_number
        if payload.monthly_fee is not None:
            new_fee = quantize_2dp(payload.monthly_fee)
            if new_fee != quantize_2dp(enr.monthly_fee):
                changes["old_monthly_fee"] = f"{quantize_2dp(enr.monthly_fee):.2f}"
                changes["new_monthly_fee"] = f"{new_fee:.2f}"
                enr.monthly_fee = new_fee

        if changes:
            write_audit_log(
                db,
                ctx,
                action="enrollment.update",
                entity_type="student_enrollments",
                entity_id=enr.id,
                details=changes,
            )
        db.flush()
        row = db.execute(
            select(SchoolClass.class_name, AcademicYear.year_name)
            .select_from(StudentEnrollment)
            .join(SchoolClass, SchoolClass.id == StudentEnrollment.class_id)
            .join(AcademicYear, AcademicYear.id == StudentEnrollment.academic_year_id)
            .where(StudentEnrollment.id == enr.id)
        ).one()
        return _to_enrollment_read(enr, row[0], row[1])


def list_student_invoices(
    student_id: int, session: Session | None = None
) -> list[InvoiceSummaryRead]:
    with unit_of_work(session) as db:
        if db.get(Student, student_id) is None:
            raise NotFoundError(f"Student {student_id} not found.")
        res = list_invoices(student_id=student_id, page=1, page_size=200, session=db)
        return res.items


def list_student_attendance(
    student_id: int, session: Session | None = None
) -> list[StudentAttendanceHistoryItem]:
    with unit_of_work(session) as db:
        if db.get(Student, student_id) is None:
            raise NotFoundError(f"Student {student_id} not found.")
        rows = db.execute(
            select(
                StudentAttendance,
                StudentEnrollment.academic_year_id,
                AcademicYear.year_name,
                SchoolClass.class_name,
            )
            .join(StudentEnrollment, StudentEnrollment.id == StudentAttendance.enrollment_id)
            .join(AcademicYear, AcademicYear.id == StudentEnrollment.academic_year_id)
            .join(SchoolClass, SchoolClass.id == StudentEnrollment.class_id)
            .where(StudentEnrollment.student_id == student_id)
            .order_by(StudentAttendance.attendance_date.desc())
        ).all()
        return [
            StudentAttendanceHistoryItem(
                id=att.id,
                enrollment_id=att.enrollment_id,
                academic_year_id=yr_id,
                year_name=yr_name,
                class_name=cls_name,
                attendance_date=att.attendance_date,
                status=att.status,  # type: ignore[arg-type]
                remarks=att.remarks,
                created_at=att.created_at,
            )
            for att, yr_id, yr_name, cls_name in rows
        ]
