from fastapi import APIRouter, Depends, Query

from app.core.deps import ActionContext, get_action_context
from app.modules.students import service
from app.modules.students.schemas import (
    AdmissionCreateRequest,
    AdmissionCreateResponse,
    EnrollmentRead,
    EnrollmentUpdateRequest,
    StudentAttendanceHistoryItem,
    StudentDetailRead,
    StudentInvoicesResponse,
    StudentListResponse,
    StudentStatusChangeRequest,
    StudentUpdateRequest,
)

router = APIRouter(tags=["students"])


@router.post("/students/admissions", response_model=AdmissionCreateResponse, status_code=201)
def admit_student(
    payload: AdmissionCreateRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> AdmissionCreateResponse:
    return service.admit_student(payload, ctx)


@router.get("/students", response_model=StudentListResponse)
def list_students(
    q: str | None = Query(default=None),
    class_id: int | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
) -> StudentListResponse:
    return service.list_students(
        q=q, class_id=class_id, status=status, page=page, page_size=page_size
    )


@router.get("/students/{student_id}", response_model=StudentDetailRead)
def get_student(student_id: int) -> StudentDetailRead:
    return service.get_student_detail(student_id)


@router.patch("/students/{student_id}", response_model=StudentDetailRead)
def update_student(
    student_id: int,
    payload: StudentUpdateRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> StudentDetailRead:
    return service.update_student(student_id, payload, ctx)


@router.post("/students/{student_id}/status", response_model=StudentDetailRead)
def change_student_status(
    student_id: int,
    payload: StudentStatusChangeRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> StudentDetailRead:
    return service.change_student_status(student_id, payload, ctx)


@router.get("/students/{student_id}/enrollments", response_model=list[EnrollmentRead])
def list_student_enrollments(student_id: int) -> list[EnrollmentRead]:
    return service.list_student_enrollments(student_id)


@router.patch("/enrollments/{enrollment_id}", response_model=EnrollmentRead)
def update_enrollment(
    enrollment_id: int,
    payload: EnrollmentUpdateRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> EnrollmentRead:
    return service.update_enrollment(enrollment_id, payload, ctx)


@router.get("/students/{student_id}/invoices", response_model=StudentInvoicesResponse)
def list_student_invoices(student_id: int) -> StudentInvoicesResponse:
    return StudentInvoicesResponse(items=service.list_student_invoices(student_id))


@router.get(
    "/students/{student_id}/attendance",
    response_model=list[StudentAttendanceHistoryItem],
)
def list_student_attendance(student_id: int) -> list[StudentAttendanceHistoryItem]:
    return service.list_student_attendance(student_id)
