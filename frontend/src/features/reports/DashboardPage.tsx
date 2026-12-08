import type { ReactNode } from "react";
import { EmptyState } from "../../components/EmptyState";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { MoneyText } from "../../components/MoneyText";
import { formatDate, formatDateTime } from "../../lib/format";
import type { Schemas } from "../../lib/api";
import { useDashboardQuery } from "./api";
import { BriefcaseBusiness, DotIcon, GraduationCap, User } from "lucide-react";
import PieChartCard from "../../components/PieCharts";
import { AnalyticsPieChart } from "../../components/AnalyticsPieChart";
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

  const student_attendence = [
    {
      name: "Present",
      value: 300,
      fill: "var(--bg-card)"
    },
    {
      name: "Absent",
      value: 50,
      fill: "transparent"
    }
  ]

    const teacher_attendence = [
    {
      name: "Present",
      value: 12,
      fill: "var(--bg-card)"
    },
    {
      name: "Absent",
      value: 2,
      fill: "transparent"
    }
  ]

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
        {/* <MetricCard primary={true}
          label="Active Students"
          value={String(data.total_active_students)}
          detail="Current no. of Students"
          Icon={<GraduationCap />}
        />
        <MetricCard
          label="Active Teachers"
          value={String(data.total_active_teachers)}
          detail="Current no. of Teachers"
          Icon={<BriefcaseBusiness />}
        /> */}
        <MetricCard
          primary
          label="Collected Fee"
          value={<MoneyText value={data.fees_collected_this_month} />}
          detail="Fee Collected this Month"
          Icon={<>Rs.</>}
        />
        {/* <MetricCard
          label="Outstanding Fee"
          value={<MoneyText value={data.outstanding_invoices_total} />}
          detail={`${data.outstanding_invoices_count} invoices`}
        /> */}
      </div>
      <div className="flex flex-col gap-4">
        {/* <MetricCard
          label="Collected Today"
          value={<MoneyText value={data.fees_collected_today} />}
          detail="Amount of the Fee Collected Today"
        /> */}
        <div className="grid grid-cols-2 gap-4 min-h-94">
          <PieChartCard
            // data={student_attendence}
            label="Student Attendance Today"
            present={data.today_teacher_attendance.present}
            totalMarked={data.today_teacher_attendance.total_marked}
            detail="present / marked"
          />
          <PieChartCard
            // data={teacher_attendence}
            label="Teacher Attendance Today"
            present={data.today_teacher_attendance.present}
            totalMarked={data.today_teacher_attendance.total_marked}
            detail="present / marked"
          />
        </div>
      </div>
      </section>
      <div className="grid gap-4 xl:grid-cols-[2fr_1fr]">
        <section className="card p-5">
          <h3 className="text-sm font-bold">Monthly Collection</h3>
          {data.monthly_collection_series.length === 0 ? (
            <EmptyState title="No collection data" description="Payments will appear here." />
          ) : (
            <div className="mt-4 space-y-3">
              {data.monthly_collection_series.map((point: Schemas["MonthlyCollectionPoint"]) => (
                  <div key={point.period} className="grid grid-cols-[90px_1fr_auto] items-center gap-3 text-xs">
                    <span className="text-text-muted">{point.period}</span>
                    <div className="h-2 overflow-hidden rounded-full bg-bg-muted">
                      <div className="h-full w-full rounded-full bg-primary" />
                    </div>
                    <MoneyText value={point.total_collected} className="min-w-28 text-right" />
                  </div>
              ))}
            </div>
          )}
        </section>
        <section className="card p-5">
          <h3 className="text-sm font-bold">Students by Class</h3>
          <div className="mt-4 space-y-3">
            {data.students_by_class.map((item: Schemas["ClassStudentCount"]) => (
              <div key={item.class_id} className="flex items-center justify-between text-sm kpi-card-primary rounded-full px-2 py-1">
                <span className="text-text-inverse">{item.class_name}</span>
                <span className="font-bold">{item.student_count}</span>
              </div>
            ))}
            {data.students_by_class.length === 0 && (
              <EmptyState title="No class distribution" />
            )}
          </div>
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
          />
        </section>
        <section className="card p-5">
          <h3 className="mb-4 text-sm font-bold">Recent Payments</h3>
          <DataTable
            columns={paymentColumns}
            data={data.recent_payments}
            rowKey={(row) => row.payment_id}
            empty={<EmptyState title="No recent payments" />}
          />
        </section>
      </div>
    </div>
  );
}

function MetricCard({
  label,
  value,
  detail,
  primary = false,
  Icon
}: {
  label: string;
  value: ReactNode;
  detail?: string;
  primary?: Boolean;
  Icon?: ReactNode
}) {
  return (
    <div className={`kpi-card ${primary ? `kpi-card-primary` : ``}`}>
      <div className="flex justify-between items-center">
        <p className="kpi-label">{label}</p>
        <div className="kpi-icon">{Icon}</div>
      </div>
      <div className="kpi-val">{value}</div>
      {detail && <p className="kpi-detail">{detail}</p>}
    </div>
  );
}
