from datetime import date, timedelta
from decimal import Decimal
from typing import Literal

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import clock
from app.core.db import unit_of_work
from app.core.money import ZERO, quantize_2dp
from app.modules.reports.schemas import (
    AcademicYearRef,
    AdmissionDetailRow,
    AdmissionsReport,
    AdmissionSummaryRow,
    AttendanceCounts,
    BookSalesReport,
    BookSalesRow,
    ClassStudentCount,
    DashboardResponse,
    FeeCategoryCollectionRow,
    FeeCollectionReport,
    FeeCollectionRow,
    MonthlyCollectionPoint,
    OutstandingInvoiceRow,
    OutstandingReport,
    RecentAdmissionItem,
    RecentPaymentItem,
    StudentAttendanceDailyRow,
    StudentAttendanceMonthlyRow,
    StudentAttendanceReport,
    TeacherAttendanceDailyRow,
    TeacherAttendanceMonthlyRow,
    TeacherAttendanceReport,
)
from app.modules.settings.service import get_settings


def _calc_attendance_pct(
    present: int, late: int, leave: int, marked_days: int, count_late: bool, leave_as_abs: bool
) -> Decimal:
    if marked_days <= 0:
        return Decimal("0.00")
    effective_present = present + (late if count_late else 0) + (0 if leave_as_abs else leave)
    pct = (Decimal(effective_present) / Decimal(marked_days)) * Decimal("100")
    return quantize_2dp(pct)


def get_dashboard(session: Session | None = None) -> DashboardResponse:
    with unit_of_work(session) as db:
        cfg = get_settings(session=db)
        tz = cfg.school_timezone
        today_date = clock.today(tz)

        cur_year_row = (
            db.execute(
                text("SELECT id, year_name FROM academic_years WHERE is_current = true LIMIT 1")
            )
            .mappings()
            .first()
        )
        current_year = (
            AcademicYearRef(id=int(cur_year_row["id"]), year_name=str(cur_year_row["year_name"]))
            if cur_year_row
            else None
        )

        total_active_students = int(
            db.execute(text("SELECT COUNT(*) FROM students WHERE status = 'active'")).scalar() or 0
        )
        total_active_teachers = int(
            db.execute(text("SELECT COUNT(*) FROM teachers WHERE status = 'active'")).scalar() or 0
        )

        year_id_param = current_year.id if current_year else -1
        cls_rows = (
            db.execute(
                text(
                    """
                SELECT c.id AS class_id, c.class_name,
                       COUNT(se.id) FILTER (
                           WHERE se.academic_year_id = :year_id
                             AND se.status = 'active'
                             AND s.status = 'active'
                       ) AS student_count
                FROM classes c
                LEFT JOIN student_enrollments se ON se.class_id = c.id
                LEFT JOIN students s ON s.id = se.student_id
                GROUP BY c.id, c.class_name, c.sort_order
                ORDER BY c.sort_order
                """
                ),
                {"year_id": year_id_param},
            )
            .mappings()
            .all()
        )
        students_by_class = [
            ClassStudentCount(
                class_id=int(r["class_id"]),
                class_name=str(r["class_name"]),
                student_count=int(r["student_count"]),
            )
            for r in cls_rows
        ]

        st_att = (
            db.execute(
                text(
                    """
                SELECT
                    COUNT(*) AS total_marked,
                    COUNT(*) FILTER (WHERE status = 'present') AS present,
                    COUNT(*) FILTER (WHERE status = 'absent') AS absent,
                    COUNT(*) FILTER (WHERE status = 'late') AS late,
                    COUNT(*) FILTER (WHERE status = 'leave') AS leave
                FROM student_attendance
                WHERE attendance_date = :today
                """
                ),
                {"today": today_date},
            )
            .mappings()
            .one()
        )

        t_att = (
            db.execute(
                text(
                    """
                SELECT
                    COUNT(*) AS total_marked,
                    COUNT(*) FILTER (WHERE status = 'present') AS present,
                    COUNT(*) FILTER (WHERE status = 'absent') AS absent,
                    COUNT(*) FILTER (WHERE status = 'late') AS late,
                    COUNT(*) FILTER (WHERE status = 'leave') AS leave
                FROM teacher_attendance
                WHERE attendance_date = :today
                """
                ),
                {"today": today_date},
            )
            .mappings()
            .one()
        )

        fees_today = quantize_2dp(
            db.execute(
                text(
                    """
                    SELECT COALESCE(SUM(amount_paid), 0)
                    FROM payments
                    WHERE (payment_date AT TIME ZONE :tz)::date = :today
                    """
                ),
                {"tz": tz, "today": today_date},
            ).scalar()
            or ZERO
        )

        fees_month = quantize_2dp(
            db.execute(
                text(
                    """
                    SELECT COALESCE(SUM(amount_paid), 0)
                    FROM payments
                    WHERE EXTRACT(YEAR FROM (payment_date AT TIME ZONE :tz)) = :yr
                      AND EXTRACT(MONTH FROM (payment_date AT TIME ZONE :tz)) = :mo
                    """
                ),
                {"tz": tz, "yr": today_date.year, "mo": today_date.month},
            ).scalar()
            or ZERO
        )

        out_row = (
            db.execute(
                text(
                    """
                SELECT COUNT(*) AS cnt, COALESCE(SUM(total_amount), 0) AS total
                FROM fee_invoices
                WHERE status = 'issued'
                """
                )
            )
            .mappings()
            .one()
        )

        series_rows = (
            db.execute(
                text(
                    """
                SELECT to_char(date_trunc('month', payment_date AT TIME ZONE :tz), 'YYYY-MM') AS period,
                       COALESCE(SUM(amount_paid), 0) AS total_collected
                FROM payments
                WHERE (payment_date AT TIME ZONE :tz)::date >= :since_date
                GROUP BY 1
                ORDER BY 1
                """
                ),
                {"tz": tz, "since_date": today_date.replace(day=1) - timedelta(days=330)},
            )
            .mappings()
            .all()
        )

        recent_adm_rows = (
            db.execute(
                text(
                    """
                SELECT s.id AS student_id, s.admission_no, s.full_name, c.class_name, s.admission_date
                FROM students s
                LEFT JOIN LATERAL (
                    SELECT se.class_id
                    FROM student_enrollments se
                    WHERE se.student_id = s.id
                    ORDER BY se.id DESC
                    LIMIT 1
                ) latest_se ON true
                LEFT JOIN classes c ON c.id = latest_se.class_id
                ORDER BY s.created_at DESC, s.id DESC
                LIMIT 5
                """
                )
            )
            .mappings()
            .all()
        )

        recent_pay_rows = (
            db.execute(
                text(
                    """
                SELECT p.id AS payment_id, p.receipt_no, fi.invoice_no, s.full_name AS student_name,
                       p.amount_paid, p.payment_method, p.payment_date
                FROM payments p
                JOIN fee_invoices fi ON fi.id = p.invoice_id
                JOIN students s ON s.id = fi.student_id
                ORDER BY p.payment_date DESC, p.id DESC
                LIMIT 5
                """
                )
            )
            .mappings()
            .all()
        )

        return DashboardResponse(
            current_academic_year=current_year,
            total_active_students=total_active_students,
            total_active_teachers=total_active_teachers,
            students_by_class=students_by_class,
            today_student_attendance=AttendanceCounts(
                total_marked=int(st_att["total_marked"]),
                present=int(st_att["present"]),
                absent=int(st_att["absent"]),
                late=int(st_att["late"]),
                leave=int(st_att["leave"]),
            ),
            today_teacher_attendance=AttendanceCounts(
                total_marked=int(t_att["total_marked"]),
                present=int(t_att["present"]),
                absent=int(t_att["absent"]),
                late=int(t_att["late"]),
                leave=int(t_att["leave"]),
            ),
            fees_collected_today=fees_today,
            fees_collected_this_month=fees_month,
            outstanding_invoices_count=int(out_row["cnt"]),
            outstanding_invoices_total=quantize_2dp(out_row["total"]),
            monthly_collection_series=[
                MonthlyCollectionPoint(
                    period=str(r["period"]),
                    total_collected=quantize_2dp(r["total_collected"]),
                )
                for r in series_rows
            ],
            recent_admissions=[
                RecentAdmissionItem(
                    student_id=int(r["student_id"]),
                    admission_no=str(r["admission_no"]),
                    full_name=str(r["full_name"]),
                    class_name=r["class_name"],
                    admission_date=r["admission_date"],
                )
                for r in recent_adm_rows
            ],
            recent_payments=[
                RecentPaymentItem(
                    payment_id=int(r["payment_id"]),
                    receipt_no=str(r["receipt_no"]),
                    invoice_no=str(r["invoice_no"]),
                    student_name=str(r["student_name"]),
                    amount_paid=quantize_2dp(r["amount_paid"]),
                    payment_method=str(r["payment_method"]),
                    payment_date=r["payment_date"],
                )
                for r in recent_pay_rows
            ],
        )


def get_fee_collection_report(
    granularity: Literal["daily", "monthly", "yearly"] = "daily",
    from_date: date | None = None,
    to_date: date | None = None,
    session: Session | None = None,
) -> FeeCollectionReport:
    with unit_of_work(session) as db:
        cfg = get_settings(session=db)
        tz = cfg.school_timezone
        today_date = clock.today(tz)
        end_d = to_date or today_date
        start_d = from_date or end_d.replace(day=1)

        fmt = {"daily": "YYYY-MM-DD", "monthly": "YYYY-MM", "yearly": "YYYY"}[granularity]

        rows = (
            db.execute(
                text(
                    f"""
                SELECT to_char((payment_date AT TIME ZONE :tz)::date, '{fmt}') AS period,
                       COUNT(*) AS payment_count,
                       COALESCE(SUM(amount_paid), 0) AS total_collected
                FROM payments
                WHERE (payment_date AT TIME ZONE :tz)::date BETWEEN :from_date AND :to_date
                GROUP BY 1
                ORDER BY 1
                """
                ),
                {"tz": tz, "from_date": start_d, "to_date": end_d},
            )
            .mappings()
            .all()
        )

        cat_rows = (
            db.execute(
                text(
                    """
                SELECT ft.code AS fee_type_code, ft.name AS fee_type_name,
                       COALESCE(SUM(fii.amount), 0) AS total_amount
                FROM payments p
                JOIN fee_invoices fi ON fi.id = p.invoice_id
                JOIN fee_invoice_items fii ON fii.invoice_id = fi.id
                JOIN fee_types ft ON ft.id = fii.fee_type_id
                WHERE (p.payment_date AT TIME ZONE :tz)::date BETWEEN :from_date AND :to_date
                GROUP BY ft.code, ft.name
                ORDER BY total_amount DESC, ft.name ASC
                """
                ),
                {"tz": tz, "from_date": start_d, "to_date": end_d},
            )
            .mappings()
            .all()
        )

        result_rows = [
            FeeCollectionRow(
                period=str(r["period"]),
                payment_count=int(r["payment_count"]),
                total_collected=quantize_2dp(r["total_collected"]),
            )
            for r in rows
        ]
        grand_total = quantize_2dp(sum((r.total_collected for r in result_rows), ZERO))

        return FeeCollectionReport(
            granularity=granularity,
            from_date=start_d,
            to_date=end_d,
            grand_total=grand_total,
            rows=result_rows,
            by_category=[
                FeeCategoryCollectionRow(
                    fee_type_code=str(r["fee_type_code"]),
                    fee_type_name=str(r["fee_type_name"]),
                    total_billed_on_paid_invoices=quantize_2dp(r["total_amount"]),
                )
                for r in cat_rows
            ],
        )


def get_outstanding_report(
    class_id: int | None = None, session: Session | None = None
) -> OutstandingReport:
    with unit_of_work(session) as db:
        cfg = get_settings(session=db)
        today_date = clock.today(cfg.school_timezone)

        sql = """
            SELECT fi.id AS invoice_id, fi.invoice_no, s.id AS student_id,
                   s.admission_no, s.full_name AS student_name, s.father_name,
                   s.contact_number, c.id AS class_id, c.class_name,
                   fi.invoice_date, fi.due_date,
                   (:today - fi.invoice_date) AS age_days,
                   fi.total_amount
            FROM fee_invoices fi
            JOIN students s ON s.id = fi.student_id
            JOIN student_enrollments se ON se.id = fi.enrollment_id
            JOIN classes c ON c.id = se.class_id
            WHERE fi.status = 'issued'
        """
        params: dict[str, object] = {"today": today_date}
        if class_id is not None:
            sql += " AND c.id = :class_id"
            params["class_id"] = class_id
        sql += " ORDER BY fi.invoice_date ASC, fi.id ASC"

        rows = db.execute(text(sql), params).mappings().all()
        items = [
            OutstandingInvoiceRow(
                invoice_id=int(r["invoice_id"]),
                invoice_no=str(r["invoice_no"]),
                student_id=int(r["student_id"]),
                admission_no=str(r["admission_no"]),
                student_name=str(r["student_name"]),
                father_name=str(r["father_name"]),
                contact_number=r["contact_number"],
                class_id=int(r["class_id"]),
                class_name=str(r["class_name"]),
                invoice_date=r["invoice_date"],
                due_date=r["due_date"],
                age_days=int(r["age_days"]),
                total_amount=quantize_2dp(r["total_amount"]),
            )
            for r in rows
        ]
        total_out = quantize_2dp(sum((r.total_amount for r in items), ZERO))
        return OutstandingReport(
            total_count=len(items),
            total_outstanding=total_out,
            rows=items,
        )


def get_student_attendance_report(
    scope: Literal["daily", "monthly", "class"] = "daily",
    target_date: date | None = None,
    month: int | None = None,
    year: int | None = None,
    class_id: int | None = None,
    session: Session | None = None,
) -> StudentAttendanceReport:
    with unit_of_work(session) as db:
        cfg = get_settings(session=db)
        today_date = clock.today(cfg.school_timezone)

        if scope in ("daily", "class"):
            ref_date = target_date or today_date
            sql = """
                SELECT c.id AS class_id, c.class_name,
                       COUNT(sa.id) AS total_marked,
                       COUNT(sa.id) FILTER (WHERE sa.status = 'present') AS present,
                       COUNT(sa.id) FILTER (WHERE sa.status = 'absent') AS absent,
                       COUNT(sa.id) FILTER (WHERE sa.status = 'late') AS late,
                       COUNT(sa.id) FILTER (WHERE sa.status = 'leave') AS leave
                FROM classes c
                LEFT JOIN student_enrollments se ON se.class_id = c.id AND se.status = 'active'
                LEFT JOIN student_attendance sa ON sa.enrollment_id = se.id AND sa.attendance_date = :ref_date
                WHERE 1=1
            """
            params: dict[str, object] = {"ref_date": ref_date}
            if class_id is not None:
                sql += " AND c.id = :class_id"
                params["class_id"] = class_id
            sql += " GROUP BY c.id, c.class_name, c.sort_order ORDER BY c.sort_order"
            rows = db.execute(text(sql), params).mappings().all()
            return StudentAttendanceReport(
                scope=scope,
                daily_rows=[
                    StudentAttendanceDailyRow(
                        class_id=int(r["class_id"]),
                        class_name=str(r["class_name"]),
                        total_marked=int(r["total_marked"]),
                        present=int(r["present"]),
                        absent=int(r["absent"]),
                        late=int(r["late"]),
                        leave=int(r["leave"]),
                    )
                    for r in rows
                ],
            )

        m = month or today_date.month
        y = year or today_date.year
        sql = """
            SELECT s.id AS student_id, s.admission_no, s.full_name, c.class_name,
                   COUNT(sa.id) AS marked_days,
                   COUNT(sa.id) FILTER (WHERE sa.status = 'present') AS present,
                   COUNT(sa.id) FILTER (WHERE sa.status = 'absent') AS absent,
                   COUNT(sa.id) FILTER (WHERE sa.status = 'late') AS late,
                   COUNT(sa.id) FILTER (WHERE sa.status = 'leave') AS leave
            FROM student_enrollments se
            JOIN students s ON s.id = se.student_id
            JOIN classes c ON c.id = se.class_id
            LEFT JOIN student_attendance sa
                   ON sa.enrollment_id = se.id
                  AND EXTRACT(MONTH FROM sa.attendance_date) = :month
                  AND EXTRACT(YEAR FROM sa.attendance_date) = :year
            WHERE se.status = 'active'
        """
        params = {"month": m, "year": y}
        if class_id is not None:
            sql += " AND c.id = :class_id"
            params["class_id"] = class_id
        sql += " GROUP BY s.id, s.admission_no, s.full_name, c.class_name, c.sort_order ORDER BY c.sort_order, s.full_name"
        rows = db.execute(text(sql), params).mappings().all()
        return StudentAttendanceReport(
            scope="monthly",
            monthly_rows=[
                StudentAttendanceMonthlyRow(
                    student_id=int(r["student_id"]),
                    admission_no=str(r["admission_no"]),
                    full_name=str(r["full_name"]),
                    class_name=str(r["class_name"]),
                    marked_days=int(r["marked_days"]),
                    present=int(r["present"]),
                    absent=int(r["absent"]),
                    late=int(r["late"]),
                    leave=int(r["leave"]),
                    attendance_percentage=_calc_attendance_pct(
                        int(r["present"]),
                        int(r["late"]),
                        int(r["leave"]),
                        int(r["marked_days"]),
                        cfg.attendance_count_late_as_present,
                        cfg.attendance_leave_counts_as_absence,
                    ),
                )
                for r in rows
            ],
        )


def get_teacher_attendance_report(
    scope: Literal["daily", "monthly"] = "daily",
    target_date: date | None = None,
    month: int | None = None,
    year: int | None = None,
    session: Session | None = None,
) -> TeacherAttendanceReport:
    with unit_of_work(session) as db:
        cfg = get_settings(session=db)
        today_date = clock.today(cfg.school_timezone)

        if scope == "daily":
            ref_date = target_date or today_date
            rows = (
                db.execute(
                    text(
                        """
                    SELECT t.id AS teacher_id, t.teacher_no, t.full_name,
                           COALESCE(ta.status, 'unmarked') AS status, ta.remarks
                    FROM teachers t
                    LEFT JOIN teacher_attendance ta
                           ON ta.teacher_id = t.id AND ta.attendance_date = :ref_date
                    WHERE t.status = 'active'
                    ORDER BY t.full_name
                    """
                    ),
                    {"ref_date": ref_date},
                )
                .mappings()
                .all()
            )
            return TeacherAttendanceReport(
                scope="daily",
                daily_rows=[
                    TeacherAttendanceDailyRow(
                        teacher_id=int(r["teacher_id"]),
                        teacher_no=str(r["teacher_no"]),
                        full_name=str(r["full_name"]),
                        status=str(r["status"]),
                        remarks=r["remarks"],
                    )
                    for r in rows
                ],
            )

        m = month or today_date.month
        y = year or today_date.year
        rows = (
            db.execute(
                text(
                    """
                SELECT t.id AS teacher_id, t.teacher_no, t.full_name,
                       COUNT(ta.id) AS marked_days,
                       COUNT(ta.id) FILTER (WHERE ta.status = 'present') AS present,
                       COUNT(ta.id) FILTER (WHERE ta.status = 'absent') AS absent,
                       COUNT(ta.id) FILTER (WHERE ta.status = 'late') AS late,
                       COUNT(ta.id) FILTER (WHERE ta.status = 'leave') AS leave
                FROM teachers t
                LEFT JOIN teacher_attendance ta
                       ON ta.teacher_id = t.id
                      AND EXTRACT(MONTH FROM ta.attendance_date) = :month
                      AND EXTRACT(YEAR FROM ta.attendance_date) = :year
                WHERE t.status = 'active'
                GROUP BY t.id, t.teacher_no, t.full_name
                ORDER BY t.full_name
                """
                ),
                {"month": m, "year": y},
            )
            .mappings()
            .all()
        )
        return TeacherAttendanceReport(
            scope="monthly",
            monthly_rows=[
                TeacherAttendanceMonthlyRow(
                    teacher_id=int(r["teacher_id"]),
                    teacher_no=str(r["teacher_no"]),
                    full_name=str(r["full_name"]),
                    marked_days=int(r["marked_days"]),
                    present=int(r["present"]),
                    absent=int(r["absent"]),
                    late=int(r["late"]),
                    leave=int(r["leave"]),
                    attendance_percentage=_calc_attendance_pct(
                        int(r["present"]),
                        int(r["late"]),
                        int(r["leave"]),
                        int(r["marked_days"]),
                        cfg.attendance_count_late_as_present,
                        cfg.attendance_leave_counts_as_absence,
                    ),
                )
                for r in rows
            ],
        )


def get_book_sales_report(
    from_date: date | None = None,
    to_date: date | None = None,
    session: Session | None = None,
) -> BookSalesReport:
    with unit_of_work(session) as db:
        cfg = get_settings(session=db)
        tz = cfg.school_timezone
        today_date = clock.today(tz)
        end_d = to_date or today_date
        start_d = from_date or end_d.replace(day=1)

        pkg_rows = (
            db.execute(
                text(
                    """
                SELECT bp.id AS reference_id, bp.package_name AS item_name, c.class_name,
                       COALESCE(SUM(fii.quantity), 0) AS quantity_sold,
                       COALESCE(SUM(fii.amount), 0) AS total_amount,
                       STRING_AGG(DISTINCT excluded.book_names, ', ' ORDER BY excluded.book_names)
                           AS excluded_books_summary
                FROM fee_invoice_items fii
                JOIN fee_invoices fi ON fi.id = fii.invoice_id
                JOIN payments p ON p.invoice_id = fi.id
                JOIN book_packages bp ON bp.id = fii.package_id
                JOIN classes c ON c.id = bp.class_id
                LEFT JOIN (
                    SELECT eb.invoice_item_id,
                           STRING_AGG(DISTINCT eb.book_name, ', ' ORDER BY eb.book_name) AS book_names
                    FROM invoice_item_excluded_books eb
                    GROUP BY eb.invoice_item_id
                ) excluded ON excluded.invoice_item_id = fii.id
                WHERE fi.status = 'paid'
                  AND fii.package_id IS NOT NULL
                  AND (p.payment_date AT TIME ZONE :tz)::date BETWEEN :from_date AND :to_date
                GROUP BY bp.id, bp.package_name, c.class_name, c.sort_order
                ORDER BY c.sort_order, bp.package_name
                """
                ),
                {"tz": tz, "from_date": start_d, "to_date": end_d},
            )
            .mappings()
            .all()
        )

        book_rows = (
            db.execute(
                text(
                    """
                SELECT b.id AS reference_id, b.book_name AS item_name, c.class_name,
                       COALESCE(SUM(fii.quantity), 0) AS quantity_sold,
                       COALESCE(SUM(fii.amount), 0) AS total_amount
                FROM fee_invoice_items fii
                JOIN fee_invoices fi ON fi.id = fii.invoice_id
                JOIN payments p ON p.invoice_id = fi.id
                JOIN books b ON b.id = fii.book_id
                JOIN classes c ON c.id = b.class_id
                WHERE fi.status = 'paid'
                  AND fii.book_id IS NOT NULL
                  AND (p.payment_date AT TIME ZONE :tz)::date BETWEEN :from_date AND :to_date
                GROUP BY b.id, b.book_name, c.class_name, c.sort_order
                ORDER BY c.sort_order, b.book_name
                """
                ),
                {"tz": tz, "from_date": start_d, "to_date": end_d},
            )
            .mappings()
            .all()
        )

        rows: list[BookSalesRow] = [
            BookSalesRow(
                item_kind="package",
                reference_id=int(r["reference_id"]),
                item_name=str(r["item_name"]),
                class_name=str(r["class_name"]),
                quantity_sold=int(r["quantity_sold"]),
                total_amount=quantize_2dp(r["total_amount"]),
                excluded_books_summary=r["excluded_books_summary"],
            )
            for r in pkg_rows
        ] + [
            BookSalesRow(
                item_kind="individual",
                reference_id=int(r["reference_id"]),
                item_name=str(r["item_name"]),
                class_name=str(r["class_name"]),
                quantity_sold=int(r["quantity_sold"]),
                total_amount=quantize_2dp(r["total_amount"]),
                excluded_books_summary=None,
            )
            for r in book_rows
        ]
        grand_total = quantize_2dp(sum((r.total_amount for r in rows), ZERO))
        return BookSalesReport(
            from_date=start_d,
            to_date=end_d,
            grand_total=grand_total,
            rows=rows,
        )


def get_admissions_report(
    from_date: date | None = None,
    to_date: date | None = None,
    class_id: int | None = None,
    session: Session | None = None,
) -> AdmissionsReport:
    with unit_of_work(session) as db:
        cfg = get_settings(session=db)
        today_date = clock.today(cfg.school_timezone)
        end_d = to_date or today_date
        start_d = from_date or end_d.replace(month=1, day=1)

        summary_sql = """
            SELECT to_char(s.admission_date, 'YYYY-MM') AS period,
                   c.id AS class_id, c.class_name,
                   COUNT(*) AS admission_count
            FROM students s
            JOIN student_enrollments se ON se.student_id = s.id
            JOIN classes c ON c.id = se.class_id
            WHERE se.id = (
                SELECT MIN(se2.id) FROM student_enrollments se2 WHERE se2.student_id = s.id
            )
              AND s.admission_date BETWEEN :from_date AND :to_date
        """
        params: dict[str, object] = {"from_date": start_d, "to_date": end_d}
        if class_id is not None:
            summary_sql += " AND c.id = :class_id"
            params["class_id"] = class_id
        summary_sql += " GROUP BY 1, c.id, c.class_name, c.sort_order ORDER BY 1, c.sort_order"
        sum_rows = db.execute(text(summary_sql), params).mappings().all()

        detail_sql = """
            SELECT s.id AS student_id, s.admission_no, s.full_name, s.father_name,
                   c.class_name, s.admission_date, s.status
            FROM students s
            JOIN student_enrollments se ON se.student_id = s.id
            JOIN classes c ON c.id = se.class_id
            WHERE se.id = (
                SELECT MIN(se2.id) FROM student_enrollments se2 WHERE se2.student_id = s.id
            )
              AND s.admission_date BETWEEN :from_date AND :to_date
        """
        if class_id is not None:
            detail_sql += " AND c.id = :class_id"
        detail_sql += " ORDER BY s.admission_date DESC, s.id DESC"
        det_rows = db.execute(text(detail_sql), params).mappings().all()

        return AdmissionsReport(
            from_date=start_d,
            to_date=end_d,
            total_admissions=len(det_rows),
            summary=[
                AdmissionSummaryRow(
                    period=str(r["period"]),
                    class_id=int(r["class_id"]),
                    class_name=str(r["class_name"]),
                    admission_count=int(r["admission_count"]),
                )
                for r in sum_rows
            ],
            rows=[
                AdmissionDetailRow(
                    student_id=int(r["student_id"]),
                    admission_no=str(r["admission_no"]),
                    full_name=str(r["full_name"]),
                    father_name=str(r["father_name"]),
                    class_name=str(r["class_name"]),
                    admission_date=r["admission_date"],
                    status=str(r["status"]),
                )
                for r in det_rows
            ],
        )
