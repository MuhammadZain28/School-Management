from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.core.money import Money


class AttendanceCounts(BaseModel):
    total_marked: int
    present: int
    absent: int
    late: int
    leave: int


class ClassStudentCount(BaseModel):
    class_id: int
    class_name: str
    student_count: int


class MonthlyCollectionPoint(BaseModel):
    period: str
    total_collected: Money


class RecentAdmissionItem(BaseModel):
    student_id: int
    admission_no: str
    full_name: str
    class_name: str | None
    admission_date: date


class RecentPaymentItem(BaseModel):
    payment_id: int
    receipt_no: str
    invoice_no: str
    student_name: str
    amount_paid: Money
    payment_method: str
    payment_date: datetime


class AcademicYearRef(BaseModel):
    id: int
    year_name: str


class DashboardResponse(BaseModel):
    current_academic_year: AcademicYearRef | None
    total_active_students: int
    total_active_teachers: int
    students_by_class: list[ClassStudentCount]
    today_student_attendance: AttendanceCounts
    today_teacher_attendance: AttendanceCounts
    fees_collected_today: Money
    fees_collected_this_month: Money
    outstanding_invoices_count: int
    outstanding_invoices_total: Money
    monthly_collection_series: list[MonthlyCollectionPoint]
    recent_admissions: list[RecentAdmissionItem]
    recent_payments: list[RecentPaymentItem]


class FeeCollectionRow(BaseModel):
    period: str
    payment_count: int
    total_collected: Money


class FeeCategoryCollectionRow(BaseModel):
    fee_type_code: str
    fee_type_name: str
    total_billed_on_paid_invoices: Money


class FeeCollectionReport(BaseModel):
    granularity: Literal["daily", "monthly", "yearly"]
    from_date: date
    to_date: date
    grand_total: Money
    rows: list[FeeCollectionRow]
    by_category: list[FeeCategoryCollectionRow]


class OutstandingInvoiceRow(BaseModel):
    invoice_id: int
    invoice_no: str
    student_id: int
    admission_no: str
    student_name: str
    father_name: str
    contact_number: str | None
    class_id: int
    class_name: str
    invoice_date: date
    due_date: date | None
    age_days: int
    total_amount: Money


class OutstandingReport(BaseModel):
    total_count: int
    total_outstanding: Money
    rows: list[OutstandingInvoiceRow]


class StudentAttendanceDailyRow(BaseModel):
    class_id: int
    class_name: str
    total_marked: int
    present: int
    absent: int
    late: int
    leave: int


class StudentAttendanceMonthlyRow(BaseModel):
    student_id: int
    admission_no: str
    full_name: str
    class_name: str
    marked_days: int
    present: int
    absent: int
    late: int
    leave: int
    attendance_percentage: Decimal


class StudentAttendanceReport(BaseModel):
    scope: Literal["daily", "monthly", "class"]
    daily_rows: list[StudentAttendanceDailyRow] = []
    monthly_rows: list[StudentAttendanceMonthlyRow] = []


class TeacherAttendanceDailyRow(BaseModel):
    teacher_id: int
    teacher_no: str
    full_name: str
    status: str
    remarks: str | None


class TeacherAttendanceMonthlyRow(BaseModel):
    teacher_id: int
    teacher_no: str
    full_name: str
    marked_days: int
    present: int
    absent: int
    late: int
    leave: int
    attendance_percentage: Decimal


class TeacherAttendanceReport(BaseModel):
    scope: Literal["daily", "monthly"]
    daily_rows: list[TeacherAttendanceDailyRow] = []
    monthly_rows: list[TeacherAttendanceMonthlyRow] = []


class BookSalesRow(BaseModel):
    item_kind: Literal["package", "individual"]
    reference_id: int
    item_name: str
    class_name: str
    quantity_sold: int
    total_amount: Money
    excluded_books_summary: str | None = None


class BookSalesReport(BaseModel):
    from_date: date
    to_date: date
    grand_total: Money
    rows: list[BookSalesRow]


class AdmissionSummaryRow(BaseModel):
    period: str
    class_id: int
    class_name: str
    admission_count: int


class AdmissionDetailRow(BaseModel):
    student_id: int
    admission_no: str
    full_name: str
    father_name: str
    class_name: str
    admission_date: date
    status: str


class AdmissionsReport(BaseModel):
    from_date: date
    to_date: date
    total_admissions: int
    summary: list[AdmissionSummaryRow]
    rows: list[AdmissionDetailRow]
