import { useEffect, useState, type ReactNode } from "react";
import { useSearchParams } from "react-router-dom";
import { Download, Printer } from "lucide-react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { MoneyText } from "../../components/MoneyText";
import { StatusBadge } from "../../components/StatusBadge";
import { downloadCsv, type Schemas } from "../../lib/api";
import { formatDate, todayIsoDate } from "../../lib/format";
import { useClassesQuery } from "../academic/api";
import {
  useAdmissionsReportQuery,
  useBookSalesReportQuery,
  useFeeCollectionReportQuery,
  useOutstandingReportQuery,
  useStudentAttendanceReportQuery,
  useTeacherAttendanceReportQuery,
} from "./api";

type ReportTab =
  | "fee"
  | "outstanding"
  | "student-attendance"
  | "teacher-attendance"
  | "books"
  | "admissions";

export function ReportsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab = searchParams.get("tab") as ReportTab | null;
  const validTabs: ReportTab[] = [
    "fee",
    "outstanding",
    "student-attendance",
    "teacher-attendance",
    "books",
    "admissions",
  ];
  const [tab, setTab] = useState<ReportTab>(
    initialTab && validTabs.includes(initialTab) ? initialTab : "fee",
  );

  useEffect(() => {
    const paramTab = searchParams.get("tab") as ReportTab | null;
    if (paramTab && validTabs.includes(paramTab) && paramTab !== tab) {
      setTab(paramTab);
    }
  }, [searchParams]); // eslint-disable-line react-hooks/exhaustive-deps
  const [fromDate, setFromDate] = useState(todayIsoDate().slice(0, 8) + "01");
  const [toDate, setToDate] = useState(todayIsoDate());
  const [granularity, setGranularity] = useState<"daily" | "monthly" | "yearly">("daily");
  const [classId, setClassId] = useState<number | undefined>();
  const [attendanceScope, setAttendanceScope] = useState<"daily" | "monthly" | "class">("daily");
  const [attendanceDate, setAttendanceDate] = useState(todayIsoDate());
  const [month, setMonth] = useState(new Date().getMonth() + 1);
  const [year, setYear] = useState(new Date().getFullYear());
  const [teacherScope, setTeacherScope] = useState<"daily" | "monthly">("daily");
  const classes = useClassesQuery();

  const fees = useFeeCollectionReportQuery(granularity, fromDate, toDate);
  const outstanding = useOutstandingReportQuery(classId);
  const studentAtt = useStudentAttendanceReportQuery(
    attendanceScope,
    attendanceDate,
    month,
    year,
    classId,
  );
  const teacherAtt = useTeacherAttendanceReportQuery(teacherScope, attendanceDate, month, year);
  const books = useBookSalesReportQuery(fromDate, toDate);
  const admissions = useAdmissionsReportQuery(fromDate, toDate, classId);

  const exportCsv = async (path: string, filename: string) => {
    await downloadCsv(path, filename);
  };

  const tabs: { id: ReportTab; label: string }[] = [
    { id: "fee", label: "Fee Collection" },
    { id: "outstanding", label: "Outstanding" },
    { id: "student-attendance", label: "Student Attendance" },
    { id: "teacher-attendance", label: "Teacher Attendance" },
    { id: "books", label: "Book Sales" },
    { id: "admissions", label: "Admissions" },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-primary">Analytics</p>
          <h2 className="mt-1 text-2xl font-bold">Reports</h2>
        </div>
        <div className="no-print flex gap-2">
          <button type="button" className="btn btn-secondary px-3 py-2 text-sm" onClick={() => window.print()}>
            <Printer className="h-4 w-4" />
            Print
          </button>
        </div>
      </div>

      <div className="no-print flex flex-wrap gap-2 rounded-full shadow-md bg-bg-card p-2">
        {tabs.map((item) => (
          <button
            type="button"
            key={item.id}
            className={`rounded-full px-3 py-2 text-xs font-semibold ${
              tab === item.id
                ? "bg-primary text-text-inverse"
                : "text-text-secondary hover:bg-bg-muted"
            }`}
            onClick={() => {
              setTab(item.id);
              setSearchParams({ tab: item.id });
            }}
          >
            {item.label}
          </button>
        ))}
      </div>

      {tab === "fee" && (
        <FeeCollectionReport
          report={fees}
          granularity={granularity}
          setGranularity={setGranularity}
          fromDate={fromDate}
          setFromDate={setFromDate}
          toDate={toDate}
          setToDate={setToDate}
          onCsv={() =>
            exportCsv(
              `/api/v1/reports/fee-collection?format=csv&granularity=${granularity}&from_date=${fromDate}&to_date=${toDate}`,
              "fee-collection.csv",
            )
          }
        />
      )}

      {tab === "outstanding" && (
        <OutstandingReport
          report={outstanding}
          classes={classes.data}
          classId={classId}
          setClassId={setClassId}
          onCsv={() =>
            exportCsv(
              `/api/v1/reports/outstanding?format=csv${classId ? `&class_id=${classId}` : ""}`,
              "outstanding-invoices.csv",
            )
          }
        />
      )}

      {tab === "student-attendance" && (
        <StudentAttendanceReport
          report={studentAtt}
          classes={classes.data}
          classId={classId}
          setClassId={setClassId}
          scope={attendanceScope}
          setScope={setAttendanceScope}
          date={attendanceDate}
          setDate={setAttendanceDate}
          month={month}
          setMonth={setMonth}
          year={year}
          setYear={setYear}
          onCsv={() =>
            exportCsv(
              `/api/v1/reports/attendance/students?format=csv&scope=${attendanceScope}&date=${attendanceDate}&month=${month}&year=${year}${classId ? `&class_id=${classId}` : ""}`,
              "student-attendance.csv",
            )
          }
        />
      )}

      {tab === "teacher-attendance" && (
        <TeacherAttendanceReport
          report={teacherAtt}
          scope={teacherScope}
          setScope={setTeacherScope}
          date={attendanceDate}
          setDate={setAttendanceDate}
          month={month}
          setMonth={setMonth}
          year={year}
          setYear={setYear}
          onCsv={() =>
            exportCsv(
              `/api/v1/reports/attendance/teachers?format=csv&scope=${teacherScope}&date=${attendanceDate}&month=${month}&year=${year}`,
              "teacher-attendance.csv",
            )
          }
        />
      )}

      {tab === "books" && (
        <BookSalesReport
          report={books}
          fromDate={fromDate}
          setFromDate={setFromDate}
          toDate={toDate}
          setToDate={setToDate}
          onCsv={() =>
            exportCsv(
              `/api/v1/reports/book-sales?format=csv&from_date=${fromDate}&to_date=${toDate}`,
              "book-sales.csv",
            )
          }
        />
      )}

      {tab === "admissions" && (
        <AdmissionsReport
          report={admissions}
          classes={classes.data}
          classId={classId}
          setClassId={setClassId}
          fromDate={fromDate}
          setFromDate={setFromDate}
          toDate={toDate}
          setToDate={setToDate}
          onCsv={() =>
            exportCsv(
              `/api/v1/reports/admissions?format=csv&from_date=${fromDate}&to_date=${toDate}${classId ? `&class_id=${classId}` : ""}`,
              "admissions.csv",
            )
          }
        />
      )}
    </div>
  );
}

function ReportShell({
  title,
  onCsv,
  toolbar,
  children,
}: {
  title: string;
  onCsv: () => void;
  toolbar: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="card p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-sm font-bold">{title}</h3>
        <button type="button" className="no-print btn btn-secondary px-3 py-2 text-sm" onClick={onCsv}>
          <Download className="h-4 w-4" />
          CSV
        </button>
      </div>
      <div className="no-print report-toolbar mb-5">{toolbar}</div>
      {children}
    </section>
  );
}

function FeeCollectionReport({
  report,
  granularity,
  setGranularity,
  fromDate,
  setFromDate,
  toDate,
  setToDate,
  onCsv,
}: {
  report: ReturnType<typeof useFeeCollectionReportQuery>;
  granularity: "daily" | "monthly" | "yearly";
  setGranularity: (value: "daily" | "monthly" | "yearly") => void;
  fromDate: string;
  setFromDate: (value: string) => void;
  toDate: string;
  setToDate: (value: string) => void;
  onCsv: () => void;
}) {
  if (report.isLoading) return <ReportLoading />;
  if (report.isError) return <ReportError />;
  const data = report.data!;
  const columns: ColumnDef<(typeof data.rows)[number]>[] = [
    { key: "period", header: "Period", render: (row) => row.period },
    { key: "count", header: "Payments", align: "right", render: (row) => row.payment_count },
    {
      key: "total",
      header: "Collected",
      align: "right",
      render: (row) => <MoneyText value={row.total_collected} />,
    },
  ];
  return (
    <ReportShell
      title={`Fee Collection - ${granularity}`}
      onCsv={onCsv}
      toolbar={
        <>
          <label className="report-field">
            Granularity
            <select value={granularity} onChange={(event) => setGranularity(event.target.value as "daily" | "monthly" | "yearly")}>
              <option value="daily">Daily</option>
              <option value="monthly">Monthly</option>
              <option value="yearly">Yearly</option>
            </select>
          </label>
          <label className="report-field">
            From
            <input type="date" value={fromDate} onChange={(event) => setFromDate(event.target.value)} />
          </label>
          <label className="report-field">
            To
            <input type="date" value={toDate} onChange={(event) => setToDate(event.target.value)} />
          </label>
        </>
      }
    >
      <div className="mb-4 rounded-lg bg-primary-light px-4 py-3 text-sm">
        Grand total: <MoneyText value={data.grand_total} className="font-bold" />
      </div>
      <DataTable
        columns={columns}
        data={data.rows}
        rowKey={(row) => row.period}
        empty={<EmptyState title="No fee collection for this period" />}
        search={{
          label: "Search fee collection",
          placeholder: "Period",
          getSearchText: (row) => row.period,
        }}
        pageSize={10}
      />
      {data.by_category.length > 0 && (
        <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {data.by_category.map((category: Schemas["FeeCategoryCollectionRow"]) => (
            <div key={category.fee_type_code} className="rounded-lg border border-border-color p-3">
              <p className="text-xs text-text-muted">{category.fee_type_name}</p>
              <MoneyText
                value={category.total_billed_on_paid_invoices}
                className="mt-1 block text-sm font-bold"
              />
            </div>
          ))}
        </div>
      )}
    </ReportShell>
  );
}

function OutstandingReport({
  report,
  classes,
  classId,
  setClassId,
  onCsv,
}: {
  report: ReturnType<typeof useOutstandingReportQuery>;
  classes: ReturnType<typeof useClassesQuery>["data"];
  classId: number | undefined;
  setClassId: (value: number | undefined) => void;
  onCsv: () => void;
}) {
  if (report.isLoading) return <ReportLoading />;
  if (report.isError) return <ReportError />;
  const data = report.data!;
  const columns: ColumnDef<(typeof data.rows)[number]>[] = [
    { key: "invoice", header: "Invoice", render: (row) => row.invoice_no },
    { key: "student", header: "Student", render: (row) => row.student_name },
    { key: "admission", header: "Admission", render: (row) => row.admission_no },
    { key: "class", header: "Class", render: (row) => row.class_name },
    { key: "date", header: "Invoice Date", render: (row) => formatDate(row.invoice_date) },
    { key: "age", header: "Age", align: "right", render: (row) => `${row.age_days} days` },
    { key: "total", header: "Amount", align: "right", render: (row) => <MoneyText value={row.total_amount} /> },
  ];
  return (
    <ReportShell
      title="Outstanding Invoices"
      onCsv={onCsv}
      toolbar={
        <label className="report-field">
          Class
          <select
            value={classId ?? ""}
            onChange={(event) => setClassId(event.target.value ? Number(event.target.value) : undefined)}
          >
            <option value="">All classes</option>
            {(classes ?? []).map((item: Schemas["SchoolClassRead"]) => (
              <option key={item.id} value={item.id}>
                {item.class_name}
              </option>
            ))}
          </select>
        </label>
      }
    >
      <div className="mb-4 flex gap-6 rounded-lg bg-bg-muted px-4 py-3 text-sm">
        <span>Count: <strong>{data.total_count}</strong></span>
        <span>Outstanding: <MoneyText value={data.total_outstanding} className="font-bold" /></span>
      </div>
      <DataTable
        columns={columns}
        data={data.rows}
        rowKey={(row) => row.invoice_id}
        empty={<EmptyState title="No outstanding invoices" />}
        search={{
          label: "Search outstanding invoices",
          placeholder: "Invoice, student, admission, or class",
          getSearchText: (row) => `${row.invoice_no} ${row.student_name} ${row.admission_no} ${row.class_name}`,
        }}
        pageSize={10}
      />
    </ReportShell>
  );
}

function StudentAttendanceReport({
  report,
  classes,
  classId,
  setClassId,
  scope,
  setScope,
  date,
  setDate,
  month,
  setMonth,
  year,
  setYear,
  onCsv,
}: {
  report: ReturnType<typeof useStudentAttendanceReportQuery>;
  classes: ReturnType<typeof useClassesQuery>["data"];
  classId: number | undefined;
  setClassId: (value: number | undefined) => void;
  scope: "daily" | "monthly" | "class";
  setScope: (value: "daily" | "monthly" | "class") => void;
  date: string;
  setDate: (value: string) => void;
  month: number;
  setMonth: (value: number) => void;
  year: number;
  setYear: (value: number) => void;
  onCsv: () => void;
}) {
  if (report.isLoading) return <ReportLoading />;
  if (report.isError) return <ReportError />;
  const data = report.data!;
  const dailyColumns: ColumnDef<(typeof data.daily_rows)[number]>[] = [
    { key: "class", header: "Class", render: (row) => row.class_name },
    { key: "marked", header: "Marked", align: "right", render: (row) => row.total_marked },
    { key: "present", header: "Present", align: "right", render: (row) => row.present },
    { key: "absent", header: "Absent", align: "right", render: (row) => row.absent },
    { key: "late", header: "Late", align: "right", render: (row) => row.late },
    { key: "leave", header: "Leave", align: "right", render: (row) => row.leave },
  ];
  const monthlyColumns: ColumnDef<(typeof data.monthly_rows)[number]>[] = [
    { key: "admission", header: "Admission", render: (row) => row.admission_no },
    { key: "student", header: "Student", render: (row) => row.full_name },
    { key: "class", header: "Class", render: (row) => row.class_name },
    { key: "marked", header: "Marked", align: "right", render: (row) => row.marked_days },
    { key: "percentage", header: "Percentage", align: "right", render: (row) => `${row.attendance_percentage}%` },
  ];
  return (
    <ReportShell
      title="Student Attendance"
      onCsv={onCsv}
      toolbar={
        <>
          <label className="report-field">Scope
            <select value={scope} onChange={(event) => setScope(event.target.value as "daily" | "monthly" | "class")}>
              <option value="daily">Daily</option>
              <option value="monthly">Monthly</option>
              <option value="class">Class</option>
            </select>
          </label>
          {(scope === "daily" || scope === "class") && (
            <label className="report-field">Date
              <input type="date" value={date} onChange={(event) => setDate(event.target.value)} />
            </label>
          )}
          {scope === "monthly" && (
            <>
              <label className="report-field">Month
                <select value={month} onChange={(event) => setMonth(Number(event.target.value))}>
                  {Array.from({ length: 12 }, (_, index) => index + 1).map((item) => (
                    <option key={item} value={item}>{item}</option>
                  ))}
                </select>
              </label>
              <label className="report-field">Year
                <input type="number" min="2000" max="2200" value={year} onChange={(event) => setYear(Number(event.target.value))} />
              </label>
            </>
          )}
          <label className="report-field">Class
            <select value={classId ?? ""} onChange={(event) => setClassId(event.target.value ? Number(event.target.value) : undefined)}>
              <option value="">All classes</option>
              {(classes ?? []).map((item: Schemas["SchoolClassRead"]) => <option key={item.id} value={item.id}>{item.class_name}</option>)}
            </select>
          </label>
        </>
      }
    >
      {scope === "monthly" ? (
        <DataTable
          columns={monthlyColumns}
          data={data.monthly_rows}
          rowKey={(row) => row.student_id}
          empty={<EmptyState title="No monthly attendance" />}
          search={{
            label: "Search monthly student attendance",
            placeholder: "Student, admission, or class",
            getSearchText: (row) => `${row.full_name} ${row.admission_no} ${row.class_name}`,
          }}
          pageSize={10}
        />
      ) : (
        <DataTable
          columns={dailyColumns}
          data={data.daily_rows}
          rowKey={(row) => row.class_id}
          empty={<EmptyState title="No daily attendance" />}
          search={{
            label: "Search daily student attendance",
            placeholder: "Class name",
            getSearchText: (row) => row.class_name,
          }}
          pageSize={10}
        />
      )}
    </ReportShell>
  );
}

function TeacherAttendanceReport({
  report,
  scope,
  setScope,
  date,
  setDate,
  month,
  setMonth,
  year,
  setYear,
  onCsv,
}: {
  report: ReturnType<typeof useTeacherAttendanceReportQuery>;
  scope: "daily" | "monthly";
  setScope: (value: "daily" | "monthly") => void;
  date: string;
  setDate: (value: string) => void;
  month: number;
  setMonth: (value: number) => void;
  year: number;
  setYear: (value: number) => void;
  onCsv: () => void;
}) {
  if (report.isLoading) return <ReportLoading />;
  if (report.isError) return <ReportError />;
  const data = report.data!;
  const dailyColumns: ColumnDef<(typeof data.daily_rows)[number]>[] = [
    { key: "teacher-no", header: "Teacher No", render: (row) => row.teacher_no },
    { key: "name", header: "Name", render: (row) => row.full_name },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.status} /> },
    { key: "remarks", header: "Remarks", render: (row) => row.remarks ?? "—" },
  ];
  const monthlyColumns: ColumnDef<(typeof data.monthly_rows)[number]>[] = [
    { key: "teacher-no", header: "Teacher No", render: (row) => row.teacher_no },
    { key: "name", header: "Name", render: (row) => row.full_name },
    { key: "marked", header: "Marked", align: "right", render: (row) => row.marked_days },
    { key: "present", header: "Present", align: "right", render: (row) => row.present },
    { key: "absent", header: "Absent", align: "right", render: (row) => row.absent },
    { key: "late", header: "Late", align: "right", render: (row) => row.late },
    { key: "leave", header: "Leave", align: "right", render: (row) => row.leave },
    { key: "percentage", header: "Percentage", align: "right", render: (row) => `${row.attendance_percentage}%` },
  ];
  return (
    <ReportShell
      title="Teacher Attendance"
      onCsv={onCsv}
      toolbar={
        <>
          <label className="report-field">Scope
            <select value={scope} onChange={(event) => setScope(event.target.value as "daily" | "monthly")}>
              <option value="daily">Daily</option>
              <option value="monthly">Monthly</option>
            </select>
          </label>
          {scope === "daily" ? (
            <label className="report-field">Date
              <input type="date" value={date} onChange={(event) => setDate(event.target.value)} />
            </label>
          ) : (
            <>
              <label className="report-field">Month
                <select value={month} onChange={(event) => setMonth(Number(event.target.value))}>
                  {Array.from({ length: 12 }, (_, index) => index + 1).map((item) => (
                    <option key={item} value={item}>{item}</option>
                  ))}
                </select>
              </label>
              <label className="report-field">Year
                <input type="number" min="2000" max="2200" value={year} onChange={(event) => setYear(Number(event.target.value))} />
              </label>
            </>
          )}
        </>
      }
    >
      {scope === "monthly" ? (
        <DataTable
          columns={monthlyColumns}
          data={data.monthly_rows}
          rowKey={(row) => row.teacher_id}
          empty={<EmptyState title="No monthly teacher attendance" />}
          search={{
            label: "Search monthly teacher attendance",
            placeholder: "Teacher name or number",
            getSearchText: (row) => `${row.full_name} ${row.teacher_no}`,
          }}
          pageSize={10}
        />
      ) : (
        <DataTable
          columns={dailyColumns}
          data={data.daily_rows}
          rowKey={(row) => row.teacher_id}
          empty={<EmptyState title="No daily teacher attendance" />}
          search={{
            label: "Search daily teacher attendance",
            placeholder: "Teacher name or number",
            getSearchText: (row) => `${row.full_name} ${row.teacher_no}`,
          }}
          pageSize={10}
        />
      )}
    </ReportShell>
  );
}

function BookSalesReport({
  report,
  fromDate,
  setFromDate,
  toDate,
  setToDate,
  onCsv,
}: {
  report: ReturnType<typeof useBookSalesReportQuery>;
  fromDate: string;
  setFromDate: (value: string) => void;
  toDate: string;
  setToDate: (value: string) => void;
  onCsv: () => void;
}) {
  if (report.isLoading) return <ReportLoading />;
  if (report.isError) return <ReportError />;
  const data = report.data!;
  const columns: ColumnDef<(typeof data.rows)[number]>[] = [
    { key: "kind", header: "Kind", render: (row) => <StatusBadge status={row.item_kind} /> },
    { key: "name", header: "Item", render: (row) => row.item_name },
    { key: "class", header: "Class", render: (row) => row.class_name },
    { key: "qty", header: "Quantity", align: "right", render: (row) => row.quantity_sold },
    { key: "amount", header: "Amount", align: "right", render: (row) => <MoneyText value={row.total_amount} /> },
    { key: "excluded", header: "Excluded Books", render: (row) => row.excluded_books_summary ?? "—" },
  ];
  return (
    <ReportShell
      title="Book and Package Sales"
      onCsv={onCsv}
      toolbar={
        <>
          <label className="report-field">From
            <input type="date" value={fromDate} onChange={(event) => setFromDate(event.target.value)} />
          </label>
          <label className="report-field">To
            <input type="date" value={toDate} onChange={(event) => setToDate(event.target.value)} />
          </label>
        </>
      }
    >
      <div className="mb-4 rounded-lg bg-primary-light px-4 py-3 text-sm">
        Grand total: <MoneyText value={data.grand_total} className="font-bold" />
      </div>
      <DataTable
        columns={columns}
        data={data.rows}
        rowKey={(row) => `${row.item_kind}-${row.reference_id}`}
        empty={<EmptyState title="No book sales in this period" />}
        search={{
          label: "Search book sales",
          placeholder: "Book or class",
          getSearchText: (row) => `${row.item_name} ${row.class_name} ${row.item_kind}`,
        }}
        pageSize={10}
      />
    </ReportShell>
  );
}

function AdmissionsReport({
  report,
  classes,
  classId,
  setClassId,
  fromDate,
  setFromDate,
  toDate,
  setToDate,
  onCsv,
}: {
  report: ReturnType<typeof useAdmissionsReportQuery>;
  classes: ReturnType<typeof useClassesQuery>["data"];
  classId: number | undefined;
  setClassId: (value: number | undefined) => void;
  fromDate: string;
  setFromDate: (value: string) => void;
  toDate: string;
  setToDate: (value: string) => void;
  onCsv: () => void;
}) {
  if (report.isLoading) return <ReportLoading />;
  if (report.isError) return <ReportError />;
  const data = report.data!;
  const columns: ColumnDef<(typeof data.rows)[number]>[] = [
    { key: "admission", header: "Admission", render: (row) => row.admission_no },
    { key: "name", header: "Student", render: (row) => row.full_name },
    { key: "father", header: "Father", render: (row) => row.father_name },
    { key: "class", header: "Class", render: (row) => row.class_name },
    { key: "date", header: "Admission Date", render: (row) => formatDate(row.admission_date) },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.status} /> },
  ];
  return (
    <ReportShell
      title="Admission Statistics"
      onCsv={onCsv}
      toolbar={
        <>
          <label className="report-field">From
            <input type="date" value={fromDate} onChange={(event) => setFromDate(event.target.value)} />
          </label>
          <label className="report-field">To
            <input type="date" value={toDate} onChange={(event) => setToDate(event.target.value)} />
          </label>
          <label className="report-field">Class
            <select value={classId ?? ""} onChange={(event) => setClassId(event.target.value ? Number(event.target.value) : undefined)}>
              <option value="">All classes</option>
              {(classes ?? []).map((item: Schemas["SchoolClassRead"]) => <option key={item.id} value={item.id}>{item.class_name}</option>)}
            </select>
          </label>
        </>
      }
    >
      <div className="mb-4 flex flex-wrap gap-3">
        <div className="rounded-lg bg-primary-light px-4 py-3 text-sm">
          Total admissions: <strong>{data.total_admissions}</strong>
        </div>
        {data.summary.map((item: Schemas["AdmissionSummaryRow"]) => (
          <div key={`${item.period}-${item.class_id}`} className="rounded-lg border border-border-color px-4 py-3 text-sm">
            {item.period} - {item.class_name}: <strong>{item.admission_count}</strong>
          </div>
        ))}
      </div>
      <DataTable
        columns={columns}
        data={data.rows}
        rowKey={(row) => row.student_id}
        empty={<EmptyState title="No admissions in this period" />}
        search={{
          label: "Search admissions",
          placeholder: "Student, admission, or class",
          getSearchText: (row) => `${row.full_name} ${row.admission_no} ${row.class_name} ${row.status}`,
        }}
        pageSize={10}
      />
    </ReportShell>
  );
}

function ReportLoading() {
  return <div className="card p-6 text-sm text-text-muted">Loading report...</div>;
}

function ReportError() {
  return <div className="card-strong border border-danger-border p-6 text-sm text-danger">Unable to load report data.</div>;
}
