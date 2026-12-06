import csv
import io
from datetime import date
from typing import Any, Literal

from fastapi import APIRouter, Query
from fastapi.responses import Response

from app.modules.reports import queries
from app.modules.reports.schemas import (
    AdmissionsReport,
    BookSalesReport,
    DashboardResponse,
    FeeCollectionReport,
    OutstandingReport,
    StudentAttendanceReport,
    TeacherAttendanceReport,
)

router = APIRouter(tags=["reports"])


def _csv_response(filename: str, headers: list[str], rows: list[list[Any]]) -> Response:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/dashboard", response_model=DashboardResponse)
def get_dashboard() -> DashboardResponse:
    return queries.get_dashboard()


@router.get("/reports/fee-collection", response_model=FeeCollectionReport)
def report_fee_collection(
    granularity: Literal["daily", "monthly", "yearly"] = Query(default="daily"),
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    format: Literal["json", "csv"] = Query(default="json"),
) -> Any:
    report = queries.get_fee_collection_report(
        granularity=granularity, from_date=from_date, to_date=to_date
    )
    if format == "csv":
        return _csv_response(
            "fee-collection.csv",
            ["Period", "Payment Count", "Total Collected"],
            [[r.period, r.payment_count, f"{r.total_collected:.2f}"] for r in report.rows],
        )
    return report


@router.get("/reports/outstanding", response_model=OutstandingReport)
def report_outstanding(
    class_id: int | None = Query(default=None),
    format: Literal["json", "csv"] = Query(default="json"),
) -> Any:
    report = queries.get_outstanding_report(class_id=class_id)
    if format == "csv":
        return _csv_response(
            "outstanding-invoices.csv",
            [
                "Invoice No",
                "Admission No",
                "Student",
                "Father",
                "Class",
                "Date",
                "Due Date",
                "Age (Days)",
                "Total",
            ],
            [
                [
                    r.invoice_no,
                    r.admission_no,
                    r.student_name,
                    r.father_name,
                    r.class_name,
                    r.invoice_date.isoformat(),
                    r.due_date.isoformat() if r.due_date else "",
                    r.age_days,
                    f"{r.total_amount:.2f}",
                ]
                for r in report.rows
            ],
        )
    return report


@router.get("/reports/attendance/students", response_model=StudentAttendanceReport)
def report_student_attendance(
    scope: Literal["daily", "monthly", "class"] = Query(default="daily"),
    date_val: date | None = Query(default=None, alias="date"),
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000, le=2200),
    class_id: int | None = Query(default=None),
    format: Literal["json", "csv"] = Query(default="json"),
) -> Any:
    report = queries.get_student_attendance_report(
        scope=scope, target_date=date_val, month=month, year=year, class_id=class_id
    )
    if format == "csv":
        if scope in ("daily", "class"):
            return _csv_response(
                "student-attendance-daily.csv",
                ["Class", "Marked", "Present", "Absent", "Late", "Leave"],
                [
                    [r.class_name, r.total_marked, r.present, r.absent, r.late, r.leave]
                    for r in report.daily_rows
                ],
            )
        return _csv_response(
            "student-attendance-monthly.csv",
            [
                "Admission No",
                "Student",
                "Class",
                "Marked Days",
                "Present",
                "Absent",
                "Late",
                "Leave",
                "Percentage",
            ],
            [
                [
                    r.admission_no,
                    r.full_name,
                    r.class_name,
                    r.marked_days,
                    r.present,
                    r.absent,
                    r.late,
                    r.leave,
                    f"{r.attendance_percentage:.2f}%",
                ]
                for r in report.monthly_rows
            ],
        )
    return report


@router.get("/reports/attendance/teachers", response_model=TeacherAttendanceReport)
def report_teacher_attendance(
    scope: Literal["daily", "monthly"] = Query(default="daily"),
    date_val: date | None = Query(default=None, alias="date"),
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000, le=2200),
    format: Literal["json", "csv"] = Query(default="json"),
) -> Any:
    report = queries.get_teacher_attendance_report(
        scope=scope, target_date=date_val, month=month, year=year
    )
    if format == "csv":
        if scope == "daily":
            return _csv_response(
                "teacher-attendance-daily.csv",
                ["Teacher No", "Full Name", "Status", "Remarks"],
                [[r.teacher_no, r.full_name, r.status, r.remarks or ""] for r in report.daily_rows],
            )
        return _csv_response(
            "teacher-attendance-monthly.csv",
            [
                "Teacher No",
                "Full Name",
                "Marked Days",
                "Present",
                "Absent",
                "Late",
                "Leave",
                "Percentage",
            ],
            [
                [
                    r.teacher_no,
                    r.full_name,
                    r.marked_days,
                    r.present,
                    r.absent,
                    r.late,
                    r.leave,
                    f"{r.attendance_percentage:.2f}%",
                ]
                for r in report.monthly_rows
            ],
        )
    return report


@router.get("/reports/book-sales", response_model=BookSalesReport)
def report_book_sales(
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    format: Literal["json", "csv"] = Query(default="json"),
) -> Any:
    report = queries.get_book_sales_report(from_date=from_date, to_date=to_date)
    if format == "csv":
        return _csv_response(
            "book-sales.csv",
            ["Kind", "Class", "Item Name", "Qty Sold", "Total Amount", "Excluded Books"],
            [
                [
                    r.item_kind,
                    r.class_name,
                    r.item_name,
                    r.quantity_sold,
                    f"{r.total_amount:.2f}",
                    r.excluded_books_summary or "",
                ]
                for r in report.rows
            ],
        )
    return report


@router.get("/reports/admissions", response_model=AdmissionsReport)
def report_admissions(
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    class_id: int | None = Query(default=None),
    format: Literal["json", "csv"] = Query(default="json"),
) -> Any:
    report = queries.get_admissions_report(from_date=from_date, to_date=to_date, class_id=class_id)
    if format == "csv":
        return _csv_response(
            "admissions.csv",
            ["Admission No", "Student Name", "Father Name", "Class", "Admission Date", "Status"],
            [
                [
                    r.admission_no,
                    r.full_name,
                    r.father_name,
                    r.class_name,
                    r.admission_date.isoformat(),
                    r.status,
                ]
                for r in report.rows
            ],
        )
    return report
