from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

AttendanceStatus = Literal["present", "absent", "late", "leave"]


class StudentAttendanceRosterItem(BaseModel):
    enrollment_id: int
    student_id: int
    admission_no: str
    roll_number: int
    full_name: str
    father_name: str
    status: AttendanceStatus | None = None
    remarks: str | None = None


class StudentAttendanceRosterResponse(BaseModel):
    class_id: int
    class_name: str
    academic_year_id: int
    year_name: str
    attendance_date: date
    items: list[StudentAttendanceRosterItem]


class StudentAttendanceMarkInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enrollment_id: int
    status: AttendanceStatus
    remarks: str | None = None


class StudentAttendanceSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    class_id: int
    attendance_date: date
    records: list[StudentAttendanceMarkInput]


class TeacherAttendanceRosterItem(BaseModel):
    teacher_id: int
    teacher_no: str
    full_name: str
    phone: str | None
    status: AttendanceStatus | None = None
    remarks: str | None = None


class TeacherAttendanceRosterResponse(BaseModel):
    attendance_date: date
    items: list[TeacherAttendanceRosterItem]


class TeacherAttendanceMarkInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    teacher_id: int
    status: AttendanceStatus
    remarks: str | None = None


class TeacherAttendanceSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    attendance_date: date
    records: list[TeacherAttendanceMarkInput]


class AttendanceSaveResult(BaseModel):
    saved_count: int
    attendance_date: date
