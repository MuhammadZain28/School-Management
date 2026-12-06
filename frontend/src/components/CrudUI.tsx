import type { ReactNode } from "react";

export function PageHeading({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-primary">School management</p>
        <h1 className="mb-1 text-2xl font-bold">{title}</h1>
        <p className="text-sm text-text-secondary">{description}</p>
      </div>
      {action}
    </div>
  );
}

export function FormField({
  label,
  children,
  className = "",
}: {
  label: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={`field-wrap ${className}`}>
      <span>{label}</span>
      {children}
    </label>
  );
}

export const inputClass =
  "h-10 w-full rounded-lg border border-border-input bg-bg-card px-3 text-sm text-text-main placeholder:text-text-muted focus:border-border-focus focus:outline-none focus:ring-2 focus:ring-border-focus";

export function LoadingState({ label = "Loading..." }: { label?: string }) {
  return <div className="card p-6 text-sm text-text-muted" role="status">{label}</div>;
}

export function ErrorState({ label = "Unable to load this information." }: { label?: string }) {
  return <div className="card border border-danger-border p-6 text-sm text-danger" role="alert">{label}</div>;
}

export function Pagination({
  page,
  pageSize,
  total,
  onChange,
}: {
  page: number;
  pageSize: number;
  total: number;
  onChange: (page: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="mt-3 flex items-center justify-between text-xs text-text-muted">
      <span>{total ? `${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, total)} of ${total}` : "0 records"}</span>
      <div className="flex gap-2">
        <button className="btn btn-secondary px-3 py-1.5 text-xs" disabled={page <= 1} onClick={() => onChange(page - 1)} type="button">Previous</button>
        <span className="self-center">{page} / {pages}</span>
        <button className="btn btn-secondary px-3 py-1.5 text-xs" disabled={page >= pages} onClick={() => onChange(page + 1)} type="button">Next</button>
      </div>
    </div>
  );
}
