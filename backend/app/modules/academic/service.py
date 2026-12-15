from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from app.core import clock
from app.core.db import unit_of_work
from app.core.deps import ActionContext, write_audit_log
from app.core.errors import ConflictError, DomainError, NotFoundError
from app.core.money import quantize_2dp
from app.modules.academic.models import AcademicYear, SchoolClass
from app.modules.academic.schemas import (
    AcademicYearCreate,
    AcademicYearUpdate,
    PromotionCommitRequest,
    PromotionCommitResult,
    PromotionPreviewItem,
    PromotionPreviewResponse,
    SchoolClassCreate,
    SchoolClassUpdate,
)
from app.modules.students.models import Student, StudentEnrollment
from app.modules.students.service import allocate_next_roll_number


def list_classes(session: Session | None = None) -> list[SchoolClass]:
    with unit_of_work(session) as db:
        return list(db.scalars(select(SchoolClass).order_by(SchoolClass.sort_order)).all())


def create_class(
    payload: SchoolClassCreate,
    ctx: ActionContext,
    session: Session | None = None,
) -> SchoolClass:
    with unit_of_work(session) as db:
        class_name = payload.class_name.strip()
        if not class_name:
            raise DomainError(
                code="VALIDATION_ERROR",
                message="Class name cannot be empty.",
                details={"fields": [{"path": "class_name", "message": "Required"}]},
            )
        school_class = SchoolClass(
            class_name=class_name,
            sort_order=payload.sort_order,
            monthly_fee=quantize_2dp(payload.monthly_fee),
            admission_fee=quantize_2dp(payload.admission_fee),
            is_active=payload.is_active,
        )
        db.add(school_class)
        db.flush()
        write_audit_log(
            db,
            ctx,
            action="class.create",
            entity_type="classes",
            entity_id=school_class.id,
            details={"class_name": school_class.class_name, "sort_order": school_class.sort_order},
        )
        return school_class


def update_class(
    class_id: int,
    payload: SchoolClassUpdate,
    ctx: ActionContext,
    session: Session | None = None,
) -> SchoolClass:
    with unit_of_work(session) as db:
        school_class = db.get(SchoolClass, class_id)
        if school_class is None:
            raise NotFoundError(f"Class {class_id} not found.")
        if payload.class_name is not None:
            class_name = payload.class_name.strip()
            if not class_name:
                raise DomainError(
                    code="VALIDATION_ERROR",
                    message="Class name cannot be empty.",
                    details={"fields": [{"path": "class_name", "message": "Required"}]},
                )
            school_class.class_name = class_name
        if payload.sort_order is not None:
            school_class.sort_order = payload.sort_order
        if payload.monthly_fee is not None:
            school_class.monthly_fee = quantize_2dp(payload.monthly_fee)
        if payload.admission_fee is not None:
            school_class.admission_fee = quantize_2dp(payload.admission_fee)
        if payload.is_active is not None:
            school_class.is_active = payload.is_active
        write_audit_log(
            db,
            ctx,
            action="class.update",
            entity_type="classes",
            entity_id=school_class.id,
        )
        db.flush()
        return school_class


def list_academic_years(session: Session | None = None) -> list[AcademicYear]:
    with unit_of_work(session) as db:
        return list(db.scalars(select(AcademicYear).order_by(AcademicYear.start_date.desc())).all())


def get_current_academic_year(session: Session | None = None) -> AcademicYear:
    with unit_of_work(session) as db:
        year = db.scalar(select(AcademicYear).where(AcademicYear.is_current.is_(True)))
        if year is None:
            raise DomainError(
                code="NO_CURRENT_ACADEMIC_YEAR",
                message="No academic year is currently marked as current.",
                status_code=422,
            )
        return year


def create_academic_year(
    payload: AcademicYearCreate,
    ctx: ActionContext,
    session: Session | None = None,
) -> AcademicYear:
    with unit_of_work(session) as db:
        if payload.is_current:
            db.execute(
                update(AcademicYear)
                .where(AcademicYear.is_current.is_(True))
                .values(is_current=False)
            )
        year = AcademicYear(
            year_name=payload.year_name.strip(),
            start_date=payload.start_date,
            end_date=payload.end_date,
            is_current=payload.is_current,
        )
        db.add(year)
        db.flush()
        write_audit_log(
            db,
            ctx,
            action="academic_year.create",
            entity_type="academic_years",
            entity_id=year.id,
            details={"year_name": year.year_name, "is_current": year.is_current},
        )
        return year


def update_academic_year(
    year_id: int,
    payload: AcademicYearUpdate,
    ctx: ActionContext,
    session: Session | None = None,
) -> AcademicYear:
    with unit_of_work(session) as db:
        year = db.get(AcademicYear, year_id)
        if year is None:
            raise NotFoundError(f"Academic year {year_id} not found.")
        if payload.year_name is not None:
            year.year_name = payload.year_name.strip()
        if payload.start_date is not None:
            year.start_date = payload.start_date
        if payload.end_date is not None:
            year.end_date = payload.end_date
        if year.end_date <= year.start_date:
            raise DomainError(
                code="VALIDATION_ERROR",
                message="end_date must be after start_date.",
                details={"fields": [{"path": "end_date", "message": "Must be after start date"}]},
            )
        write_audit_log(
            db,
            ctx,
            action="academic_year.update",
            entity_type="academic_years",
            entity_id=year.id,
        )
        db.flush()
        return year


def set_current_academic_year(
    year_id: int,
    ctx: ActionContext,
    session: Session | None = None,
) -> AcademicYear:
    with unit_of_work(session) as db:
        target = db.scalar(select(AcademicYear).where(AcademicYear.id == year_id).with_for_update())
        if target is None:
            raise NotFoundError(f"Academic year {year_id} not found.")
        db.execute(
            update(AcademicYear)
            .where(AcademicYear.is_current.is_(True), AcademicYear.id != year_id)
            .values(is_current=False)
        )
        target.is_current = True
        write_audit_log(
            db,
            ctx,
            action="academic_year.set_current",
            entity_type="academic_years",
            entity_id=target.id,
            details={"year_name": target.year_name},
        )
        db.flush()
        return target


def preview_promotion(
    target_year_id: int,
    from_year_id: int | None = None,
    session: Session | None = None,
) -> PromotionPreviewResponse:
    with unit_of_work(session) as db:
        target_year = db.get(AcademicYear, target_year_id)
        if target_year is None:
            raise NotFoundError(f"Target academic year {target_year_id} not found.")

        if from_year_id is None:
            source_year = db.scalar(
                select(AcademicYear).where(
                    AcademicYear.is_current.is_(True),
                    AcademicYear.id != target_year_id,
                )
            )
            if source_year is None:
                source_year = db.scalar(
                    select(AcademicYear)
                    .where(AcademicYear.id != target_year_id)
                    .order_by(AcademicYear.start_date.desc())
                )
        else:
            source_year = db.get(AcademicYear, from_year_id)

        if source_year is None:
            raise NotFoundError("Source academic year not found.")
        if source_year.id == target_year.id:
            raise ConflictError(
                code="CONFLICT",
                message="Source and target academic years must be different.",
            )

        classes = list(db.scalars(select(SchoolClass).order_by(SchoolClass.sort_order)).all())
        class_by_id = {c.id: c for c in classes}

        existing_target_students = set(
            db.scalars(
                select(StudentEnrollment.student_id).where(
                    StudentEnrollment.academic_year_id == target_year_id
                )
            ).all()
        )

        rows = db.execute(
            select(StudentEnrollment, Student, SchoolClass)
            .join(Student, Student.id == StudentEnrollment.student_id)
            .join(SchoolClass, SchoolClass.id == StudentEnrollment.class_id)
            .where(
                StudentEnrollment.academic_year_id == source_year.id,
                StudentEnrollment.status == "active",
                Student.status == "active",
            )
            .order_by(SchoolClass.sort_order, StudentEnrollment.roll_number, Student.full_name)
        ).all()

        items: list[PromotionPreviewItem] = []
        for enrollment, student, school_class in rows:
            next_class = next(
                (
                    candidate
                    for candidate in classes
                    if candidate.sort_order > school_class.sort_order
                ),
                None,
            )
            proposed_action = "graduate" if next_class is None else "promote"

            items.append(
                PromotionPreviewItem(
                    enrollment_id=enrollment.id,
                    student_id=student.id,
                    admission_no=student.admission_no,
                    full_name=student.full_name,
                    father_name=student.father_name,
                    current_class_id=school_class.id,
                    current_class_name=class_by_id[school_class.id].class_name,
                    current_sort_order=school_class.sort_order,
                    current_roll_number=enrollment.roll_number,
                    current_monthly_fee=enrollment.monthly_fee,
                    proposed_action=proposed_action,
                    proposed_class_id=next_class.id if next_class else None,
                    proposed_class_name=next_class.class_name if next_class else None,
                    proposed_monthly_fee=enrollment.monthly_fee,
                    already_enrolled_in_target=student.id in existing_target_students,
                )
            )

        return PromotionPreviewResponse(
            from_year_id=source_year.id,
            from_year_name=source_year.year_name,
            target_year_id=target_year.id,
            target_year_name=target_year.year_name,
            items=items,
        )


def commit_promotion(
    target_year_id: int,
    payload: PromotionCommitRequest,
    ctx: ActionContext,
    session: Session | None = None,
) -> PromotionCommitResult:
    with unit_of_work(session) as db:
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext('promotion_commit'))"))

        target_year = db.get(AcademicYear, target_year_id)
        if target_year is None:
            raise NotFoundError(f"Target academic year {target_year_id} not found.")
        source_year = db.get(AcademicYear, payload.from_year_id)
        if source_year is None:
            raise NotFoundError(f"Source academic year {payload.from_year_id} not found.")
        if source_year.id == target_year.id:
            raise ConflictError(
                code="CONFLICT",
                message="Source and target academic years must be different.",
            )

        classes = list(db.scalars(select(SchoolClass).order_by(SchoolClass.sort_order)).all())
        class_by_id = {c.id: c for c in classes}

        promoted = 0
        repeated = 0
        left = 0
        graduated = 0
        skipped: list[int] = []

        enroll_date = max(target_year.start_date, clock.today())

        for item in payload.items:
            already = db.scalar(
                select(StudentEnrollment.id).where(
                    StudentEnrollment.student_id == item.student_id,
                    StudentEnrollment.academic_year_id == target_year_id,
                )
            )
            if already is not None:
                skipped.append(item.student_id)
                continue

            src_enrollment = db.scalar(
                select(StudentEnrollment)
                .where(
                    StudentEnrollment.student_id == item.student_id,
                    StudentEnrollment.academic_year_id == payload.from_year_id,
                    StudentEnrollment.status == "active",
                )
                .with_for_update()
            )
            if src_enrollment is None:
                skipped.append(item.student_id)
                continue

            student = db.scalar(
                select(Student).where(Student.id == item.student_id).with_for_update()
            )
            if student is None or student.status != "active":
                skipped.append(item.student_id)
                continue

            current_class = class_by_id[src_enrollment.class_id]

            if item.action == "promote":
                if item.target_class_id is not None:
                    dest_class = class_by_id.get(item.target_class_id)
                else:
                    dest_class = next(
                        (
                            candidate
                            for candidate in classes
                            if candidate.sort_order > current_class.sort_order
                        ),
                        None,
                    )
                if dest_class is None:
                    raise DomainError(
                        code="INVALID_PROMOTION_TARGET",
                        message=f"No next class is configured after {current_class.class_name}; use graduate.",
                    )
                src_enrollment.status = "promoted"
                roll_number = allocate_next_roll_number(
                    db, academic_year_id=target_year_id, class_id=dest_class.id
                )
                db.add(
                    StudentEnrollment(
                        student_id=student.id,
                        class_id=dest_class.id,
                        academic_year_id=target_year_id,
                        roll_number=roll_number,
                        monthly_fee=(
                            item.monthly_fee
                            if item.monthly_fee is not None
                            else src_enrollment.monthly_fee
                        ),
                        admission_fee=0,
                        enrollment_date=enroll_date,
                        status="active",
                    )
                )
                promoted += 1

            elif item.action == "repeat":
                dest_class_id = item.target_class_id or src_enrollment.class_id
                dest_class = class_by_id.get(dest_class_id)
                if dest_class is None:
                    raise NotFoundError(f"Class {dest_class_id} not found.")
                src_enrollment.status = "completed"
                roll_number = allocate_next_roll_number(
                    db, academic_year_id=target_year_id, class_id=dest_class_id
                )
                db.add(
                    StudentEnrollment(
                        student_id=student.id,
                        class_id=dest_class_id,
                        academic_year_id=target_year_id,
                        roll_number=roll_number,
                        monthly_fee=(
                            item.monthly_fee
                            if item.monthly_fee is not None
                            else src_enrollment.monthly_fee
                        ),
                        admission_fee=0,
                        enrollment_date=enroll_date,
                        status="active",
                    )
                )
                repeated += 1

            elif item.action == "left":
                src_enrollment.status = "left"
                student.status = "left"
                left += 1

            elif item.action == "graduate":
                src_enrollment.status = "completed"
                student.status = "graduated"
                graduated += 1

        write_audit_log(
            db,
            ctx,
            action="promotion.commit",
            entity_type="academic_years",
            entity_id=target_year_id,
            details={
                "from_year_id": payload.from_year_id,
                "promoted": promoted,
                "repeated": repeated,
                "left": left,
                "graduated": graduated,
                "skipped_count": len(skipped),
            },
        )
        db.flush()
        return PromotionCommitResult(
            promoted=promoted,
            repeated=repeated,
            left=left,
            graduated=graduated,
            skipped=skipped,
        )
