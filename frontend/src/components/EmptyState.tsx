import React from "react";
import { Inbox } from "lucide-react";

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border-color bg-bg-inset px-6 py-12 text-center">
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-bg-muted text-text-muted">
        <Inbox className="h-5 w-5" />
      </div>
      <h4 className="text-sm font-semibold text-text-main">{title}</h4>
      {description && <p className="mt-1 max-w-md text-xs text-text-muted">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
