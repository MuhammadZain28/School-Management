const STATUS_CLASS: Record<string, string> = {
  active: "badge-success",
  paid: "badge-success",
  present: "badge-success",
  issued: "badge-info",
  promoted: "badge-info",
  completed: "badge-info",
  late: "badge-warning",
  draft: "badge-warning",
  leave: "badge-warning",
  inactive: "badge-default",
  graduated: "badge-primary",
  left: "badge-danger",
  resigned: "badge-danger",
  cancelled: "badge-danger",
  absent: "badge-danger",
};

export function StatusBadge({ status }: { status: string }) {
  const cls = STATUS_CLASS[status] ?? "badge-default";
  const label = status.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  return <span className={`badge ${cls}`}>{label}</span>;
}
