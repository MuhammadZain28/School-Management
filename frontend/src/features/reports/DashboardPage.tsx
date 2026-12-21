import { EmptyState } from "../../components/EmptyState";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { MoneyText } from "../../components/MoneyText";
import { formatDate, formatDateTime, formatMoney } from "../../lib/format";
import type { Schemas } from "../../lib/api";
import { useDashboardQuery } from "./api";
import { DotIcon } from "lucide-react";
import { AnalyticsPieChart } from "../../components/AnalyticsPieChart";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const chartTick = { fill: "var(--chart-axis)", fontSize: 11 };

export function formatCollectionMonth(period: string): string {
  const match = /^(\d{4})-(\d{2})$/.exec(period);
  if (!match) return period;

  const year = Number(match[1]);
  const month = Number(match[2]);
  if (month < 1 || month > 12) return period;

  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(year, month - 1, 1)));
}

export function DashboardPage() {
  const dashboard = useDashboardQuery();

  if (dashboard.isLoading) {
    return <div className="card p-6 text-sm text-text-muted">Loading dashboard...</div>;
  }
  if (dashboard.isError) {
    return (
      <div className="card-strong border border-danger-border p-6 text-sm text-danger">
        Unable to load dashboard data.
      </div>
    );
  }
  const data = dashboard.data!;

  const admissionColumns: ColumnDef<(typeof data.recent_admissions)[number]>[] = [
    { key: "admission", header: "Admission", render: (row) => row.admission_no },
    { key: "student", header: "Student", render: (row) => row.full_name },
    { key: "class", header: "Class", render: (row) => row.class_name ?? "—" },
    { key: "date", header: "Date", render: (row) => formatDate(row.admission_date) },
  ];

  const paymentColumns: ColumnDef<(typeof data.recent_payments)[number]>[] = [
    { key: "receipt", header: "Receipt", render: (row) => row.receipt_no },
    { key: "student", header: "Student", render: (row) => row.student_name },
    {
      key: "amount",
      header: "Amount",
      align: "right",
      render: (row) => <MoneyText value={row.amount_paid} />,
    },
    { key: "date", header: "Paid", render: (row) => formatDateTime(row.payment_date) },
  ];

  const studentAttendanceChart = [
    {
      name: "Present",
      value: data.today_student_attendance.present,
      fill: "var(--chart-primary)",
    },
    {
      name: "Absent",
      value: data.today_student_attendance.absent,
      fill: "transparent",
    },
    {
      name: "Late / Leave",
      value: data.today_student_attendance.late + data.today_student_attendance.leave,
      fill: "var(--chart-3)",
    },
  ].filter((d) => d.value > 0);

  const teacherAttendanceChart = [
    {
      name: "Present",
      value: data.today_teacher_attendance.present,
      fill: "var(--chart-primary)",
    },
    {
      name: "Absent",
      value: data.today_teacher_attendance.absent,
      fill: "var(--primary-light)",
    },
    {
      name: "Late / Leave",
      value: data.today_teacher_attendance.late + data.today_teacher_attendance.leave,
      fill: "var(--chart-3)",
    },
  ].filter((d) => d.value > 0);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="font-bold">Dashboard</h1>
        <p className="flex items-center text-xs font-semibold uppercase tracking-wide bg-primary text-text-inverse pl-1 pr-3 py-1 rounded-2xl shadow-md">
          <DotIcon />{data.current_academic_year?.year_name ?? "No current year"}
        </p>
      </div>
      <section className="grid grid-cols-2 gap-4">
        <div className="grid" aria-label="Dashboard summary">

          <div className={`kpi-card kpi-card-primary`}>
            <div className="flex flex-col justify-between border-b-2 border-border-color/40 h-2/3 pb-2">
              <div>
                <div className="flex justify-between items-center">
                  <p className="kpi-label">Fee's Collections</p>
                  <div className="kpi-icon">{<span className="font-bold">Rs.</span>}</div>
                </div>
                <p className="kpi-detail">Amount of Fee Collected this Month</p>
              </div>
              <div className="text-5xl text-text-inverse font-extrabold tracking-tight "><MoneyText value={data.fees_collected_this_month} /></div>
              <p className="kpi-detail">{data.total_active_students} Active Students · {data.total_active_teachers} Active Teachers</p>
            </div>
            <div className="grid grid-cols-3 gap-2 h-1/3">
              <div className="bg-white/16 rounded-sm px-3 py-2 text-text-inverse font-semibold flex flex-col justify-between">
                <p className="kpi-label">Outstanding Fees</p>
                <p className="kpi-val"><MoneyText value={data.outstanding_invoices_total}/></p>
                <span className="kpi-detail">{data.outstanding_invoices_count} Invoice(s) Pending</span>
              </div>
              <div className="bg-white/16 rounded-sm px-3 py-2 text-text-inverse font-semibold flex flex-col justify-between">
                <p className="kpi-label">Today's Collection</p>
                <p className="kpi-val"><MoneyText value={data.fees_collected_today}/></p>
                <span className="kpi-detail">{data.recent_payments.length} Recent Payment(s)</span>
              </div>
              <div className="bg-white/16 rounded-sm px-3 py-2 text-text-inverse font-semibold flex flex-col justify-between">
                <p className="kpi-label">Recent Admissions</p>
                <p className="kpi-val">{data.recent_admissions.length}</p>
                <span className="kpi-detail">{data.total_active_students} Total Enrolled</span>
              </div>
            </div>
          </div>
        </div>
        <div className="flex flex-col gap-4">
          <div className="grid grid-cols-2 gap-4 min-h-94">
            <AnalyticsPieChart
              data={studentAttendanceChart}
              label="Student Attendance"
              detail={`${data.today_student_attendance.present} Students are present out of ${data.today_student_attendance.total_marked} Students`}
            />
            <AnalyticsPieChart
              data={teacherAttendanceChart}
              label="Teacher Attendance"
              detail={`${data.today_teacher_attendance.present} Teachers are present out of ${data.today_teacher_attendance.total_marked} Teachers`}
            />
          </div>
        </div>
      </section>
      <div className="grid gap-4 grid-cols-[2fr_1fr]">
        <section className="card p-5">
          <h3 className="text-sm font-bold">Monthly Collection</h3>
          {data.monthly_collection_series.length === 0 ? (
            <EmptyState title="No collection data" description="Payments will appear here." />
          ) : (
            <div className="mt-4 h-100 bg-primary-light rounded-sm p-2" role="img" aria-label="Line chart of monthly fee collection">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={data.monthly_collection_series.map((point: Schemas["MonthlyCollectionPoint"]) => ({
                    month: formatCollectionMonth(point.period),
                    period: point.period,
                    amount: moneyToCents(point.total_collected),
                  }))}
                  margin={{ top: 8, right: 12, bottom: 4, left: 12 }}
                >
                  <CartesianGrid stroke="var(--chart-grid)" strokeDasharray="3 3" />
                  <XAxis
                    dataKey="month"
                    tick={chartTick}
                    tickLine={false}
                    axisLine={false}
                    label={{
                      value: "Month",
                      position: "insideBottom",
                      offset: -2,
                      fill: "var(--chart-axis)",
                      fontSize: 11,
                    }}
                    height={42}
                  />
                  <YAxis
                    tick={chartTick}
                    tickLine={false}
                    axisLine={false}
                    tickFormatter={(value: number) => formatMoney(String(Math.round(value / 100)))}
                  />
                  <Tooltip
                    labelFormatter={(_, payload) =>
                      payload[0]?.payload?.period ?? ""
                    }
                    formatter={(value) => formatCents(Number(value))}
                    contentStyle={{
                      backgroundColor: "var(--chart-tooltip-bg)",
                      borderColor: "var(--chart-tooltip-border)",
                      color: "var(--chart-tooltip-text)",
                      borderRadius: "0.5rem",
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="amount"
                    name="Collected"
                    stroke="var(--chart-primary)"
                    strokeWidth={3}
                    dot={{ r: 3 }}
                    activeDot={{ r: 5 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>
        <section className="card p-5">
          <h3 className="text-sm font-bold">Students by Class</h3>
          {data.students_by_class.length === 0 ? (
            <EmptyState title="No class distribution" />
          ) : (
            <div className="mt-4 h-100 bg-primary-light rounded-sm p-2" role="img" aria-label="Horizontal bar chart of students by class">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={data.students_by_class}
                  layout="vertical"
                  margin={{ top: 0, right: 0, bottom: 0, left: 0 }}
                >
                  <CartesianGrid
                    stroke="var(--chart-grid)"
                    strokeDasharray="3 3"
                    horizontal={false}
                  />

                  <XAxis
                    type="number"
                    tick={chartTick}
                    tickLine={false}
                    axisLine={false}
                    allowDecimals={false}
                  />

                  <YAxis
                    type="category"
                    dataKey="class_name"
                    orientation="left"
                    tick={{
                      ...chartTick,
                      textAnchor: "start",
                      fontSize: 12,
                    }}
                    tickLine={false}
                    axisLine={false}
                    tickMargin={50}
                    mirror={false}
                  />

                  <Tooltip
                    formatter={(value) => [
                      Number(value).toLocaleString(),
                      "Students",
                    ]}
                    contentStyle={{
                      backgroundColor: "var(--chart-tooltip-bg)",
                      borderColor: "var(--chart-tooltip-border)",
                      color: "var(--chart-tooltip-text)",
                      borderRadius: "0.5rem",
                    }}
                  />

                  <Bar
                    dataKey="student_count"
                    name="Students"
                    fill="var(--chart-primary)"
                    radius={[0, 4, 4, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </section>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <section className="card p-5">
          <h3 className="mb-4 text-sm font-bold">Recent Admissions</h3>
          <DataTable
            columns={admissionColumns}
            data={data.recent_admissions}
            rowKey={(row) => row.student_id}
            empty={<EmptyState title="No recent admissions" />}
            search={{
              label: "Search recent admissions",
              placeholder: "Student or admission no.",
              getSearchText: (row) => `${row.admission_no} ${row.full_name} ${row.class_name ?? ""}`,
            }}
            pageSize={5}
          />
        </section>
        <section className="card p-5">
          <h3 className="mb-4 text-sm font-bold">Recent Payments</h3>
          <DataTable
            columns={paymentColumns}
            data={data.recent_payments}
            rowKey={(row) => row.payment_id}
            empty={<EmptyState title="No recent payments" />}
            search={{
              label: "Search recent payments",
              placeholder: "Student, receipt, or invoice",
              getSearchText: (row) => `${row.receipt_no} ${row.invoice_no} ${row.student_name}`,
            }}
            pageSize={5}
          />
        </section>
      </div>
    </div>
  );
}

function moneyToCents(value: string) {
  const [whole = "0", fraction = ""] = value.split(".");
  const negative = whole.startsWith("-");
  const absoluteWhole = negative ? whole.slice(1) : whole;
  const cents = Number(absoluteWhole) * 100 + Number((fraction + "00").slice(0, 2));
  return negative ? -cents : cents;
}

function formatCents(value: number) {
  const absoluteValue = Math.abs(Math.round(value));
  const whole = Math.floor(absoluteValue / 100);
  const fraction = String(absoluteValue % 100).padStart(2, "0");
  return formatMoney(`${value < 0 ? "-" : ""}${whole}.${fraction}`);
}
