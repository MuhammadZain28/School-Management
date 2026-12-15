from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint(
            "gender IS NULL OR gender IN ('male', 'female', 'other')",
            name="chk_student_gender",
        ),
        CheckConstraint(
            "status IN ('active', 'left', 'graduated')",
            name="chk_student_status",
        ),
        Index("idx_students_name", "full_name"),
        Index("idx_students_status", "status"),
        Index(
            "uq_students_voice_command",
            "voice_command_id",
            unique=True,
            postgresql_where=text("voice_command_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    admission_no: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    father_name: Mapped[str] = mapped_column(String(150), nullable=False)
    contact_number: Mapped[str | None] = mapped_column(String(30))
    address: Mapped[str | None] = mapped_column(Text)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[str | None] = mapped_column(String(20))
    admission_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    voice_command_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("voice_commands.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    enrollments: Mapped[list["StudentEnrollment"]] = relationship(back_populates="student")


class StudentEnrollment(Base):
    __tablename__ = "student_enrollments"
    __table_args__ = (
        UniqueConstraint("student_id", "academic_year_id", name="uq_student_academic_year"),
        UniqueConstraint(
            "academic_year_id", "class_id", "roll_number", name="uq_enrollment_class_year_roll"
        ),
        UniqueConstraint("id", "student_id", name="uq_enrollment_student"),
        CheckConstraint("roll_number >= 1", name="chk_enrollment_roll_number"),
        CheckConstraint("monthly_fee >= 0", name="chk_monthly_fee"),
        CheckConstraint("admission_fee >= 0", name="chk_admission_fee"),
        CheckConstraint(
            "status IN ('active', 'promoted', 'left', 'completed')",
            name="chk_enrollment_status",
        ),
        Index("idx_enrollments_class_year", "class_id", "academic_year_id"),
        Index("idx_enrollments_student", "student_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    student_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("students.id", name="fk_enrollment_student"), nullable=False
    )
    class_id: Mapped[int] = mapped_column(
        SmallInteger, ForeignKey("classes.id", name="fk_enrollment_class"), nullable=False
    )
    academic_year_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("academic_years.id", name="fk_enrollment_academic_year"),
        nullable=False,
    )
    roll_number: Mapped[int] = mapped_column(Integer, nullable=False)
    monthly_fee: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, server_default=text("0")
    )
    admission_fee: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, server_default=text("0")
    )
    enrollment_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )

    student: Mapped[Student] = relationship(back_populates="enrollments")
