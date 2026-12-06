import { useEffect, useState } from "react";
import { Plus, Search, X } from "lucide-react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/ToastProvider";
import { ErrorState, FormField, inputClass, LoadingState, PageHeading, Pagination } from "../../components/CrudUI";
import { getFriendlyErrorMessage } from "../../lib/errors";
import { formatDate, formatMoney } from "../../lib/format";
import type { Schemas } from "../../lib/api";
import { useCreateTeacherMutation, useTeachersQuery, useUpdateTeacherMutation, useUpdateTeacherStatusMutation, useTeacherQuery } from "./api";

const pageSize = 25;

export function TeachersPage() {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const teachers = useTeachersQuery(query, status, page);
  const create = useCreateTeacherMutation();
  const toast = useToast();
  const columns: ColumnDef<Schemas["TeacherRead"]>[] = [
    { key: "no", header: "Teacher no.", render: (row) => <span className="font-semibold">{row.teacher_no}</span> },
    { key: "name", header: "Teacher", render: (row) => <><span className="font-semibold">{row.full_name}</span><span className="block text-xs text-text-muted">{row.email ?? "No email"}</span></> },
    { key: "phone", header: "Phone", render: (row) => row.phone ?? "—" },
    { key: "salary", header: "Salary", align: "right", render: (row) => formatMoney(row.salary) },
    { key: "joined", header: "Joining date", render: (row) => formatDate(row.joining_date) },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.status} /> },
    { key: "edit", header: "Actions", align: "right", render: (row) => <button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={() => { setEditingId(row.id); setShowForm(false); }}>Edit</button> },
  ];

  if (teachers.isLoading) return <LoadingState label="Loading teacher records..." />;
  if (teachers.isError || !teachers.data) return <ErrorState label="Unable to load teacher records. Check the backend connection and try again." />;

  return (
    <div className="space-y-5">
      <PageHeading title="Teachers" description="Maintain teacher contact, employment, and attendance records." action={<button type="button" className="btn btn-primary px-4 py-2 text-sm" onClick={() => { setShowForm((value) => !value); setEditingId(null); }}><Plus className="h-4 w-4" />Add teacher</button>} />
      {showForm && <TeacherForm pending={create.isPending} onCancel={() => setShowForm(false)} onSubmit={async (payload) => {
        try {
          const result = await create.mutateAsync(payload);
          toast.pushToast("success", `Teacher ${result.teacher_no} added.`);
          setShowForm(false);
        } catch (error) {
          toast.pushToast("error", getFriendlyErrorMessage(error));
        }
      }} />}
      {editingId !== null && <TeacherEditor id={editingId} onClose={() => setEditingId(null)} onSaved={() => { setEditingId(null); toast.pushToast("success", "Teacher record updated."); }} />}
      <section className="card p-4 sm:p-5">
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <FormField label="Search teachers" className="min-w-52 flex-1"><div className="relative"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted" /><input className={`${inputClass} pl-9`} value={query} onChange={(e) => { setQuery(e.target.value); setPage(1); }} placeholder="Name, phone, or email" /></div></FormField>
          <FormField label="Status"><select className={`${inputClass} min-w-36`} value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}><option value="">All statuses</option><option value="active">Active</option><option value="inactive">Inactive</option><option value="resigned">Resigned</option></select></FormField>
        </div>
        <DataTable columns={columns} data={teachers.data.items} rowKey={(row) => row.id} empty={<EmptyState title="No teachers found" description="Add a teacher or adjust your search." />} />
        <Pagination page={page} pageSize={pageSize} total={teachers.data.total} onChange={setPage} />
      </section>
    </div>
  );
}

function TeacherForm({
  pending,
  onCancel,
  onSubmit,
}: {
  pending: boolean;
  onCancel: () => void;
  onSubmit: (payload: Schemas["TeacherCreate"]) => Promise<void>;
}) {
  const [fields, setFields] = useState({ full_name: "", phone: "", email: "", address: "", salary: "0.00", joining_date: "" });
  const set = (key: keyof typeof fields, value: string) => setFields((current) => ({ ...current, [key]: value }));
  return (
    <form className="card space-y-4 p-5" onSubmit={(event) => {
      event.preventDefault();
      void onSubmit({ full_name: fields.full_name.trim(), phone: fields.phone || null, email: fields.email || null, address: fields.address || null, salary: fields.salary, joining_date: fields.joining_date || null });
    }}>
      <div className="flex items-center justify-between"><div><h2 className="text-lg font-bold">Add teacher</h2><p className="text-xs text-text-muted">Teacher number is assigned automatically.</p></div><button type="button" className="btn btn-ghost p-2" onClick={onCancel} aria-label="Close form"><X className="h-4 w-4" /></button></div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <FormField label="Full name"><input className={inputClass} required maxLength={150} value={fields.full_name} onChange={(e) => set("full_name", e.target.value)} /></FormField>
        <FormField label="Phone"><input className={inputClass} value={fields.phone} onChange={(e) => set("phone", e.target.value)} /></FormField>
        <FormField label="Email"><input className={inputClass} type="email" value={fields.email} onChange={(e) => set("email", e.target.value)} /></FormField>
        <FormField label="Salary (Rs.)"><input className={inputClass} required inputMode="decimal" value={fields.salary} onChange={(e) => set("salary", e.target.value)} /></FormField>
        <FormField label="Joining date"><input className={inputClass} type="date" value={fields.joining_date} onChange={(e) => set("joining_date", e.target.value)} /></FormField>
        <FormField label="Address"><input className={inputClass} value={fields.address} onChange={(e) => set("address", e.target.value)} /></FormField>
      </div>
      <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onCancel}>Cancel</button><button type="submit" className="btn btn-primary px-4 py-2 text-sm" disabled={pending}>{pending ? "Saving..." : "Save teacher"}</button></div>
    </form>
  );
}

function TeacherEditor({ id, onClose, onSaved }: { id: number; onClose: () => void; onSaved: () => void }) {
  const teacher = useTeacherQuery(id);
  const update = useUpdateTeacherMutation(id);
  const updateStatus = useUpdateTeacherStatusMutation(id);
  const toast = useToast();
  const [fields, setFields] = useState({ full_name: "", phone: "", email: "", address: "", salary: "", joining_date: "", status: "active" as Schemas["TeacherRead"]["status"] });
  useEffect(() => {
    if (!teacher.data) return;
    setFields({ full_name: teacher.data.full_name, phone: teacher.data.phone ?? "", email: teacher.data.email ?? "", address: teacher.data.address ?? "", salary: teacher.data.salary, joining_date: teacher.data.joining_date ?? "", status: teacher.data.status });
  }, [teacher.data]);
  if (teacher.isLoading) return <LoadingState label="Loading teacher details..." />;
  if (teacher.isError || !teacher.data) return <ErrorState label="Unable to load teacher details. Close the editor and try again." />;
  const set = (key: keyof typeof fields, value: string) => setFields((current) => ({ ...current, [key]: value }));
  return (
    <form className="card space-y-4 p-5" onSubmit={async (event) => {
      event.preventDefault();
      try {
        await update.mutateAsync({ full_name: fields.full_name.trim(), phone: fields.phone || null, email: fields.email || null, address: fields.address || null, salary: fields.salary, joining_date: fields.joining_date || null });
        if (fields.status !== teacher.data.status) await updateStatus.mutateAsync({ status: fields.status });
        onSaved();
      } catch (error) {
        toast.pushToast("error", getFriendlyErrorMessage(error));
      }
    }}>
      <div className="flex items-center justify-between"><div><h2 className="text-lg font-bold">Edit {teacher.data.teacher_no}</h2><p className="text-xs text-text-muted">Employment status changes are recorded by the backend.</p></div><button type="button" className="btn btn-ghost p-2" onClick={onClose} aria-label="Close editor"><X className="h-4 w-4" /></button></div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <FormField label="Full name"><input className={inputClass} required value={fields.full_name} onChange={(e) => set("full_name", e.target.value)} /></FormField>
        <FormField label="Phone"><input className={inputClass} value={fields.phone} onChange={(e) => set("phone", e.target.value)} /></FormField>
        <FormField label="Email"><input className={inputClass} type="email" value={fields.email} onChange={(e) => set("email", e.target.value)} /></FormField>
        <FormField label="Salary (Rs.)"><input className={inputClass} required inputMode="decimal" value={fields.salary} onChange={(e) => set("salary", e.target.value)} /></FormField>
        <FormField label="Joining date"><input className={inputClass} type="date" value={fields.joining_date} onChange={(e) => set("joining_date", e.target.value)} /></FormField>
        <FormField label="Employment status"><select className={inputClass} value={fields.status} onChange={(e) => set("status", e.target.value)}><option value="active">Active</option><option value="inactive">Inactive</option><option value="resigned">Resigned</option></select></FormField>
        <FormField label="Address" className="sm:col-span-2 lg:col-span-3"><textarea className={`${inputClass} h-20 py-2`} value={fields.address} onChange={(e) => set("address", e.target.value)} /></FormField>
      </div>
      <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onClose}>Cancel</button><button type="submit" className="btn btn-primary px-4 py-2 text-sm" disabled={update.isPending || updateStatus.isPending}>{update.isPending || updateStatus.isPending ? "Saving..." : "Save changes"}</button></div>
    </form>
  );
}
