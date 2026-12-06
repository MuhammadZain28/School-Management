from fastapi import APIRouter, Depends, Query

from app.core.deps import ActionContext, get_action_context
from app.modules.teachers import service
from app.modules.teachers.schemas import (
    TeacherAttendanceHistoryItem,
    TeacherCreate,
    TeacherListResponse,
    TeacherRead,
    TeacherStatusUpdate,
    TeacherUpdate,
)

router = APIRouter(tags=["teachers"])


@router.get("/teachers", response_model=TeacherListResponse)
def list_teachers(
    q: str | None = Query(default=None),
    status: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
) -> TeacherListResponse:
    return service.list_teachers(q=q, status=status, page=page, page_size=page_size)


@router.post("/teachers", response_model=TeacherRead, status_code=201)
def create_teacher(
    payload: TeacherCreate,
    ctx: ActionContext = Depends(get_action_context),
) -> TeacherRead:
    return TeacherRead.model_validate(service.create_teacher(payload, ctx))


@router.get("/teachers/{teacher_id}", response_model=TeacherRead)
def get_teacher(teacher_id: int) -> TeacherRead:
    return TeacherRead.model_validate(service.get_teacher(teacher_id))


@router.patch("/teachers/{teacher_id}", response_model=TeacherRead)
def update_teacher(
    teacher_id: int,
    payload: TeacherUpdate,
    ctx: ActionContext = Depends(get_action_context),
) -> TeacherRead:
    return TeacherRead.model_validate(service.update_teacher(teacher_id, payload, ctx))


@router.post("/teachers/{teacher_id}/status", response_model=TeacherRead)
def update_teacher_status(
    teacher_id: int,
    payload: TeacherStatusUpdate,
    ctx: ActionContext = Depends(get_action_context),
) -> TeacherRead:
    return TeacherRead.model_validate(service.update_teacher_status(teacher_id, payload, ctx))


@router.get("/teachers/{teacher_id}/attendance", response_model=list[TeacherAttendanceHistoryItem])
def list_teacher_attendance(teacher_id: int) -> list[TeacherAttendanceHistoryItem]:
    return [
        TeacherAttendanceHistoryItem.model_validate(row)
        for row in service.list_teacher_attendance(teacher_id)
    ]
