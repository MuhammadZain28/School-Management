"""Central import of all ORM models so Base.metadata includes every table."""

from app.modules.academic.models import AcademicYear, SchoolClass
from app.modules.attendance.models import StudentAttendance, TeacherAttendance
from app.modules.auth.models import AdminCredential, AdminSession
from app.modules.books.models import Book, BookPackage, BookPackageItem
from app.modules.fees.models import (
    FeeInvoice,
    FeeInvoiceItem,
    FeeType,
    InvoiceItemExcludedBook,
    Payment,
)
from app.modules.settings.models import AppSetting, AuditLog, NumberSequence
from app.modules.students.models import Student, StudentEnrollment
from app.modules.teachers.models import Teacher
from app.modules.voice.models import VoiceCommand, VoiceSession, VoiceTurn

__all__ = [
    "AcademicYear",
    "AdminCredential",
    "AdminSession",
    "AppSetting",
    "AuditLog",
    "Book",
    "BookPackage",
    "BookPackageItem",
    "FeeInvoice",
    "FeeInvoiceItem",
    "FeeType",
    "InvoiceItemExcludedBook",
    "NumberSequence",
    "Payment",
    "SchoolClass",
    "Student",
    "StudentAttendance",
    "StudentEnrollment",
    "Teacher",
    "TeacherAttendance",
    "VoiceCommand",
    "VoiceSession",
    "VoiceTurn",
]
