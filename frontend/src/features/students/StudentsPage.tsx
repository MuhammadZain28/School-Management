import { useEffect, useState } from "react";
import { Plus, Search, X } from "lucide-react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/ToastProvider";
import { ErrorState, FormField, inputClass, LoadingState, PageHeading, Pagination } from "../../components/CrudUI";
import { getFriendlyErrorMessage } from "../../lib/errors";
import { formatDate } from "../../lib/format";
import { useClassesQuery } from "../academic/api";
import {
  useAdmitStudentMutation,
  useChangeStudentStatusAction,
  useChangeStudentStatusMutation,
  useStudentDetailQuery,
  useStudentsQuery,
  useUpdateStudentMutation,
} from "./api";
import type { Schemas } from "../../lib/api";

const pageSize = 25;

export function StudentsPage() {
  const [query, setQuery] = useState("");
  const [classId, setClassId] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [showAdmission, setShowAdmission] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const students = useStudentsQuery(query, classId ? Number(classId) : null, status, page);
  const classes = useClassesQuery();
  const toast = useToast();
  const admit = useAdmitStudentMutation();
  const changeStatus = useChangeStudentStatusAction();

  const columns: ColumnDef<Schemas["StudentListItem"]>[] = [
    { key: "admission", header: "Admission no.", render: (row) => <span className="font-semibold">{row.admission_no}</span> },
    { key: "name", header: "Student", render: (row) => <><span className="font-semibold">{row.full_name}</span><span className="block text-xs text-text-muted">Father: {row.father_name}</span></> },
    { key: "class", header: "Class / year", render: (row) => row.current_class_name ? `${row.current_class_name} · ${row.current_year_name ?? "—"}` : "—" },
    { key: "contact", header: "Contact", render: (row) => row.contact_number ?? "—" },
    { key: "admitted", header: "Admission date", render: (row) => formatDate(row.admission_date) },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.status} /> },
    { key: "actions", header: "Actions", align: "right", render: (row) => <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={() => { setEditingId(row.id); setShowAdmission(false); }}>Edit</button>{row.status === "active" && <button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={() => void updateStatus(row.id, "left")}>Mark left</button>}</div> },
  ];

  async function updateStatus(studentId: number, next: "left") {
    try {
      await changeStatus.mutateAsync({ id: studentId, payload: { status: next } });
      toast.pushToast("success", "Student status updated.");
    } catch (error) {
      toast.pushToast("error", getFriendlyErrorMessage(error));
    }
  }

  if (students.isLoading || classes.isLoading) return <LoadingState label="Loading student records..." />;
  if (students.isError || classes.isError || !students.data || !classes.data) return <ErrorState label="Unable to load student records. Check the backend connection and try again." />;

  return (
    <div className="space-y-5">
      <PageHeading
        title="Students"
        description="Manage admissions, student records, and enrollment status."
        action={<button type="button" className="btn btn-primary px-4 py-2 text-sm" onClick={() => { setShowAdmission((value) => !value); setEditingId(null); }}><Plus className="h-4 w-4" />New admission</button>}
      />

      {showAdmission && <AdmissionForm
        classOptions={classes.data}
        pending={admit.isPending}
        onCancel={() => setShowAdmission(false)}
        onSubmit={async (payload) => {
          try {
            const result = await admit.mutateAsync(payload);
            toast.pushToast("success", `Admission saved for ${result.student.full_name} (${result.student.admission_no}).`);
            setShowAdmission(false);
          } catch (error) {
            toast.pushToast("error", getFriendlyErrorMessage(error));
          }
        }}
      />}

      {editingId !== null && <StudentEditor
        id={editingId}
        classOptions={classes.data}
        onClose={() => setEditingId(null)}
        onSaved={() => {
          setEditingId(null);
          toast.pushToast("success", "Student record updated.");
        }}
      />}

      <section className="card p-4 sm:p-5">
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <FormField label="Search student" className="min-w-52 flex-1">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted" />
              <input className={`${inputClass} pl-9`} value={query} onChange={(event) => { setQuery(event.target.value); setPage(1); }} placeholder="Name, father, contact, admission no." />
            </div>
          </FormField>
          <FormField label="Class">
            <select className={`${inputClass} min-w-36`} value={classId} onChange={(event) => { setClassId(event.target.value); setPage(1); }}>
              <option value="">All classes</option>
              {classes.data.map((item: Schemas["SchoolClassRead"]) => <option key={item.id} value={item.id}>{item.class_name}</option>)}
            </select>
          </FormField>
          <FormField label="Status">
            <select className={`${inputClass} min-w-36`} value={status} onChange={(event) => { setStatus(event.target.value); setPage(1); }}>
              <option value="">All statuses</option><option value="active">Active</option><option value="left">Left</option><option value="graduated">Graduated</option>
            </select>
          </FormField>
        </div>
        <DataTable columns={columns} data={students.data.items} rowKey={(row) => row.id} empty={<EmptyState title="No students found" description="Try changing the filters or add a new admission." />} />
        <Pagination page={page} pageSize={pageSize} total={students.data.total} onChange={setPage} />
      </section>
    </div>
  );
}

function AdmissionForm({
  classOptions,
  pending,
  onCancel,
  onSubmit,
}: {
  classOptions: Schemas["SchoolClassRead"][];
  pending: boolean;
  onCancel: () => void;
  onSubmit: (payload: Schemas["AdmissionCreateRequest"]) => Promise<void>;
}) {
  const [values, setValues] = useState({
    full_name: "", father_name: "", contact_number: "", address: "",
    date_of_birth: "", gender: "", admission_date: new Date().toISOString().slice(0, 10),
    class_id: "", monthly_fee: "0.00", admission_fee: "0.00", generate_admission_invoice: true,
  });
  const set = (key: keyof typeof values, value: string | boolean) => setValues((current) => ({ ...current, [key]: value }));
  return (
    <form className="card space-y-4 p-5" onSubmit={(event) => {
      event.preventDefault();
      void onSubmit({
        full_name: values.full_name.trim(), father_name: values.father_name.trim(),
        contact_number: values.contact_number || null, address: values.address || null,
        date_of_birth: values.date_of_birth || null,
        gender: values.gender ? values.gender as "male" | "female" | "other" : null,
        admission_date: values.admission_date, class_id: Number(values.class_id),
        monthly_fee: values.monthly_fee, admission_fee: values.admission_fee,
        generate_admission_invoice: values.generate_admission_invoice,
      });
    }}>
      <div className="flex items-center justify-between"><div><h2 className="text-lg font-bold">New admission</h2><p className="text-xs text-text-muted">Student and initial enrollment are saved together.</p></div><button type="button" className="btn btn-ghost p-2" onClick={onCancel} aria-label="Close admission form"><X className="h-4 w-4" /></button></div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <FormField label="Student full name"><input className={inputClass} required maxLength={150} value={values.full_name} onChange={(e) => set("full_name", e.target.value)} /></FormField>
        <FormField label="Father's name"><input className={inputClass} required maxLength={150} value={values.father_name} onChange={(e) => set("father_name", e.target.value)} /></FormField>
        <FormField label="Contact number"><input className={inputClass} value={values.contact_number} onChange={(e) => set("contact_number", e.target.value)} /></FormField>
        <FormField label="Date of birth"><input className={inputClass} type="date" value={values.date_of_birth} onChange={(e) => set("date_of_birth", e.target.value)} /></FormField>
        <FormField label="Gender"><select className={inputClass} value={values.gender} onChange={(e) => set("gender", e.target.value)}><option value="">Not specified</option><option value="male">Male</option><option value="female">Female</option><option value="other">Other</option></select></FormField>
        <FormField label="Admission date"><input className={inputClass} type="date" required value={values.admission_date} onChange={(e) => set("admission_date", e.target.value)} /></FormField>
        <FormField label="Class"><select className={inputClass} required value={values.class_id} onChange={(e) => set("class_id", e.target.value)}><option value="">Select a class</option>{classOptions.map((item) => <option key={item.id} value={item.id}>{item.class_name}</option>)}</select></FormField>
        <FormField label="Monthly fee"><input className={inputClass} required inputMode="decimal" pattern="^\d+(\.\d{1,2})?$" value={values.monthly_fee} onChange={(e) => set("monthly_fee", e.target.value)} /></FormField>
        <FormField label="Admission fee"><input className={inputClass} required inputMode="decimal" pattern="^\d+(\.\d{1,2})?$" value={values.admission_fee} onChange={(e) => set("admission_fee", e.target.value)} /></FormField>
        <FormField label="Address" className="sm:col-span-2 lg:col-span-3"><textarea className={`${inputClass} h-20 py-2`} value={values.address} onChange={(e) => set("address", e.target.value)} /></FormField>
      </div>
      <label className="checkbox-field"><input type="checkbox" checked={values.generate_admission_invoice} onChange={(e) => set("generate_admission_invoice", e.target.checked)} />Create admission-fee invoice now</label>
      <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onCancel}>Cancel</button><button type="submit" className="btn btn-primary px-4 py-2 text-sm" disabled={pending}>{pending ? "Saving..." : "Save admission"}</button></div>
    </form>
  );
}

function StudentEditor({
  id,
  classOptions,
  onClose,
  onSaved,
}: {
  id: number;
  classOptions: Schemas["SchoolClassRead"][];
  onClose: () => void;
  onSaved: () => void;
}) {
  const detail = useStudentDetailQuery(id);
  const update = useUpdateStudentMutation(id);
  const statusMutation = useChangeStudentStatusMutation(id);
  const toast = useToast();
  const [status, setStatus] = useState<Schemas["StudentStatusChangeRequest"]["status"]>("active");
  const [classId, setClassId] = useState("");
  const [monthlyFee, setMonthlyFee] = useState("");
  const [fields, setFields] = useState({ full_name: "", father_name: "", contact_number: "", address: "", date_of_birth: "", gender: "" });

  useEffect(() => {
    if (!detail.data) return;
    const student = detail.data;
    setFields({ full_name: student.full_name, father_name: student.father_name, contact_number: student.contact_number ?? "", address: student.address ?? "", date_of_birth: student.date_of_birth ?? "", gender: student.gender ?? "" });
    setStatus(student.status);
    setClassId(String(student.current_enrollment?.class_id ?? ""));
    setMonthlyFee(student.current_enrollment?.monthly_fee ?? "");
  }, [detail.data]);
  if (detail.isLoading) return <LoadingState label="Loading student details..." />;
  if (detail.isError || !detail.data) return <ErrorState label="Unable to load this student. Close the editor and try again." />;
  const student = detail.data;
  const set = (key: keyof typeof fields, value: string) => setFields((current) => ({ ...current, [key]: value }));
  return (
    <form className="card space-y-4 p-5" onSubmit={async (event) => {
      event.preventDefault();
      try {
        await update.mutateAsync({
          full_name: fields.full_name.trim(), father_name: fields.father_name.trim(),
          contact_number: fields.contact_number || null, address: fields.address,
          date_of_birth: fields.date_of_birth || null,
          gender: fields.gender ? fields.gender as "male" | "female" | "other" : null,
        });
        if (status !== student.status) {
          await statusMutation.mutateAsync({ status, class_id: classId ? Number(classId) : undefined, monthly_fee: monthlyFee || undefined });
        }
        onSaved();
      } catch (error) {
        toast.pushToast("error", getFriendlyErrorMessage(error));
      }
    }}>
      <div className="flex items-center justify-between"><div><h2 className="text-lg font-bold">Edit {student.admission_no}</h2><p className="text-xs text-text-muted">Update contact details and permitted status.</p></div><button type="button" className="btn btn-ghost p-2" onClick={onClose} aria-label="Close editor"><X className="h-4 w-4" /></button></div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <FormField label="Student full name"><input className={inputClass} required value={fields.full_name} onChange={(e) => set("full_name", e.target.value)} /></FormField>
        <FormField label="Father's name"><input className={inputClass} required value={fields.father_name} onChange={(e) => set("father_name", e.target.value)} /></FormField>
        <FormField label="Contact number"><input className={inputClass} value={fields.contact_number} onChange={(e) => set("contact_number", e.target.value)} /></FormField>
        <FormField label="Date of birth"><input className={inputClass} type="date" value={fields.date_of_birth} onChange={(e) => set("date_of_birth", e.target.value)} /></FormField>
        <FormField label="Gender"><select className={inputClass} value={fields.gender} onChange={(e) => set("gender", e.target.value)}><option value="">Not specified</option><option value="male">Male</option><option value="female">Female</option><option value="other">Other</option></select></FormField>
        <FormField label="Status"><select className={inputClass} value={status} onChange={(e) => setStatus(e.target.value as typeof status)}>{student.status === "graduated" ? <option value="graduated">Graduated</option> : <><option value="active">Active</option><option value="left">Left</option></>}</select></FormField>
        {status === "active" && student.status === "left" && <><FormField label="Reinstatement class"><select className={inputClass} required value={classId} onChange={(e) => setClassId(e.target.value)}><option value="">Select class</option>{classOptions.map((item) => <option key={item.id} value={item.id}>{item.class_name}</option>)}</select></FormField><FormField label="Monthly fee"><input className={inputClass} inputMode="decimal" value={monthlyFee} onChange={(e) => setMonthlyFee(e.target.value)} /></FormField></>}
        <FormField label="Address" className="sm:col-span-2 lg:col-span-3"><textarea className={`${inputClass} h-20 py-2`} value={fields.address} onChange={(e) => set("address", e.target.value)} /></FormField>
      </div>
      <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onClose}>Cancel</button><button type="submit" className="btn btn-primary px-4 py-2 text-sm" disabled={update.isPending || statusMutation.isPending}>{update.isPending || statusMutation.isPending ? "Saving..." : "Save changes"}</button></div>
    </form>
  );
}
