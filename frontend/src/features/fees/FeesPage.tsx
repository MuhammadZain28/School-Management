import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/ToastProvider";
import { ErrorState, FormField, inputClass, LoadingState, PageHeading, Pagination } from "../../components/CrudUI";
import { MoneyText } from "../../components/MoneyText";
import { getFriendlyErrorMessage } from "../../lib/errors";
import { formatDate, formatDateTime, formatMoney, todayIsoDate } from "../../lib/format";
import { apiRequest, type Schemas } from "../../lib/api";
import {
  useCancelInvoiceMutation,
  useCreateFeeTypeMutation,
  useCreateInvoiceDraftMutation,
  useFeeTypesQuery,
  useInvoicesQuery,
  useIssueInvoiceMutation,
  usePayInvoiceMutation,
  usePaymentsQuery,
  useUpdateFeeTypeMutation,
  usePreviewInvoiceMutation,
} from "./api";
import { useClassBookOptionsQuery } from "../books/api";

type Tab = "invoices" | "payments" | "fee-types";
const pageSize = 25;

export function FeesPage() {
  const [tab, setTab] = useState<Tab>("invoices");
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [invoiceFormOpen, setInvoiceFormOpen] = useState(false);
  const [feeFormOpen, setFeeFormOpen] = useState(false);
  const [editingFeeType, setEditingFeeType] = useState<Schemas["FeeTypeRead"] | null>(null);
  const [pendingAction, setPendingAction] = useState<{ type: "issue" | "pay" | "cancel"; id: number; invoiceNo: string } | null>(null);
  const [cancelReason, setCancelReason] = useState("");
  const [paymentMethod, setPaymentMethod] = useState<Schemas["PaymentCreateRequest"]["payment_method"]>("cash");
  const invoices = useInvoicesQuery({ q: query, status, page });
  const payments = usePaymentsQuery(tab === "payments" ? query : "", page);
  const feeTypes = useFeeTypesQuery();
  const createFee = useCreateFeeTypeMutation();
  const updateFee = useUpdateFeeTypeMutation();
  const createDraft = useCreateInvoiceDraftMutation();
  const previewInvoice = usePreviewInvoiceMutation();
  const issueInvoice = useIssueInvoiceMutation();
  const payInvoice = usePayInvoiceMutation();
  const cancelInvoice = useCancelInvoiceMutation();
  const toast = useToast();
  const students = useQuery({
    queryKey: ["invoice-student-options"],
    queryFn: () => apiRequest<Schemas["StudentListResponse"]>("/api/v1/students?page=1&page_size=200&status=active"),
  });

  const invoiceColumns: ColumnDef<Schemas["InvoiceSummaryRead"]>[] = [
    { key: "invoice", header: "Invoice", render: (row) => <><span className="font-semibold">{row.invoice_no}</span><span className="block text-xs text-text-muted">{row.invoice_type}</span></> },
    { key: "student", header: "Student", render: (row) => <><span className="font-semibold">{row.student_name}</span><span className="block text-xs text-text-muted">{row.admission_no} · {row.class_name}</span></> },
    { key: "date", header: "Invoice date", render: (row) => formatDate(row.invoice_date) },
    { key: "total", header: "Total", align: "right", render: (row) => <MoneyText value={row.total_amount} /> },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.status} /> },
    { key: "actions", header: "Actions", align: "right", render: (row) => <div className="flex justify-end gap-2">{row.status === "draft" && <button type="button" className="btn btn-primary px-3 py-1.5 text-xs" onClick={() => setPendingAction({ type: "issue", id: row.id, invoiceNo: row.invoice_no })}>Issue</button>}{row.status === "issued" && <><button type="button" className="btn btn-primary px-3 py-1.5 text-xs" onClick={() => setPendingAction({ type: "pay", id: row.id, invoiceNo: row.invoice_no })}>Collect</button><button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={() => { setCancelReason(""); setPendingAction({ type: "cancel", id: row.id, invoiceNo: row.invoice_no }); }}>Cancel</button></>}</div> },
  ];
  const paymentColumns: ColumnDef<Schemas["PaymentListItemRead"]>[] = [
    { key: "receipt", header: "Receipt", render: (row) => <span className="font-semibold">{row.receipt_no}</span> },
    { key: "student", header: "Student", render: (row) => <><span className="font-semibold">{row.student_name}</span><span className="block text-xs text-text-muted">{row.admission_no} · {row.class_name}</span></> },
    { key: "invoice", header: "Invoice", render: (row) => row.invoice_no },
    { key: "amount", header: "Amount paid", align: "right", render: (row) => <MoneyText value={row.amount_paid} /> },
    { key: "method", header: "Method", render: (row) => row.payment_method.replace("_", " ") },
    { key: "date", header: "Paid", render: (row) => formatDateTime(row.payment_date) },
  ];
  const feeColumns: ColumnDef<Schemas["FeeTypeRead"]>[] = [
    { key: "name", header: "Fee type", render: (row) => <><span className="font-semibold">{row.name}</span><span className="block text-xs text-text-muted">{row.code}</span></> },
    { key: "frequency", header: "Frequency", render: (row) => row.frequency.replace("_", " ") },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.is_active ? "active" : "inactive"} /> },
    { key: "actions", header: "Actions", align: "right", render: (row) => <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={() => { setEditingFeeType(row); setFeeFormOpen(true); }}>Edit</button><button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" disabled={updateFee.isPending} onClick={() => void toggleFeeType(row)}>{row.is_active ? "Deactivate" : "Activate"}</button></div> },
  ];

  async function toggleFeeType(item: Schemas["FeeTypeRead"]) {
    try {
      await updateFee.mutateAsync({ id: item.id, payload: { is_active: !item.is_active } });
      toast.pushToast("success", `Fee type ${item.is_active ? "deactivated" : "activated"}.`);
    } catch (error) {
      toast.pushToast("error", getFriendlyErrorMessage(error));
    }
  }

  async function confirmAction() {
    if (!pendingAction) return;
    try {
      if (pendingAction.type === "issue") {
        await issueInvoice.mutateAsync(pendingAction.id);
        toast.pushToast("success", `Invoice ${pendingAction.invoiceNo} issued.`);
      } else if (pendingAction.type === "pay") {
        await payInvoice.mutateAsync({ invoiceId: pendingAction.id, payload: { payment_method: paymentMethod } });
        toast.pushToast("success", `Payment recorded for ${pendingAction.invoiceNo}.`);
      } else {
        await cancelInvoice.mutateAsync({ id: pendingAction.id, reason: cancelReason.trim() });
        toast.pushToast("success", `Invoice ${pendingAction.invoiceNo} cancelled.`);
      }
      setPendingAction(null);
    } catch (error) {
      toast.pushToast("error", getFriendlyErrorMessage(error));
    }
  }

  const pendingActionMutation = issueInvoice.isPending || payInvoice.isPending || cancelInvoice.isPending;
  const pageError = tab === "invoices" ? invoices.isError : tab === "payments" ? payments.isError : feeTypes.isError;
  const pageLoading = tab === "invoices" ? invoices.isLoading : tab === "payments" ? payments.isLoading : feeTypes.isLoading;
  if (pageLoading) return <LoadingState label="Loading fees and payment records..." />;
  if (pageError || (tab === "invoices" && !invoices.data) || (tab === "payments" && !payments.data) || (tab === "fee-types" && !feeTypes.data)) {
    return <ErrorState label="Unable to load fee records. Check the backend connection and try again." />;
  }

  return (
    <div className="space-y-5">
      <PageHeading title="Fees & invoices" description="Configure fee categories, issue invoices, and record full payments." action={tab === "invoices" ? <button type="button" className="btn btn-primary px-4 py-2 text-sm" onClick={() => setInvoiceFormOpen((value) => !value)}><Plus className="h-4 w-4" />New invoice</button> : tab === "fee-types" ? <button type="button" className="btn btn-primary px-4 py-2 text-sm" onClick={() => { setEditingFeeType(null); setFeeFormOpen((value) => !value); }}><Plus className="h-4 w-4" />New fee type</button> : undefined} />
      <div className="flex flex-wrap gap-2 rounded-lg border border-border-color bg-bg-card p-2" role="tablist" aria-label="Fee sections">
        {([{ id: "invoices", label: "Invoices" }, { id: "payments", label: "Payments" }, { id: "fee-types", label: "Fee types" }] as const).map((item) => <button key={item.id} type="button" role="tab" aria-selected={tab === item.id} className={`rounded-md px-3 py-2 text-xs font-semibold ${tab === item.id ? "bg-primary text-text-inverse" : "text-text-secondary hover:bg-bg-muted"}`} onClick={() => { setTab(item.id); setPage(1); setQuery(""); }}>{item.label}</button>)}
      </div>
      {tab === "invoices" && invoiceFormOpen && <InvoiceForm students={students.data?.items ?? []} loading={students.isLoading} failed={students.isError} previewPending={previewInvoice.isPending} savePending={createDraft.isPending} onCancel={() => setInvoiceFormOpen(false)} onPreview={async (payload) => {
        try {
          return await previewInvoice.mutateAsync(payload);
        } catch (error) {
          toast.pushToast("error", getFriendlyErrorMessage(error));
          return null;
        }
      }} onSave={async (payload) => {
        try {
          const draft = await createDraft.mutateAsync(payload);
          toast.pushToast("success", `Draft ${draft.invoice_no} saved. Review and issue it from the invoice list.`);
          setInvoiceFormOpen(false);
        } catch (error) {
          toast.pushToast("error", getFriendlyErrorMessage(error));
        }
      }} />}
      {tab === "fee-types" && feeFormOpen && <FeeTypeForm feeType={editingFeeType} pending={createFee.isPending || updateFee.isPending} onCancel={() => { setFeeFormOpen(false); setEditingFeeType(null); }} onSubmit={async (payload) => {
        try {
          if (editingFeeType) await updateFee.mutateAsync({ id: editingFeeType.id, payload: payload as Schemas["FeeTypeUpdate"] });
          else await createFee.mutateAsync(payload as Schemas["FeeTypeCreate"]);
          toast.pushToast("success", editingFeeType ? "Fee type updated." : "Fee type created.");
          setFeeFormOpen(false);
          setEditingFeeType(null);
        } catch (error) {
          toast.pushToast("error", getFriendlyErrorMessage(error));
        }
      }} />}
      <section className="card p-4 sm:p-5">
        {tab !== "fee-types" && <div className="mb-4 flex flex-wrap items-end gap-3">
          <FormField label={tab === "payments" ? "Search payments" : "Search invoices"} className="min-w-52 flex-1"><div className="relative"><Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted" /><input className={`${inputClass} pl-9`} value={query} onChange={(e) => { setQuery(e.target.value); setPage(1); }} placeholder="Invoice, receipt, student name" /></div></FormField>
          {tab === "invoices" && <FormField label="Status"><select className={`${inputClass} min-w-36`} value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}><option value="">All statuses</option><option value="draft">Draft</option><option value="issued">Issued</option><option value="paid">Paid</option><option value="cancelled">Cancelled</option></select></FormField>}
        </div>}
        {tab === "invoices" && invoices.data && <><DataTable columns={invoiceColumns} data={invoices.data.items} rowKey={(row) => row.id} empty={<EmptyState title="No invoices found" description="Create an invoice draft or change the search filters." />} /><Pagination page={page} pageSize={pageSize} total={invoices.data.total} onChange={setPage} /></>}
        {tab === "payments" && payments.data && <><DataTable columns={paymentColumns} data={payments.data.items} rowKey={(row) => row.id} empty={<EmptyState title="No payments found" description="Payments recorded against issued invoices appear here." />} /><Pagination page={page} pageSize={pageSize} total={payments.data.total} onChange={setPage} /></>}
        {tab === "fee-types" && feeTypes.data && <DataTable columns={feeColumns} data={feeTypes.data} rowKey={(row) => row.id} empty={<EmptyState title="No fee types configured" description="Create categories such as monthly fee, paper money, or other charges." />} />}
      </section>
      <ConfirmDialog open={pendingAction?.type === "issue"} title="Issue invoice?" description={`Issue ${pendingAction?.invoiceNo ?? "this invoice"}? Issued invoices cannot be edited.`} confirmLabel="Issue invoice" isPending={pendingActionMutation} onCancel={() => setPendingAction(null)} onConfirm={() => void confirmAction()} />
      <ConfirmDialog open={pendingAction?.type === "pay"} title="Record full payment?" description={`Record a full payment against ${pendingAction?.invoiceNo ?? "this invoice"}?`} confirmLabel="Record payment" isPending={pendingActionMutation} onCancel={() => setPendingAction(null)} onConfirm={() => void confirmAction()}>
        <FormField label="Payment method"><select className={inputClass} value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value as typeof paymentMethod)}><option value="cash">Cash</option><option value="bank_transfer">Bank transfer</option><option value="card">Card</option><option value="other">Other</option></select></FormField>
      </ConfirmDialog>
      <ConfirmDialog open={pendingAction?.type === "cancel"} title="Cancel invoice?" description={`Cancel ${pendingAction?.invoiceNo ?? "this invoice"}? A cancelled invoice number will remain reserved.`} confirmLabel="Cancel invoice" danger isPending={pendingActionMutation || !cancelReason.trim()} onCancel={() => setPendingAction(null)} onConfirm={() => void confirmAction()}>
        <FormField label="Cancellation reason"><textarea className={`${inputClass} h-20 py-2`} required maxLength={500} value={cancelReason} onChange={(e) => setCancelReason(e.target.value)} /></FormField>
      </ConfirmDialog>
    </div>
  );
}

function InvoiceForm({ students, loading, failed, previewPending, savePending, onCancel, onPreview, onSave }: {
  students: Schemas["StudentListItem"][];
  loading: boolean;
  failed: boolean;
  previewPending: boolean;
  savePending: boolean;
  onCancel: () => void;
  onPreview: (payload: Schemas["InvoicePreviewRequest"]) => Promise<Schemas["InvoicePreviewResponse"] | null>;
  onSave: (payload: Schemas["InvoicePreviewRequest"]) => Promise<void>;
}) {
  const [enrollmentId, setEnrollmentId] = useState("");
  const [invoiceDate, setInvoiceDate] = useState(todayIsoDate());
  const [dueDate, setDueDate] = useState("");
  const [includeMonthly, setIncludeMonthly] = useState(false);
  const [paperMoney, setPaperMoney] = useState("");
  const [month, setMonth] = useState(String(new Date().getMonth() + 1));
  const [year, setYear] = useState(String(new Date().getFullYear()));
  const [bookMode, setBookMode] = useState<Schemas["BookSelectionInput"]["mode"]>("none");
  const [packageId, setPackageId] = useState("");
  const [excludedBookIds, setExcludedBookIds] = useState<number[]>([]);
  const [bookIds, setBookIds] = useState<number[]>([]);
  const [chargeDescription, setChargeDescription] = useState("");
  const [chargeAmount, setChargeAmount] = useState("");
  const [preview, setPreview] = useState<Schemas["InvoicePreviewResponse"] | null>(null);
  const [previewKey, setPreviewKey] = useState("");
  const selectedStudent = students.find((student) => String(student.current_enrollment_id ?? "") === enrollmentId);
  const bookOptions = useClassBookOptionsQuery(
    selectedStudent?.current_class_id ?? null,
    selectedStudent?.current_academic_year_id ?? null,
  );
  const selectedPackage = bookOptions.data?.packages.find((item: Schemas["BookPackageRead"]) => item.id === Number(packageId));
  const invalidCharge = Boolean(chargeDescription.trim()) !== Boolean(chargeAmount);
  const missingPackage = bookMode === "package" && !packageId;
  const bookOptionsReady = bookMode === "none" || (Boolean(selectedStudent) && !bookOptions.isLoading && !bookOptions.isError);
  const payload: Schemas["InvoicePreviewRequest"] = {
    enrollment_id: Number(enrollmentId),
    invoice_date: invoiceDate || null,
    due_date: dueDate || null,
    monthly_fee: includeMonthly ? { month: Number(month), year: Number(year) } : null,
    paper_money: paperMoney || null,
    custom_charges: chargeDescription.trim() && chargeAmount
      ? [{ description: chargeDescription.trim(), quantity: 1, unit_price: chargeAmount }]
      : [],
    books: {
      mode: bookMode,
      package_id: bookMode === "package" && packageId ? Number(packageId) : null,
      excluded_book_ids: bookMode === "package" ? excludedBookIds : [],
      book_ids: bookMode === "individual" ? bookIds : [],
    },
  };
  const currentKey = JSON.stringify(payload);
  return (
    <form className="card space-y-4 p-5" onSubmit={(event) => {
      event.preventDefault();
    }}>
      <div className="flex items-center justify-between"><div><h2 className="text-lg font-bold">Create invoice draft</h2><p className="text-xs text-text-muted">Amounts and totals are calculated by the backend.</p></div><button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={onCancel}>Close</button></div>
      {failed ? <p className="rounded-lg border border-danger-border bg-danger-bg p-3 text-sm text-danger">Unable to load student options.</p> : null}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <FormField label="Active student / enrollment"><select className={inputClass} required disabled={loading || failed} value={enrollmentId} onChange={(e) => { setEnrollmentId(e.target.value); setBookMode("none"); setPackageId(""); setExcludedBookIds([]); setBookIds([]); setPreview(null); }}><option value="">{loading ? "Loading students..." : "Select student"}</option>{students.filter((student) => student.current_enrollment_id).map((student) => <option key={student.id} value={student.current_enrollment_id ?? ""}>{student.full_name} · {student.admission_no} · {student.current_class_name}</option>)}</select></FormField>
        <FormField label="Invoice date"><input className={inputClass} type="date" required value={invoiceDate} onChange={(e) => setInvoiceDate(e.target.value)} /></FormField>
        <FormField label="Due date"><input className={inputClass} type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} /></FormField>
        <FormField label="Paper money (Rs.)"><input className={inputClass} inputMode="decimal" value={paperMoney} onChange={(e) => setPaperMoney(e.target.value)} placeholder="Optional" /></FormField>
      </div>
      <label className="checkbox-field"><input type="checkbox" checked={includeMonthly} onChange={(e) => setIncludeMonthly(e.target.checked)} />Include monthly fee</label>
      {includeMonthly && <div className="grid max-w-lg gap-3 sm:grid-cols-2"><FormField label="Billing month"><select className={inputClass} value={month} onChange={(e) => setMonth(e.target.value)}>{Array.from({ length: 12 }, (_, index) => <option key={index + 1} value={index + 1}>{new Date(2020, index).toLocaleString("en", { month: "long" })}</option>)}</select></FormField><FormField label="Billing year"><input className={inputClass} type="number" min={2000} max={2200} value={year} onChange={(e) => setYear(e.target.value)} /></FormField></div>}
      <div className="grid gap-3 sm:grid-cols-2">
        <FormField label="Course books"><select className={inputClass} value={bookMode} disabled={!selectedStudent} onChange={(e) => { setBookMode(e.target.value as typeof bookMode); setPackageId(""); setExcludedBookIds([]); setBookIds([]); }}><option value="none">No book charges</option><option value="package">Course package</option><option value="individual">Individual books</option></select></FormField>
        <FormField label="Other charge description (optional)"><input className={inputClass} value={chargeDescription} maxLength={255} onChange={(e) => setChargeDescription(e.target.value)} placeholder="Description" /></FormField>
      </div>
      {bookMode !== "none" && <div className="space-y-3 rounded-lg border border-border-color bg-bg-inset p-4">
        {bookOptions.isLoading && <p className="text-sm text-text-muted">Loading books for this student's class and academic year...</p>}
        {bookOptions.isError && <p className="text-sm text-danger">Unable to load books for this enrollment.</p>}
        {bookOptions.data && bookMode === "package" && <>
          <FormField label="Course package"><select className={inputClass} required value={packageId} onChange={(e) => { setPackageId(e.target.value); setExcludedBookIds([]); }}><option value="">Select package</option>{bookOptions.data.packages.map((item: Schemas["BookPackageRead"]) => <option key={item.id} value={item.id}>{item.package_name} · {formatMoney(item.package_price)}</option>)}</select></FormField>
          {selectedPackage && <fieldset className="rounded-lg border border-border-color p-3"><legend className="px-1 text-sm font-semibold">Exclude books from package</legend><div className="grid gap-2 sm:grid-cols-2">{selectedPackage.items.map((item: Schemas["PackageItemBookRead"]) => <label key={item.book_id} className="checkbox-field"><input type="checkbox" checked={excludedBookIds.includes(item.book_id)} onChange={(e) => setExcludedBookIds((current) => e.target.checked ? [...current, item.book_id] : current.filter((id) => id !== item.book_id))} />{item.book_name} <span className="text-xs text-text-muted">({formatMoney(item.individual_price)})</span></label>)}</div></fieldset>}
        </>}
        {bookOptions.data && bookMode === "individual" && <fieldset className="rounded-lg border border-border-color p-3"><legend className="px-1 text-sm font-semibold">Select individual books</legend><div className="grid gap-2 sm:grid-cols-2">{bookOptions.data.books.map((item: Schemas["BookRead"]) => <label key={item.id} className="checkbox-field"><input type="checkbox" checked={bookIds.includes(item.id)} onChange={(e) => setBookIds((current) => e.target.checked ? [...current, item.id] : current.filter((id) => id !== item.id))} />{item.book_name} <span className="text-xs text-text-muted">({formatMoney(item.individual_price)})</span></label>)}</div></fieldset>}
      </div>}
      <FormField label="Other charge amount (Rs.)"><input className={inputClass} type="number" min="0.01" step="0.01" inputMode="decimal" value={chargeAmount} onChange={(e) => setChargeAmount(e.target.value)} placeholder="Optional" /></FormField>
      {invalidCharge && <p className="text-xs text-danger">Enter both a charge description and amount, or leave both blank.</p>}
      {missingPackage && <p className="text-xs text-warning">Choose a course package to preview the invoice.</p>}
      {!students.some((student) => student.current_enrollment_id) && !loading && <p className="text-xs text-warning">No active students with a current enrollment are available for invoicing.</p>}
      {preview && previewKey === currentKey && <div className="rounded-lg border border-border-color bg-bg-inset p-4">
        <div className="mb-3 flex items-center justify-between"><h3 className="text-sm font-bold">Backend invoice preview</h3><span className="text-xs text-text-muted">Due {formatDate(preview.due_date)}</span></div>
        {preview.warnings.map((warning, index) => <p key={`${warning}-${index}`} className="mb-2 rounded-md border border-warning-border bg-warning-bg px-3 py-2 text-xs text-warning">{warning}</p>)}
        <div className="space-y-2">{preview.lines.map((line, index) => <div key={`${line.fee_type_code}-${index}`} className="flex justify-between gap-3 text-sm"><span>{line.description} × {line.quantity}</span><MoneyText value={line.amount} /></div>)}</div>
        <div className="mt-3 flex justify-between border-t border-border-color pt-3 font-bold"><span>Total</span><MoneyText value={preview.total_amount} /></div>
      </div>}
      <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onCancel}>Cancel</button><button type="button" className="btn btn-secondary px-4 py-2 text-sm" disabled={previewPending || loading || failed || !enrollmentId || !bookOptionsReady || invalidCharge || missingPackage} onClick={async () => {
        const result = await onPreview(payload);
        if (result) {
          setPreview(result);
          setPreviewKey(currentKey);
        }
      }}>{previewPending ? "Calculating..." : "Preview invoice"}</button><button type="button" className="btn btn-primary px-4 py-2 text-sm" disabled={savePending || previewKey !== currentKey || !preview || preview.total_amount === "0.00"} onClick={() => void onSave(payload)}>{savePending ? "Saving..." : "Save draft"}</button></div>
    </form>
  );
}

function FeeTypeForm({ feeType, pending, onCancel, onSubmit }: {
  feeType: Schemas["FeeTypeRead"] | null;
  pending: boolean;
  onCancel: () => void;
  onSubmit: (payload: Schemas["FeeTypeCreate"] | Schemas["FeeTypeUpdate"]) => Promise<void>;
}) {
  const [name, setName] = useState(feeType?.name ?? "");
  const [code, setCode] = useState(feeType?.code ?? "");
  const [frequency, setFrequency] = useState<Schemas["FeeTypeCreate"]["frequency"]>(feeType?.frequency ?? "ad_hoc");
  return (
    <form className="card space-y-4 p-5" onSubmit={(event) => {
      event.preventDefault();
      if (feeType) void onSubmit({ name: name.trim(), frequency, is_active: feeType.is_active });
      else void onSubmit({ name: name.trim(), code: code.trim().toUpperCase(), frequency });
    }}>
      <div className="flex items-center justify-between"><h2 className="text-lg font-bold">{feeType ? "Edit fee type" : "Create fee type"}</h2><button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={onCancel}>Close</button></div>
      <div className="grid gap-3 sm:grid-cols-3">
        <FormField label="Fee name"><input className={inputClass} required maxLength={100} value={name} onChange={(e) => setName(e.target.value)} /></FormField>
        {!feeType && <FormField label="Code"><input className={inputClass} required minLength={2} maxLength={30} pattern="[A-Za-z0-9_]+" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} placeholder="PAPER_MONEY" /></FormField>}
        <FormField label="Frequency"><select className={inputClass} value={frequency} onChange={(e) => setFrequency(e.target.value as typeof frequency)}><option value="once">Once</option><option value="monthly">Monthly</option><option value="yearly">Yearly</option><option value="ad_hoc">As required</option></select></FormField>
      </div>
      <div className="flex justify-end gap-2"><button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onCancel}>Cancel</button><button type="submit" className="btn btn-primary px-4 py-2 text-sm" disabled={pending}>{pending ? "Saving..." : feeType ? "Save fee type" : "Create fee type"}</button></div>
    </form>
  );
}
