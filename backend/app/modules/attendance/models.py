from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class StudentAttendance(Base):
    __tablename__ = "student_attendance"
    __table_args__ = (
        UniqueConstraint("enrollment_id", "attendance_date", name="uq_student_attendance"),
        CheckConstraint(
            "status IN ('present', 'absent', 'late', 'leave')",
            name="chk_student_attendance_status",
        ),
        Index("idx_attendance_date", "attendance_date"),
        Index("idx_attendance_enrollment_date", "enrollment_id", "attendance_date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    enrollment_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("student_enrollments.id", name="fk_attendance_enrollment"),
        nullable=False,
    )
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )


class TeacherAttendance(Base):
    __tablename__ = "teacher_attendance"
    __table_args__ = (
        UniqueConstraint("teacher_id", "attendance_date", name="uq_teacher_attendance"),
        CheckConstraint(
            "status IN ('present', 'absent', 'late', 'leave')",
            name="chk_teacher_attendance_status",
        ),
        Index("idx_teacher_attendance_date", "attendance_date"),
        Index("idx_teacher_attendance_teacher_date", "teacher_id", "attendance_date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    teacher_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("teachers.id", name="fk_teacher_attendance_teacher"),
        nullable=False,
    )
    attendance_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
