import type { ReactNode } from "react";
import { EmptyState } from "../../components/EmptyState";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { MoneyText } from "../../components/MoneyText";
import { formatDate, formatDateTime } from "../../lib/format";
import type { Schemas } from "../../lib/api";
import { useDashboardQuery } from "./api";
import { DotIcon } from "lucide-react";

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

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="font-bold">Dashboard</h1>
        <p className="flex items-center text-xs font-semibold uppercase tracking-wide bg-primary text-text-inverse pl-1 pr-3 py-1 rounded-2xl shadow-md">
          <DotIcon />{data.current_academic_year?.year_name ?? "No current year"}
        </p>
      </div>
      <section className="grid grid-cols-3 gap-4">
      <div className="kpi-grid" aria-label="Dashboard summary">
        <MetricCard primary={true} label="Active Students" value={String(data.total_active_students)} />
        <MetricCard label="Active Teachers" value={String(data.total_active_teachers)} />
        <MetricCard
          label="Collected This Month"
          value={<MoneyText value={data.fees_collected_this_month} />}
        />
        <MetricCard
          label="Outstanding"
          value={<MoneyText value={data.outstanding_invoices_total} />}
          detail={`${data.outstanding_invoices_count} invoice(s)`}
        />
      </div>
      <div className="col-span-2 flex flex-col gap-2">
        <MetricCard
          label="Collected Today"
          value={<MoneyText value={data.fees_collected_today} />}
        />
        <MetricCard
          label="Student Attendance Today"
          value={`${data.today_student_attendance.present}/${data.today_student_attendance.total_marked}`}
          detail="present / marked"
        />
        <MetricCard
          label="Teacher Attendance Today"
          value={`${data.today_teacher_attendance.present}/${data.today_teacher_attendance.total_marked}`}
          detail="present / marked"
        />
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
              <div key={item.class_id} className="flex items-center justify-between text-sm">
                <span className="text-text-secondary">{item.class_name}</span>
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
}: {
  label: string;
  value: ReactNode;
  detail?: string;
  primary?: Boolean
}) {
  return (
    <div className={`kpi-card ${primary ? `kpi-card-primary` : ``}`}>
      <p className="kpi-label">{label}</p>
      <div className="kpi-val">{value}</div>
      {detail && <p className="kpi-detail">{detail}</p>}
    </div>
  );
}
