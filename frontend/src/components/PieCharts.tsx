export default function PieChartCard({
  label,
  present,
  totalMarked,
  detail,
}: {
  label: string;
  present: number;
  totalMarked: number;
  detail: string;
}) {
  const otherMarked = Math.max(totalMarked - present, 0);
  const presentPercentage =
    totalMarked > 0 ? Math.min(Math.max((present / totalMarked) * 100, 0), 100) : 0;

  return (
    <div className="kpi-card kpi-card-primary">
      <p className="kpi-label">{label}</p>
      <div className="flex flex-1 items-center justify-center py-3">
        <div
          role="img"
          aria-label={`${label}: ${present} present and ${otherMarked} other marked out of ${totalMarked}`}
          className="relative size-40 rounded-full"
          style={{
            background: `conic-gradient(var(--color-success) 0% ${presentPercentage}%, var(--color-bg-muted) ${presentPercentage}% 100%)`,
          }}
        >
          <div className="absolute inset-5 flex flex-col items-center justify-center rounded-full bg-bg-card">
            <span className="text-xl font-bold text-text-main">
              {present}/{totalMarked}
            </span>
            <span className="text-xs text-text-muted">{detail}</span>
          </div>
        </div>
      </div>
      <div className="flex justify-center gap-4 text-xs text-text-secondary">
        <span className="flex items-center gap-1.5">
          <span className="size-2 rounded-full bg-success" aria-hidden="true" />
          Present ({present})
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-2 rounded-full bg-bg-muted" aria-hidden="true" />
          Other marked ({otherMarked})
        </span>
      </div>
    </div>
  );
}