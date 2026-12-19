import { useEffect, useState } from "react";
import { Pencil, Plus, Search, X } from "lucide-react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { MoneyInput } from "../../components/MoneyInput";
import { StatusBadge } from "../../components/StatusBadge";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { useToast } from "../../components/ToastProvider";
import {
  ErrorState,
  FormField,
  FormSection,
  inputClass,
  LoadingState,
  PageHeading,
  Pagination,
} from "../../components/CrudUI";
import { getFriendlyErrorMessage } from "../../lib/errors";
import { formatDate, formatMoney, todayIsoDate } from "../../lib/format";
import type { Schemas } from "../../lib/api";
import {
  useCreateTeacherMutation,
  useTeacherAttendanceHistoryQuery,
  useTeachersQuery,
  useUpdateTeacherMutation,
  useUpdateTeacherStatusMutation,
  useTeacherQuery,
} from "./api";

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
    { key: "edit", header: "Actions", align: "right", render: (row) => <button type="button" className="btn border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-700 hover:bg-amber-100" onClick={() => { setEditingId(row.id); setShowForm(false); }}><Pencil className="h-3.5 w-3.5" />Edit</button> },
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
  const [fields, setFields] = useState({ full_name: "", phone: "", email: "", address: "", salary: "0.00", joining_date: todayIsoDate() });
  const [discardOpen, setDiscardOpen] = useState(false);
  const set = (key: keyof typeof fields, value: string) => setFields((current) => ({ ...current, [key]: value }));
  return (
    <>
    <form onSubmit={(event) => {
      event.preventDefault();
      void onSubmit({ full_name: fields.full_name.trim(), phone: fields.phone || null, email: fields.email || null, address: fields.address || null, salary: fields.salary, joining_date: fields.joining_date || null });
    }}>
      <FormSection
        title="Add teacher"
        description="Teacher number is assigned automatically."
        actions={<button type="button" className="btn btn-ghost p-2" onClick={() => setDiscardOpen(true)} aria-label="Close form"><X className="h-4 w-4" /></button>}
      >
        <div className="grid grid-cols-3 gap-3">
          <FormField label="Full name" required><input className={inputClass} required maxLength={150} pattern=".*\S.*" title="Enter at least one non-space character." value={fields.full_name} onChange={(e) => set("full_name", e.target.value)} /></FormField>
          <FormField label="Phone"><input className={inputClass} type="tel" inputMode="tel" maxLength={30} value={fields.phone} onChange={(e) => set("phone", e.target.value)} /></FormField>
          <FormField label="Email"><input className={inputClass} type="email" maxLength={150} value={fields.email} onChange={(e) => set("email", e.target.value)} /></FormField>
          <FormField label="Salary (Rs.)" required><MoneyInput required value={fields.salary} onChange={(val) => set("salary", val)} /></FormField>
          <FormField label="Joining date"><input className={inputClass} type="date" value={fields.joining_date} onChange={(e) => set("joining_date", e.target.value)} /></FormField>
          <FormField label="Address"><input className={inputClass} value={fields.address} onChange={(e) => set("address", e.target.value)} /></FormField>
        </div>
        <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={() => setDiscardOpen(true)}>Cancel</button><button type="submit" className="btn btn-primary px-4 py-2 text-sm" disabled={pending}>{pending ? "Saving..." : "Save teacher"}</button></div>
      </FormSection>
    </form>
    <ConfirmDialog open={discardOpen} title="Discard teacher form?" description="Unsaved teacher form values will be discarded." confirmLabel="Discard form" cancelLabel="Keep editing" danger onCancel={() => setDiscardOpen(false)} onConfirm={() => { setDiscardOpen(false); onCancel(); }} />
    </>
  );
}

function TeacherEditor({ id, onClose, onSaved }: { id: number; onClose: () => void; onSaved: () => void }) {
  const teacher = useTeacherQuery(id);
  const attendanceHistory = useTeacherAttendanceHistoryQuery(id);
  const update = useUpdateTeacherMutation(id);
  const updateStatus = useUpdateTeacherStatusMutation(id);
  const toast = useToast();
  const [fields, setFields] = useState({ full_name: "", phone: "", email: "", address: "", salary: "", joining_date: "", status: "active" as Schemas["TeacherRead"]["status"] });
  const [discardOpen, setDiscardOpen] = useState(false);
  useEffect(() => {
    if (!teacher.data) return;
    setFields({ full_name: teacher.data.full_name, phone: teacher.data.phone ?? "", email: teacher.data.email ?? "", address: teacher.data.address ?? "", salary: teacher.data.salary, joining_date: teacher.data.joining_date ?? "", status: teacher.data.status });
  }, [teacher.data]);
  if (teacher.isLoading) return <LoadingState label="Loading teacher details..." />;
  if (teacher.isError || !teacher.data) return <ErrorState label="Unable to load teacher details. Close the editor and try again." />;
  const set = (key: keyof typeof fields, value: string) => setFields((current) => ({ ...current, [key]: value }));
  return (
    <>
    <div className="space-y-4">
      <form onSubmit={async (event) => {
        event.preventDefault();
        try {
          await update.mutateAsync({ full_name: fields.full_name.trim(), phone: fields.phone || null, email: fields.email || null, address: fields.address || null, salary: fields.salary, joining_date: fields.joining_date || null });
          if (fields.status !== teacher.data.status) await updateStatus.mutateAsync({ status: fields.status });
          onSaved();
        } catch (error) {
          toast.pushToast("error", getFriendlyErrorMessage(error));
        }
      }}>
        <FormSection
          title={`Edit ${teacher.data.teacher_no}`}
          description="Employment status changes are recorded by the backend."
          actions={<button type="button" className="btn btn-ghost p-2" onClick={() => setDiscardOpen(true)} aria-label="Close editor"><X className="h-4 w-4" /></button>}
        >
          <div className="grid grid-cols-3 gap-3">
            <FormField label="Full name" required><input className={inputClass} required value={fields.full_name} onChange={(e) => set("full_name", e.target.value)} /></FormField>
            <FormField label="Phone"><input className={inputClass} value={fields.phone} onChange={(e) => set("phone", e.target.value)} /></FormField>
            <FormField label="Email"><input className={inputClass} type="email" value={fields.email} onChange={(e) => set("email", e.target.value)} /></FormField>
            <FormField label="Salary (Rs.)" required><MoneyInput required value={fields.salary} onChange={(val) => set("salary", val)} /></FormField>
            <FormField label="Joining date"><input className={inputClass} type="date" value={fields.joining_date} onChange={(e) => set("joining_date", e.target.value)} /></FormField>
            <FormField label="Employment status"><select className={inputClass} value={fields.status} onChange={(e) => set("status", e.target.value)}><option value="active">Active</option><option value="inactive">Inactive</option><option value="resigned">Resigned</option></select></FormField>
            <FormField label="Address" className="col-span-3"><textarea className={`${inputClass} h-20 py-2`} value={fields.address} onChange={(e) => set("address", e.target.value)} /></FormField>
          </div>
          <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={() => setDiscardOpen(true)}>Cancel</button><button type="submit" className="btn btn-primary px-4 py-2 text-sm" disabled={update.isPending || updateStatus.isPending}>{update.isPending || updateStatus.isPending ? "Saving..." : "Save changes"}</button></div>
        </FormSection>
      </form>

      <FormSection title="Recent attendance history" description="Latest attendance records for this teacher.">
        {attendanceHistory.isLoading ? (
          <p className="text-sm text-text-muted">Loading attendance history...</p>
        ) : attendanceHistory.data && attendanceHistory.data.length > 0 ? (
          <div className="table-wrap max-h-60 overflow-y-auto">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Status</th>
                  <th>Remarks</th>
                </tr>
              </thead>
              <tbody>
                {attendanceHistory.data.slice(0, 30).map((item: Schemas["TeacherAttendanceHistoryItem"]) => (
                  <tr key={item.id}>
                    <td>{formatDate(item.attendance_date)}</td>
                    <td><StatusBadge status={item.status} /></td>
                    <td>{item.remarks || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="text-sm text-text-muted">No attendance records found for this teacher yet.</p>
        )}
      </FormSection>
    </div>
    <ConfirmDialog open={discardOpen} title="Discard teacher changes?" description="Unsaved changes to this teacher will be discarded." confirmLabel="Discard changes" cancelLabel="Keep editing" danger onCancel={() => setDiscardOpen(false)} onConfirm={() => { setDiscardOpen(false); onClose(); }} />
    </>
  );
}
