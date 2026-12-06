import { useState } from "react";
import { Plus } from "lucide-react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/ToastProvider";
import { ErrorState, FormField, inputClass, LoadingState, PageHeading } from "../../components/CrudUI";
import { getFriendlyErrorMessage } from "../../lib/errors";
import { formatDate } from "../../lib/format";
import type { Schemas } from "../../lib/api";
import { useAcademicYearsQuery, useCreateAcademicYearMutation, useSetCurrentYearMutation, useUpdateAcademicYearMutation } from "./api";

type Year = Schemas["AcademicYearRead"];

export function AcademicYearsPage() {
  const years = useAcademicYearsQuery();
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Year | null>(null);
  const toast = useToast();
  const create = useCreateAcademicYearMutation();
  const setCurrent = useSetCurrentYearMutation();
  const update = useUpdateAcademicYearMutation();
  const columns: ColumnDef<Year>[] = [
    { key: "name", header: "Academic year", render: (row) => <span className="font-semibold">{row.year_name}</span> },
    { key: "start", header: "Starts", render: (row) => formatDate(row.start_date) },
    { key: "end", header: "Ends", render: (row) => formatDate(row.end_date) },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.is_current ? "active" : "inactive"} /> },
    { key: "actions", header: "Actions", align: "right", render: (row) => <div className="flex justify-end gap-2">{!row.is_current && <button type="button" className="btn btn-primary px-3 py-1.5 text-xs" disabled={setCurrent.isPending} onClick={() => void makeCurrent(row.id)}>Set current</button>}<button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={() => { setEditing(row); setFormOpen(true); }}>Edit</button></div> },
  ];

  async function makeCurrent(id: number) {
    try {
      const current = await setCurrent.mutateAsync(id);
      toast.pushToast("success", `${current.year_name} is now the current academic year.`);
    } catch (error) {
      toast.pushToast("error", getFriendlyErrorMessage(error));
    }
  }

  if (years.isLoading) return <LoadingState label="Loading academic years..." />;
  if (years.isError || !years.data) return <ErrorState label="Unable to load academic years. Check the backend connection and try again." />;

  return (
    <div className="space-y-5">
      <PageHeading title="Academic years" description="Create school years and select the year used for current enrollments." action={<button type="button" className="btn btn-primary px-4 py-2 text-sm" onClick={() => { setEditing(null); setFormOpen((value) => !value); }}><Plus className="h-4 w-4" />Add academic year</button>} />
      {formOpen && <YearForm key={editing?.id ?? "new-year"} year={editing} pending={create.isPending || update.isPending} onCancel={() => { setFormOpen(false); setEditing(null); }} onSubmit={async (payload) => {
        try {
          if (editing) {
            await update.mutateAsync({ id: editing.id, payload: payload as Schemas["AcademicYearUpdate"] });
            toast.pushToast("success", "Academic year updated.");
          } else {
            const result = await create.mutateAsync(payload as Schemas["AcademicYearCreate"]);
            toast.pushToast("success", `${result.year_name} created.`);
          }
          setFormOpen(false);
          setEditing(null);
        } catch (error) {
          toast.pushToast("error", getFriendlyErrorMessage(error));
        }
      }} />}
      <section className="card p-4 sm:p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2"><h2 className="text-lg font-bold">School years</h2><p className="text-xs text-text-muted">{years.data.filter((year: Schemas["AcademicYearRead"]) => year.is_current).length === 1 ? "One current year" : "No current year set"}</p></div>
        <DataTable columns={columns} data={years.data} rowKey={(row) => row.id} empty={<EmptyState title="No academic years yet" description="Create an academic year to start admissions and enrollment." />} />
      </section>
    </div>
  );
}

function YearForm({ year, pending, onCancel, onSubmit }: {
  year: Year | null;
  pending: boolean;
  onCancel: () => void;
  onSubmit: (payload: Schemas["AcademicYearCreate"] | Schemas["AcademicYearUpdate"]) => Promise<void>;
}) {
  const [name, setName] = useState(year?.year_name ?? "");
  const [startDate, setStartDate] = useState(year?.start_date ?? "");
  const [endDate, setEndDate] = useState(year?.end_date ?? "");
  const [isCurrent, setIsCurrent] = useState(false);
  return (
    <form className="card space-y-4 p-5" onSubmit={(event) => {
      event.preventDefault();
      if (year) void onSubmit({ year_name: name.trim(), start_date: startDate, end_date: endDate });
      else void onSubmit({ year_name: name.trim(), start_date: startDate, end_date: endDate, is_current: isCurrent });
    }}>
      <div className="flex items-center justify-between"><div><h2 className="text-lg font-bold">{year ? "Edit academic year" : "Create academic year"}</h2><p className="text-xs text-text-muted">End date must be after start date. Current year can also be changed from the list.</p></div><button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={onCancel}>Close</button></div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <FormField label="Year name"><input className={inputClass} required minLength={2} maxLength={20} value={name} onChange={(e) => setName(e.target.value)} placeholder="2026–2027" /></FormField>
        <FormField label="Start date"><input className={inputClass} type="date" required value={startDate} onChange={(e) => setStartDate(e.target.value)} /></FormField>
        <FormField label="End date"><input className={inputClass} type="date" required min={startDate || undefined} value={endDate} onChange={(e) => setEndDate(e.target.value)} /></FormField>
        {!year && <label className="checkbox-field self-end pb-2"><input type="checkbox" checked={isCurrent} onChange={(e) => setIsCurrent(e.target.checked)} />Set as current</label>}
      </div>
      <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onCancel}>Cancel</button><button type="submit" className="btn btn-primary px-4 py-2 text-sm" disabled={pending}>{pending ? "Saving..." : year ? "Save changes" : "Create year"}</button></div>
    </form>
  );
}
