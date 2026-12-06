from datetime import date

from fastapi import APIRouter, Depends, Query

from app.core.deps import ActionContext, get_action_context
from app.modules.attendance import service
from app.modules.attendance.schemas import (
    AttendanceSaveResult,
    StudentAttendanceRosterResponse,
    StudentAttendanceSaveRequest,
    TeacherAttendanceRosterResponse,
    TeacherAttendanceSaveRequest,
)

router = APIRouter(tags=["attendance"])


@router.get("/attendance/students", response_model=StudentAttendanceRosterResponse)
def get_student_attendance(
    class_id: int = Query(...),
    date: date = Query(...),
) -> StudentAttendanceRosterResponse:
    return service.get_student_attendance_roster(class_id=class_id, attendance_date=date)


@router.put("/attendance/students", response_model=AttendanceSaveResult)
def save_student_attendance(
    payload: StudentAttendanceSaveRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> AttendanceSaveResult:
    return service.save_student_attendance(payload, ctx)


@router.get("/attendance/teachers", response_model=TeacherAttendanceRosterResponse)
def get_teacher_attendance(
    date: date = Query(...),
) -> TeacherAttendanceRosterResponse:
    return service.get_teacher_attendance_roster(attendance_date=date)


@router.put("/attendance/teachers", response_model=AttendanceSaveResult)
def save_teacher_attendance(
    payload: TeacherAttendanceSaveRequest,
    ctx: ActionContext = Depends(get_action_context),
) -> AttendanceSaveResult:
    return service.save_teacher_attendance(payload, ctx)
