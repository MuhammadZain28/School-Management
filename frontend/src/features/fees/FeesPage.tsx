import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { CalendarPlus, CheckCircle2, Plus, Printer, Search, Trash2, X } from "lucide-react";
import { ConfirmDialog } from "../../components/ConfirmDialog";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { MoneyInput } from "../../components/MoneyInput";
import { MoneyText } from "../../components/MoneyText";
import { StatusBadge } from "../../components/StatusBadge";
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
import { addDaysToIsoDate, formatDate, formatDateTime, formatMoney, todayIsoDate } from "../../lib/format";
import { apiRequest, type Schemas } from "../../lib/api";
import {
  useCancelInvoiceMutation,
  useCreateFeeTypeMutation,
  useCreateInvoiceDraftMutation,
  useFeeTypesQuery,
  useInvoicesQuery,
  useIssueInvoiceMutation,
  useMonthlyGenerateMutation,
  usePayInvoiceMutation,
  usePaymentsQuery,
  usePreviewInvoiceMutation,
  useUpdateFeeTypeMutation,
} from "./api";
import { useClassesQuery } from "../academic/api";
import { useClassBookOptionsQuery } from "../books/api";
import { useSettingsQuery } from "../settings/api";
import { useVoiceAssistant } from "../voice/VoiceContext";

type Tab = "invoices" | "payments" | "fee-types";
const pageSize = 25;

export function FeesPage({ defaultNewInvoice = false }: { defaultNewInvoice?: boolean }) {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const initialQ = searchParams.get("q") ?? "";
  const [tab, setTab] = useState<Tab>("invoices");
  const [query, setQuery] = useState(initialQ);
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [invoiceFormOpen, setInvoiceFormOpen] = useState(defaultNewInvoice);
  const [monthlyModalOpen, setMonthlyModalOpen] = useState(false);
  const [feeFormOpen, setFeeFormOpen] = useState(false);
  const [editingFeeType, setEditingFeeType] = useState<Schemas["FeeTypeRead"] | null>(null);
  const [pendingAction, setPendingAction] = useState<{
    type: "issue" | "pay" | "cancel";
    id: number;
    invoiceNo: string;
    totalAmount?: string | null;
  } | null>(null);
  const [cancelReason, setCancelReason] = useState("");
  const [paymentMethod, setPaymentMethod] =
    useState<Schemas["PaymentCreateRequest"]["payment_method"]>("cash");
  const [paymentNotes, setPaymentNotes] = useState("");
  const [lastCreatedInvoice, setLastCreatedInvoice] =
    useState<Schemas["InvoiceDetailRead"] | null>(null);
  const [lastPayment, setLastPayment] = useState<Schemas["PaymentDetailRead"] | null>(null);

  useEffect(() => {
    if (defaultNewInvoice) {
      setTab("invoices");
      setInvoiceFormOpen(true);
    }
  }, [defaultNewInvoice]);

  const invoices = useInvoicesQuery({ q: query, status, page });
  const payments = usePaymentsQuery(tab === "payments" ? query : "", page);
  const feeTypes = useFeeTypesQuery();
  const classes = useClassesQuery();
  const createFee = useCreateFeeTypeMutation();
  const updateFee = useUpdateFeeTypeMutation();
  const createDraft = useCreateInvoiceDraftMutation();
  const previewInvoice = usePreviewInvoiceMutation();
  const issueInvoice = useIssueInvoiceMutation();
  const payInvoice = usePayInvoiceMutation();
  const cancelInvoice = useCancelInvoiceMutation();
  const toast = useToast();
  const { registerModuleBinding } = useVoiceAssistant();

  const students = useQuery({
    queryKey: ["invoice-student-options"],
    queryFn: () =>
      apiRequest<Schemas["StudentListResponse"]>(
        "/api/v1/students?page=1&page_size=200&status=active",
      ),
  });

  // Bind voice module context for draft invoice review/issue
  const latestDraft =
    invoices.data?.items.find((i: Schemas["InvoiceSummaryRead"]) => i.status === "draft") ?? null;
  useEffect(() => {
    registerModuleBinding({
      getModuleContext: () => ({
        attendance_count: 0,
        draft_invoice_id: lastCreatedInvoice?.status === "draft"
          ? lastCreatedInvoice.id
          : latestDraft?.id ?? null,
        invoice_summary: lastCreatedInvoice
          ? `Invoice ${lastCreatedInvoice.invoice_no} for ${lastCreatedInvoice.student_name}, total ${formatMoney(lastCreatedInvoice.total_amount)}.`
          : latestDraft
            ? `Latest draft ${latestDraft.invoice_no} for ${latestDraft.student_name}, total ${formatMoney(latestDraft.total_amount)}.`
            : null,
      }),
      onInvoiceIssued: () => {
        setLastCreatedInvoice(null);
      },
    });
    return () => registerModuleBinding(null);
  }, [lastCreatedInvoice, latestDraft, registerModuleBinding]);

  const invoiceColumns: ColumnDef<Schemas["InvoiceSummaryRead"]>[] = [
    {
      key: "invoice",
      header: "Invoice",
      render: (row) => (
        <>
          <span className="font-semibold">{row.invoice_no}</span>
          <span className="block text-xs text-text-muted">{row.invoice_type}</span>
        </>
      ),
    },
    {
      key: "student",
      header: "Student",
      render: (row) => (
        <>
          <span className="font-semibold">{row.student_name}</span>
          <span className="block text-xs text-text-muted">
            {row.admission_no} · {row.class_name}
          </span>
        </>
      ),
    },
    { key: "date", header: "Invoice date", render: (row) => formatDate(row.invoice_date) },
    {
      key: "total",
      header: "Total",
      align: "right",
      render: (row) => <MoneyText value={row.total_amount} />,
    },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.status} /> },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (row) => (
        <div className="flex justify-end gap-2">
          <Link to={`/print/invoice/${row.id}`} className="btn btn-secondary px-2.5 py-1.5 text-xs">
            <Printer className="h-3.5 w-3.5" />
            Slip
          </Link>
          {row.status === "draft" && (
            <button
              type="button"
              className="btn btn-primary px-3 py-1.5 text-xs"
              onClick={() =>
                setPendingAction({
                  type: "issue",
                  id: row.id,
                  invoiceNo: row.invoice_no,
                  totalAmount: row.total_amount,
                })
              }
            >
              Issue
            </button>
          )}
          {row.status === "issued" && (
            <>
              <button
                type="button"
                className="btn btn-primary px-3 py-1.5 text-xs"
                onClick={() => {
                  setPaymentNotes("");
                  setPendingAction({
                    type: "pay",
                    id: row.id,
                    invoiceNo: row.invoice_no,
                    totalAmount: row.total_amount,
                  });
                }}
              >
                Collect
              </button>
              <button
                type="button"
                className="btn btn-secondary px-3 py-1.5 text-xs"
                onClick={() => {
                  setCancelReason("");
                  setPendingAction({ type: "cancel", id: row.id, invoiceNo: row.invoice_no });
                }}
              >
                Cancel
              </button>
            </>
          )}
        </div>
      ),
    },
  ];

  const paymentColumns: ColumnDef<Schemas["PaymentListItemRead"]>[] = [
    { key: "receipt", header: "Receipt", render: (row) => <span className="font-semibold">{row.receipt_no}</span> },
    {
      key: "student",
      header: "Student",
      render: (row) => (
        <>
          <span className="font-semibold">{row.student_name}</span>
          <span className="block text-xs text-text-muted">
            {row.admission_no} · {row.class_name}
          </span>
        </>
      ),
    },
    { key: "invoice", header: "Invoice", render: (row) => row.invoice_no },
    {
      key: "amount",
      header: "Amount paid",
      align: "right",
      render: (row) => <MoneyText value={row.amount_paid} />,
    },
    { key: "method", header: "Method", render: (row) => row.payment_method.replace("_", " ") },
    { key: "date", header: "Paid", render: (row) => formatDateTime(row.payment_date) },
    {
      key: "print",
      header: "Receipt",
      align: "right",
      render: (row) => (
        <Link to={`/print/receipt/${row.id}`} className="btn btn-secondary px-2.5 py-1.5 text-xs">
          <Printer className="h-3.5 w-3.5" />
          Print
        </Link>
      ),
    },
  ];

  const feeColumns: ColumnDef<Schemas["FeeTypeRead"]>[] = [
    {
      key: "name",
      header: "Fee type",
      render: (row) => (
        <>
          <span className="font-semibold">{row.name}</span>
          <span className="block text-xs text-text-muted">{row.code}</span>
        </>
      ),
    },
    { key: "frequency", header: "Frequency", render: (row) => row.frequency.replace("_", " ") },
    {
      key: "status",
      header: "Status",
      render: (row) => <StatusBadge status={row.is_active ? "active" : "inactive"} />,
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (row) => (
        <div className="flex justify-end gap-2">
          <button
            type="button"
            className="btn btn-secondary px-3 py-1.5 text-xs"
            onClick={() => {
              setEditingFeeType(row);
              setFeeFormOpen(true);
            }}
          >
            Edit
          </button>
          <button
            type="button"
            className="btn btn-secondary px-3 py-1.5 text-xs"
            disabled={updateFee.isPending}
            onClick={() => void toggleFeeType(row)}
          >
            {row.is_active ? "Deactivate" : "Activate"}
          </button>
        </div>
      ),
    },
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
        const issued = await issueInvoice.mutateAsync(pendingAction.id);
        setLastCreatedInvoice(issued);
        toast.pushToast("success", `Invoice ${pendingAction.invoiceNo} issued.`);
      } else if (pendingAction.type === "pay") {
        const res = await payInvoice.mutateAsync({
          invoiceId: pendingAction.id,
          payload: {
            payment_method: paymentMethod,
            amount_paid: pendingAction.totalAmount ?? undefined,
            notes: paymentNotes.trim() || null,
          },
        });
        setLastPayment(res);
        toast.pushToast(
          "success",
          `Payment recorded (${res.payment.receipt_no}) for ${pendingAction.invoiceNo}.`,
        );
      } else {
        await cancelInvoice.mutateAsync({ id: pendingAction.id, reason: cancelReason.trim() });
        toast.pushToast("success", `Invoice ${pendingAction.invoiceNo} cancelled.`);
      }
      setPendingAction(null);
    } catch (error) {
      toast.pushToast("error", getFriendlyErrorMessage(error));
    }
  }

  const pendingActionMutation =
    issueInvoice.isPending || payInvoice.isPending || cancelInvoice.isPending;
  const pageError =
    tab === "invoices" ? invoices.isError : tab === "payments" ? payments.isError : feeTypes.isError;
  const pageLoading =
    tab === "invoices" ? invoices.isLoading : tab === "payments" ? payments.isLoading : feeTypes.isLoading;

  if (pageLoading) return <LoadingState label="Loading fees and payment records..." />;
  if (
    pageError ||
    (tab === "invoices" && !invoices.data) ||
    (tab === "payments" && !payments.data) ||
    (tab === "fee-types" && !feeTypes.data)
  ) {
    return (
      <ErrorState label="Unable to load fee records. Check the backend connection and try again." />
    );
  }

  return (
    <div className="space-y-5">
      <PageHeading
        title="Fees & invoices"
        description="Build invoices with live backend calculation, generate monthly fee drafts, and collect full payments."
        action={
          tab === "invoices" ? (
            <div className="flex gap-2">
              <button
                type="button"
                className="btn btn-secondary px-3.5 py-2 text-sm"
                onClick={() => setMonthlyModalOpen((v) => !v)}
              >
                <CalendarPlus className="h-4 w-4" />
                Generate Monthly
              </button>
              <button
                type="button"
                className="btn btn-primary px-4 py-2 text-sm"
                onClick={() => {
                  setLastCreatedInvoice(null);
                  setInvoiceFormOpen((value) => !value);
                }}
              >
                <Plus className="h-4 w-4" />
                New invoice
              </button>
            </div>
          ) : tab === "fee-types" ? (
            <button
              type="button"
              className="btn btn-primary px-4 py-2 text-sm"
              onClick={() => {
                setEditingFeeType(null);
                setFeeFormOpen((value) => !value);
              }}
            >
              <Plus className="h-4 w-4" />
              New fee type
            </button>
          ) : undefined
        }
      />

      <div
        className="flex gap-2 rounded-lg border border-border-color bg-bg-card p-2"
        role="tablist"
        aria-label="Fee sections"
      >
        {(
          [
            { id: "invoices", label: "Invoices & Collection" },
            { id: "payments", label: "Payments & Receipts" },
            { id: "fee-types", label: "Fee Categories" },
          ] as const
        ).map((item) => (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={tab === item.id}
            className={`rounded-md px-3.5 py-2 text-xs font-semibold ${
              tab === item.id ? "bg-primary text-text-inverse" : "text-text-secondary hover:bg-bg-muted"
            }`}
            onClick={() => {
              setTab(item.id);
              setPage(1);
              setQuery("");
            }}
          >
            {item.label}
          </button>
        ))}
      </div>

      {lastPayment && (
        <section className="card flex items-center justify-between gap-4 border border-success-border bg-success-bg p-4">
          <div className="flex items-center gap-3">
            <CheckCircle2 className="h-5 w-5 text-success" />
            <div className="text-sm">
              <strong>Payment Collected:</strong> Receipt{" "}
              <span className="font-semibold">{lastPayment.payment.receipt_no}</span> for{" "}
              {lastPayment.invoice.student_name} ({formatMoney(lastPayment.payment.amount_paid)})
            </div>
          </div>
          <div className="flex gap-2">
            <Link to={`/print/receipt/${lastPayment.payment.id}`} className="btn btn-primary px-3 py-1.5 text-xs">
              <Printer className="h-3.5 w-3.5" />
              Print Receipt
            </Link>
            <button
              type="button"
              className="btn btn-ghost p-1.5 text-xs"
              onClick={() => setLastPayment(null)}
              aria-label="Dismiss payment notice"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </section>
      )}

      {lastCreatedInvoice && (
        <section className="card flex items-center justify-between gap-4 border border-info-border bg-info-bg p-4">
          <div className="text-sm">
            <strong>
              {lastCreatedInvoice.status === "issued" ? "Invoice Issued:" : "Draft Saved:"}
            </strong>{" "}
            {lastCreatedInvoice.invoice_no} for {lastCreatedInvoice.student_name} ·{" "}
            <MoneyText value={lastCreatedInvoice.total_amount} />
          </div>
          <div className="flex gap-2">
            <Link
              to={`/print/invoice/${lastCreatedInvoice.id}`}
              className="btn btn-secondary px-3 py-1.5 text-xs"
            >
              <Printer className="h-3.5 w-3.5" />
              Print Fee Slip
            </Link>
            {lastCreatedInvoice.status === "issued" && (
              <button
                type="button"
                className="btn btn-primary px-3 py-1.5 text-xs"
                onClick={() => {
                  setPaymentNotes("");
                  setPendingAction({
                    type: "pay",
                    id: lastCreatedInvoice.id,
                    invoiceNo: lastCreatedInvoice.invoice_no,
                    totalAmount: lastCreatedInvoice.total_amount,
                  });
                }}
              >
                Collect Payment
              </button>
            )}
            <button
              type="button"
              className="btn btn-ghost p-1.5 text-xs"
              onClick={() => setLastCreatedInvoice(null)}
              aria-label="Dismiss invoice notice"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </section>
      )}

      {tab === "invoices" && monthlyModalOpen && classes.data && (
        <MonthlyGeneratePanel
          classes={classes.data}
          onClose={() => setMonthlyModalOpen(false)}
          onGenerated={() => setStatus("draft")}
        />
      )}

      {tab === "invoices" && invoiceFormOpen && (
        <InvoiceForm
          students={students.data?.items ?? []}
          loading={students.isLoading}
          failed={students.isError}
          savePending={createDraft.isPending || issueInvoice.isPending}
          onCancel={() => {
            setInvoiceFormOpen(false);
            if (defaultNewInvoice) navigate("/fees");
          }}
          onPreview={(payload) => previewInvoice.mutateAsync(payload)}
          onSave={async (payload, issueImmediately) => {
            try {
              const draft = await createDraft.mutateAsync(payload);
              const finalInv = issueImmediately ? await issueInvoice.mutateAsync(draft.id) : draft;
              setLastCreatedInvoice(finalInv);
              toast.pushToast(
                "success",
                issueImmediately
                  ? `Invoice ${finalInv.invoice_no} issued for ${formatMoney(finalInv.total_amount)}.`
                  : `Draft ${finalInv.invoice_no} saved.`,
              );
              setInvoiceFormOpen(false);
            } catch (error) {
              toast.pushToast("error", getFriendlyErrorMessage(error));
            }
          }}
        />
      )}

      {tab === "fee-types" && feeFormOpen && (
        <FeeTypeForm
          feeType={editingFeeType}
          pending={createFee.isPending || updateFee.isPending}
          onCancel={() => {
            setFeeFormOpen(false);
            setEditingFeeType(null);
          }}
          onSubmit={async (payload) => {
            try {
              if (editingFeeType) {
                await updateFee.mutateAsync({
                  id: editingFeeType.id,
                  payload: payload as Schemas["FeeTypeUpdate"],
                });
              } else {
                await createFee.mutateAsync(payload as Schemas["FeeTypeCreate"]);
              }
              toast.pushToast("success", editingFeeType ? "Fee type updated." : "Fee type created.");
              setFeeFormOpen(false);
              setEditingFeeType(null);
            } catch (error) {
              toast.pushToast("error", getFriendlyErrorMessage(error));
            }
          }}
        />
      )}

      <section className="card p-5">
        {tab !== "fee-types" && (
          <div className="mb-4 flex items-end gap-3">
            <FormField
              label={tab === "payments" ? "Search payments" : "Search invoices"}
              className="flex-1"
            >
              <div className="relative">
                <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted" />
                <input
                  className={`${inputClass} ps-9`}
                  value={query}
                  onChange={(e) => {
                    setQuery(e.target.value);
                    setPage(1);
                  }}
                  placeholder="Invoice no., receipt no., admission no., or student name"
                />
              </div>
            </FormField>
            {tab === "invoices" && (
              <FormField label="Status">
                <select
                  className={`${inputClass} min-w-40`}
                  value={status}
                  onChange={(e) => {
                    setStatus(e.target.value);
                    setPage(1);
                  }}
                >
                  <option value="">All statuses</option>
                  <option value="draft">Draft</option>
                  <option value="issued">Issued (Outstanding)</option>
                  <option value="paid">Paid</option>
                  <option value="cancelled">Cancelled</option>
                </select>
              </FormField>
            )}
          </div>
        )}
        {tab === "invoices" && invoices.data && (
          <>
            <DataTable
              columns={invoiceColumns}
              data={invoices.data.items}
              rowKey={(row) => row.id}
              empty={
                <EmptyState
                  title="No invoices found"
                  description="Create an invoice draft or adjust the search filters."
                />
              }
            />
            <Pagination page={page} pageSize={pageSize} total={invoices.data.total} onChange={setPage} />
          </>
        )}
        {tab === "payments" && payments.data && (
          <>
            <DataTable
              columns={paymentColumns}
              data={payments.data.items}
              rowKey={(row) => row.id}
              empty={
                <EmptyState
                  title="No payments found"
                  description="Payments recorded against issued invoices appear here."
                />
              }
            />
            <Pagination page={page} pageSize={pageSize} total={payments.data.total} onChange={setPage} />
          </>
        )}
        {tab === "fee-types" && feeTypes.data && (
          <DataTable
            columns={feeColumns}
            data={feeTypes.data}
            rowKey={(row) => row.id}
            empty={<EmptyState title="No fee types found" description="Create fee categories." />}
            search={{
              label: "Search fee types",
              placeholder: "Fee type or code",
              getSearchText: (row) => `${row.name} ${row.code} ${row.frequency}`,
            }}
            pageSize={10}
          />
        )}
      </section>

      <ConfirmDialog
        open={pendingAction?.type === "issue"}
        title="Issue invoice?"
        description={`Issue ${pendingAction?.invoiceNo ?? "this invoice"} (${formatMoney(pendingAction?.totalAmount)})? Issued invoices become immutable.`}
        confirmLabel="Issue invoice"
        isPending={pendingActionMutation}
        onCancel={() => setPendingAction(null)}
        onConfirm={() => void confirmAction()}
      />
      <ConfirmDialog
        open={pendingAction?.type === "pay"}
        title="Record full payment"
        description={`Collect full payment of ${formatMoney(pendingAction?.totalAmount)} for ${pendingAction?.invoiceNo ?? "this invoice"}?`}
        confirmLabel="Record payment & Receipt"
        isPending={pendingActionMutation}
        onCancel={() => setPendingAction(null)}
        onConfirm={() => void confirmAction()}
      >
        <div className="space-y-3">
          <FormField label="Payment method" required>
            <select
              className={inputClass}
              value={paymentMethod}
              onChange={(e) => setPaymentMethod(e.target.value as typeof paymentMethod)}
            >
              <option value="cash">Cash</option>
              <option value="bank_transfer">Bank transfer</option>
              <option value="card">Card</option>
              <option value="other">Other</option>
            </select>
          </FormField>
          <FormField label="Notes (optional)">
            <input
              className={inputClass}
              value={paymentNotes}
              onChange={(e) => setPaymentNotes(e.target.value)}
              placeholder="Reference or receipt note"
            />
          </FormField>
        </div>
      </ConfirmDialog>
      <ConfirmDialog
        open={pendingAction?.type === "cancel"}
        title="Cancel invoice?"
        description={`Cancel ${pendingAction?.invoiceNo ?? "this invoice"}? A cancelled invoice number will remain reserved and cannot be reused.`}
        confirmLabel="Cancel invoice"
        danger
        isPending={pendingActionMutation || !cancelReason.trim()}
        onCancel={() => setPendingAction(null)}
        onConfirm={() => void confirmAction()}
      >
        <FormField label="Cancellation reason" required>
          <textarea
            className={`${inputClass} h-20 py-2`}
            required
            maxLength={500}
            value={cancelReason}
            onChange={(e) => setCancelReason(e.target.value)}
            placeholder="Reason for cancelling this invoice..."
          />
        </FormField>
      </ConfirmDialog>
    </div>
  );
}

function MonthlyGeneratePanel({
  classes,
  onClose,
  onGenerated,
}: {
  classes: Schemas["SchoolClassRead"][];
  onClose: () => void;
  onGenerated: () => void;
}) {
  const now = new Date();
  const [month, setMonth] = useState(String(now.getMonth() + 1));
  const [year, setYear] = useState(String(now.getFullYear()));
  const [selectedClassIds, setSelectedClassIds] = useState<number[]>([]);
  const [paperMoney, setPaperMoney] = useState("");
  const [dryResult, setDryResult] = useState<Schemas["MonthlyGenerateResponse"] | null>(null);
  const generate = useMonthlyGenerateMutation();
  const toast = useToast();

  async function runGeneration(dryRun: boolean) {
    try {
      const res = await generate.mutateAsync({
        month: Number(month),
        year: Number(year),
        class_ids: selectedClassIds.length ? selectedClassIds : null,
        dry_run: dryRun,
        paper_money: paperMoney ? paperMoney : null,
      });
      if (dryRun) {
        setDryResult(res);
      } else {
        toast.pushToast(
          "success",
          `Created ${res.created} draft invoice(s). Review and issue them from the Drafts filter.`,
        );
        onGenerated();
        onClose();
      }
    } catch (error) {
      toast.pushToast("error", getFriendlyErrorMessage(error));
    }
  }

  return (
    <section className="card space-y-4 p-6">
      <div className="flex items-center justify-between border-b border-border-color pb-3">
        <div>
          <h2 className="text-lg font-bold">Monthly Fee Draft Generation</h2>
          <p className="text-xs text-text-muted">
            Preview eligible active students, then generate draft invoices for review before issuing.
          </p>
        </div>
        <button type="button" className="btn btn-ghost p-1.5" onClick={onClose} aria-label="Close">
          <X className="h-4 w-4" />
        </button>
      </div>
      <div className="grid grid-cols-3 gap-4">
        <FormField label="Billing month" required>
          <select
            className={inputClass}
            value={month}
            onChange={(e) => {
              setMonth(e.target.value);
              setDryResult(null);
            }}
          >
            {Array.from({ length: 12 }, (_, idx) => (
              <option key={idx + 1} value={idx + 1}>
                {new Date(2020, idx).toLocaleString("en", { month: "long" })}
              </option>
            ))}
          </select>
        </FormField>
        <FormField label="Billing year" required>
          <input
            className={inputClass}
            type="number"
            min={2000}
            max={2200}
            value={year}
            onChange={(e) => {
              setYear(e.target.value);
              setDryResult(null);
            }}
          />
        </FormField>
        <FormField label="Include Paper Money (optional)">
          <MoneyInput
            value={paperMoney}
            onChange={(v) => {
              setPaperMoney(v);
              setDryResult(null);
            }}
            placeholder="0.00"
          />
        </FormField>
      </div>
      <div>
        <span className="mb-1.5 block text-xs font-semibold text-text-main">
          Classes (leave unchecked for all active classes)
        </span>
        <div className="flex flex-wrap gap-2">
          {classes.map((cls) => (
            <label
              key={cls.id}
              className="checkbox-field rounded-md border border-border-color bg-bg-inset px-2.5 py-1.5 text-xs"
            >
              <input
                type="checkbox"
                checked={selectedClassIds.includes(cls.id)}
                onChange={(e) => {
                  setDryResult(null);
                  setSelectedClassIds((prev) =>
                    e.target.checked ? [...prev, cls.id] : prev.filter((id) => id !== cls.id),
                  );
                }}
              />
              {cls.class_name}
            </label>
          ))}
        </div>
      </div>

      {dryResult && (
        <div className="rounded-lg border border-info-border bg-info-bg p-3 text-xs text-text-main">
          <strong>Dry Run Summary:</strong> {dryResult.would_create} draft(s) will be created ·{" "}
          {dryResult.skipped_existing} skipped (already invoiced) · {dryResult.skipped_zero_fee}{" "}
          skipped (zero monthly fee).
        </div>
      )}

      <div className="flex justify-end gap-2">
        <button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onClose}>
          Cancel
        </button>
        <button
          type="button"
          className="btn btn-secondary px-4 py-2 text-sm"
          disabled={generate.isPending}
          onClick={() => void runGeneration(true)}
        >
          Dry Run Preview
        </button>
        <button
          type="button"
          className="btn btn-primary px-4 py-2 text-sm"
          disabled={generate.isPending}
          onClick={() => void runGeneration(false)}
        >
          {generate.isPending ? "Generating..." : "Generate Drafts"}
        </button>
      </div>
    </section>
  );
}

interface CustomChargeRow {
  id: number;
  description: string;
  quantity: string;
  unit_price: string;
}

function InvoiceForm({
  students,
  loading,
  failed,
  savePending,
  onCancel,
  onPreview,
  onSave,
}: {
  students: Schemas["StudentListItem"][];
  loading: boolean;
  failed: boolean;
  savePending: boolean;
  onCancel: () => void;
  onPreview: (payload: Schemas["InvoicePreviewRequest"]) => Promise<Schemas["InvoicePreviewResponse"]>;
  onSave: (payload: Schemas["InvoicePreviewRequest"], issueImmediately: boolean) => Promise<void>;
}) {
  const formRef = useRef<HTMLFormElement>(null);
  const settings = useSettingsQuery();
  const defaultDueDays = settings.data?.fees_default_due_days ?? 10;

  const [enrollmentId, setEnrollmentId] = useState("");
  const [invoiceDate, setInvoiceDate] = useState(todayIsoDate());
  const [manualDueDate, setManualDueDate] = useState<string | null>(null);
  const dueDate = manualDueDate ?? addDaysToIsoDate(invoiceDate, defaultDueDays);
  const [includeMonthly, setIncludeMonthly] = useState(false);
  const [paperMoney, setPaperMoney] = useState("");
  const [month, setMonth] = useState(String(new Date().getMonth() + 1));
  const [year, setYear] = useState(String(new Date().getFullYear()));
  const [bookMode, setBookMode] = useState<Schemas["BookSelectionInput"]["mode"]>("none");
  const [packageId, setPackageId] = useState("");
  const [excludedBookIds, setExcludedBookIds] = useState<number[]>([]);
  const [bookIds, setBookIds] = useState<number[]>([]);
  const [customCharges, setCustomCharges] = useState<CustomChargeRow[]>([]);
  const [pendingChargeRemoval, setPendingChargeRemoval] = useState<number | null>(null);
  const [notes, setNotes] = useState("");

  const [preview, setPreview] = useState<Schemas["InvoicePreviewResponse"] | null>(null);
  const [previewKey, setPreviewKey] = useState("");
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [previewBusy, setPreviewBusy] = useState(false);

  const selectedStudent = students.find(
    (student) => String(student.current_enrollment_id ?? "") === enrollmentId,
  );
  const bookOptions = useClassBookOptionsQuery(
    selectedStudent?.current_class_id ?? null,
    selectedStudent?.current_academic_year_id ?? null,
  );
  const selectedPackage = bookOptions.data?.packages.find(
    (item: Schemas["BookPackageRead"]) => item.id === Number(packageId),
  );

  const validCharges = useMemo(
    () =>
      customCharges
        .filter((c) => c.description.trim() && c.unit_price && Number(c.quantity) > 0)
        .map((c) => ({
          description: c.description.trim(),
          quantity: Number(c.quantity),
          unit_price: c.unit_price,
        })),
    [customCharges],
  );
  const hasIncompleteCharge = customCharges.some(
    (c) => Boolean(c.description.trim()) !== Boolean(c.unit_price),
  );
  const missingPackage = bookMode === "package" && !packageId;
  const missingIndividual = bookMode === "individual" && bookIds.length === 0;
  const dueDateInvalid = !dueDate || dueDate < invoiceDate;

  const payload = useMemo<Schemas["InvoicePreviewRequest"]>(
    () => ({
      enrollment_id: Number(enrollmentId),
      invoice_date: invoiceDate || null,
      due_date: dueDate || null,
      monthly_fee: includeMonthly ? { month: Number(month), year: Number(year) } : null,
      paper_money: paperMoney || null,
      custom_charges: validCharges,
      books: {
        mode: bookMode,
        package_id: bookMode === "package" && packageId ? Number(packageId) : null,
        excluded_book_ids: bookMode === "package" ? excludedBookIds : [],
        book_ids: bookMode === "individual" ? bookIds : [],
      },
      notes: notes.trim() || null,
    }),
    [
      bookIds,
      bookMode,
      dueDate,
      enrollmentId,
      excludedBookIds,
      includeMonthly,
      invoiceDate,
      month,
      notes,
      packageId,
      paperMoney,
      validCharges,
      year,
    ],
  );

  const currentKey = JSON.stringify(payload);
  const canPreview =
    Boolean(enrollmentId) &&
    !hasIncompleteCharge &&
    !missingPackage &&
    !missingIndividual &&
    !dueDateInvalid &&
    (includeMonthly || Boolean(paperMoney) || validCharges.length > 0 || bookMode !== "none");

  // Live debounced 250ms preview (SYSTEM_DESIGN.md 8.4)
  useEffect(() => {
    if (!canPreview) {
      setPreview(null);
      setPreviewKey("");
      setPreviewError(null);
      return;
    }
    let active = true;
    const timer = window.setTimeout(() => {
      setPreviewBusy(true);
      setPreviewError(null);
      onPreview(payload)
        .then((res) => {
          if (!active) return;
          setPreview(res);
          setPreviewKey(currentKey);
          setPreviewError(null);
        })
        .catch((err: unknown) => {
          if (!active) return;
          setPreview(null);
          setPreviewKey("");
          setPreviewError(getFriendlyErrorMessage(err));
        })
        .finally(() => {
          if (active) setPreviewBusy(false);
        });
    }, 250);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [canPreview, currentKey, onPreview, payload]);

  const isPreviewReady = Boolean(preview && previewKey === currentKey && !previewBusy && !previewError);

  return (
    <>
    <form
      ref={formRef}
      className="card space-y-5 p-6"
      onSubmit={(event) => event.preventDefault()}
    >
      <div className="flex items-center justify-between border-b border-border-color pb-3">
        <div>
          <h2 className="text-lg font-bold">Invoice Builder</h2>
          <p className="text-xs text-text-muted">
            Live invoice preview and totals are calculated authoritatively by the backend.
          </p>
        </div>
        <button type="button" className="btn btn-ghost p-2" onClick={onCancel} aria-label="Close">
          <X className="h-4 w-4" />
        </button>
      </div>

      {failed && (
        <p className="rounded-lg border border-danger-border bg-danger-bg p-3 text-sm text-danger">
          Unable to load student options.
        </p>
      )}

      <div className="grid grid-cols-[1.45fr_1fr] gap-6">
        {/* Left column: inputs */}
        <div className="space-y-4">
          <FormSection title="1. Student & Dates">
            <div className="grid grid-cols-3 gap-3">
              <FormField label="Active student" required className="col-span-3">
                <select
                  className={inputClass}
                  required
                  disabled={loading || failed}
                  value={enrollmentId}
                  onChange={(e) => {
                    setEnrollmentId(e.target.value);
                    setBookMode("none");
                    setPackageId("");
                    setExcludedBookIds([]);
                    setBookIds([]);
                  }}
                >
                  <option value="">{loading ? "Loading students..." : "Select student"}</option>
                  {students
                    .filter((student) => student.current_enrollment_id)
                    .map((student) => (
                      <option key={student.id} value={student.current_enrollment_id ?? ""}>
                        {student.full_name} · {student.admission_no} · {student.current_class_name}{" "}
                        (Monthly: {formatMoney(student.current_monthly_fee)})
                      </option>
                    ))}
                </select>
              </FormField>

              <FormField label="Invoice date" required>
                <input
                  className={inputClass}
                  type="date"
                  required
                  value={invoiceDate}
                  onChange={(e) => setInvoiceDate(e.target.value)}
                />
              </FormField>

              <FormField
                label="Due date"
                required
                error={
                  dueDateInvalid ? "Due date must be on or after the invoice date." : undefined
                }
                hint={
                  manualDueDate === null
                    ? `Default (${defaultDueDays} days)`
                    : undefined
                }
              >
                <input
                  className={inputClass}
                  type="date"
                  required
                  min={invoiceDate || undefined}
                  value={dueDate}
                  onChange={(e) => setManualDueDate(e.target.value)}
                />
              </FormField>

              <div className="flex items-end pb-1">
                {manualDueDate !== null && (
                  <button
                    type="button"
                    className="text-xs font-semibold text-primary hover:underline"
                    onClick={() => setManualDueDate(null)}
                  >
                    Reset to default
                  </button>
                )}
              </div>
            </div>
          </FormSection>

          <FormSection title="2. Fee Lines & Custom Charges">
            <div className="grid grid-cols-3 items-end gap-3">
              <label className="checkbox-field pb-2 font-medium">
                <input
                  type="checkbox"
                  checked={includeMonthly}
                  onChange={(e) => setIncludeMonthly(e.target.checked)}
                />
                Include Monthly Fee
              </label>

              {includeMonthly && (
                <>
                  <FormField label="Billing month">
                    <select
                      className={inputClass}
                      value={month}
                      onChange={(e) => setMonth(e.target.value)}
                    >
                      {Array.from({ length: 12 }, (_, index) => (
                        <option key={index + 1} value={index + 1}>
                          {new Date(2020, index).toLocaleString("en", { month: "long" })}
                        </option>
                      ))}
                    </select>
                  </FormField>
                  <FormField label="Billing year">
                    <input
                      className={inputClass}
                      type="number"
                      min={2000}
                      max={2200}
                      value={year}
                      onChange={(e) => setYear(e.target.value)}
                    />
                  </FormField>
                </>
              )}
            </div>

            <div className="grid grid-cols-2 gap-3">
              <FormField label="Paper money (optional)">
                <MoneyInput value={paperMoney} onChange={setPaperMoney} placeholder="0.00" />
              </FormField>
              <FormField label="Notes (optional)">
                <input
                  className={inputClass}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Optional note on slip"
                />
              </FormField>
            </div>

            <div className="space-y-2 pt-1">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-text-main">
                  Other / Miscellaneous Charges
                </span>
                <button
                  type="button"
                  className="btn btn-secondary px-2.5 py-1 text-xs"
                  onClick={() =>
                    setCustomCharges((prev) => [
                      ...prev,
                      { id: Date.now() + Math.random(), description: "", quantity: "1", unit_price: "" },
                    ])
                  }
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Charge Line
                </button>
              </div>
              {customCharges.map((row) => (
                <div key={row.id} className="grid grid-cols-[1fr_5rem_9rem_auto] items-center gap-2">
                  <input
                    className={inputClass}
                    placeholder="Description (e.g. Exam / Lab / Uniform)"
                    value={row.description}
                    onChange={(e) =>
                      setCustomCharges((prev) =>
                        prev.map((r) => (r.id === row.id ? { ...r, description: e.target.value } : r)),
                      )
                    }
                  />
                  <input
                    className={inputClass}
                    type="number"
                    min={1}
                    value={row.quantity}
                    onChange={(e) =>
                      setCustomCharges((prev) =>
                        prev.map((r) => (r.id === row.id ? { ...r, quantity: e.target.value } : r)),
                      )
                    }
                    aria-label="Quantity"
                  />
                  <MoneyInput
                    value={row.unit_price}
                    onChange={(val) =>
                      setCustomCharges((prev) =>
                        prev.map((r) => (r.id === row.id ? { ...r, unit_price: val } : r)),
                      )
                    }
                    placeholder="0.00"
                  />
                  <button
                    type="button"
                    className="btn btn-ghost p-2 text-danger"
                    onClick={() => setPendingChargeRemoval(row.id)}
                    aria-label="Remove charge line"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
              {hasIncompleteCharge && (
                <p className="text-xs text-danger">
                  Complete both description and unit price for each custom charge row.
                </p>
              )}
            </div>
          </FormSection>

          <FormSection
            title="3. Course Books"
            description="All package books start checked; uncheck any book the student is not purchasing."
          >
            <div className="grid grid-cols-3 gap-3">
              {(
                [
                  { mode: "none", label: "None" },
                  { mode: "package", label: "Course package" },
                  { mode: "individual", label: "Individual books" },
                ] as const
              ).map((opt) => (
                <label
                  key={opt.mode}
                  className={`radio-field cursor-pointer rounded-lg border px-3 py-2 text-xs font-semibold ${
                    bookMode === opt.mode
                      ? "border-primary bg-primary-light/50 text-primary"
                      : "border-border-color bg-bg-card text-text-main"
                  } ${!selectedStudent ? "cursor-not-allowed opacity-50" : ""}`}
                >
                  <input
                    type="radio"
                    name="invoice-book-mode"
                    checked={bookMode === opt.mode}
                    disabled={!selectedStudent}
                    onChange={() => {
                      setBookMode(opt.mode);
                      setPackageId("");
                      setExcludedBookIds([]);
                      setBookIds([]);
                    }}
                  />
                  {opt.label}
                </label>
              ))}
            </div>

            {bookMode !== "none" && bookOptions.data && bookMode === "package" && (
              <div className="space-y-3">
                <FormField label="Course package" required>
                  <select
                    className={inputClass}
                    required
                    value={packageId}
                    onChange={(e) => {
                      setPackageId(e.target.value);
                      setExcludedBookIds([]);
                    }}
                  >
                    <option value="">Select package</option>
                    {bookOptions.data.packages.map((item: Schemas["BookPackageRead"]) => (
                      <option key={item.id} value={item.id}>
                        {item.package_name} · {formatMoney(item.package_price)}
                      </option>
                    ))}
                  </select>
                </FormField>

                {selectedPackage && (
                  <fieldset className="rounded-lg border border-border-color bg-bg-card p-3">
                    <legend className="px-1 text-xs font-bold">
                      Package books (uncheck to exclude & deduct)
                    </legend>
                    <div className="mt-1 grid grid-cols-2 gap-2">
                      {selectedPackage.items.map((item: Schemas["BookPackageRead"]["items"][number]) => {
                        const isIncluded = !excludedBookIds.includes(item.book_id);
                        return (
                          <label
                            key={item.book_id}
                            className={`checkbox-field rounded-md border px-2.5 py-2 ${
                              isIncluded
                                ? "border-border-color bg-bg-inset"
                                : "border-dashed border-warning-border bg-warning-bg/40 text-text-muted"
                            }`}
                          >
                            <input
                              type="checkbox"
                              checked={isIncluded}
                              onChange={(e) => {
                                const checked = e.target.checked;
                                setExcludedBookIds((current) =>
                                  checked
                                    ? current.filter((id) => id !== item.book_id)
                                    : [...current, item.book_id],
                                );
                              }}
                            />
                            <span className={isIncluded ? "font-medium" : "line-through"}>
                              {item.book_name}
                            </span>
                            <span className="ms-auto text-xs text-text-muted">
                              {isIncluded
                                ? formatMoney(item.individual_price)
                                : `-${formatMoney(item.individual_price)}`}
                            </span>
                          </label>
                        );
                      })}
                    </div>
                  </fieldset>
                )}
              </div>
            )}

            {bookMode === "individual" && bookOptions.data && (
              <fieldset className="rounded-lg border border-border-color bg-bg-card p-3">
                <legend className="px-1 text-xs font-bold">Select individual books</legend>
                <div className="mt-1 grid grid-cols-2 gap-2">
                  {bookOptions.data.books.map((item: Schemas["BookRead"]) => (
                    <label
                      key={item.id}
                      className="checkbox-field rounded-md border border-border-color bg-bg-inset px-2.5 py-2"
                    >
                      <input
                        type="checkbox"
                        checked={bookIds.includes(item.id)}
                        onChange={(e) =>
                          setBookIds((current) =>
                            e.target.checked
                              ? [...current, item.id]
                              : current.filter((id) => id !== item.id),
                          )
                        }
                      />
                      <span>{item.book_name}</span>
                      <span className="ms-auto text-xs text-text-muted">
                        {formatMoney(item.individual_price)}
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>
            )}
          </FormSection>
        </div>

        {/* Right column: live preview */}
        <div className="flex flex-col justify-between rounded-xl border border-border-color bg-bg-inset p-5">
          <div className="space-y-4">
            <div className="flex items-center justify-between border-b border-border-color pb-2.5">
              <h3 className="text-sm font-bold text-text-main">Live Server Preview</h3>
              {previewBusy && <span className="text-xs text-primary">Calculating...</span>}
            </div>

            {previewError && (
              <div
                role="alert"
                className="rounded-lg border border-danger-border bg-danger-bg p-3 text-xs font-medium text-danger"
              >
                {previewError}
              </div>
            )}

            {!canPreview && !previewError && (
              <p className="text-xs text-text-muted">
                Select a student and add at least one fee category or book selection to see the
                server-calculated breakdown.
              </p>
            )}

            {preview && (
              <div className="space-y-3">
                {preview.warnings.map((w, idx) => (
                  <p
                    key={`${w}-${idx}`}
                    className="rounded-md border border-warning-border bg-warning-bg px-3 py-2 text-xs text-warning"
                  >
                    Warning: {w}
                  </p>
                ))}

                <div className="space-y-2 rounded-lg bg-bg-card p-3">
                  {preview.lines.map((line, index) => (
                    <div
                      key={`${line.fee_type_code}-${index}`}
                      className="flex justify-between gap-3 border-b border-border-color/60 pb-2 text-xs last:border-b-0 last:pb-0"
                    >
                      <div>
                        <span className="font-semibold text-text-main">{line.description}</span>
                        <span className="block text-[11px] text-text-muted">
                          Qty {line.quantity} × {formatMoney(line.unit_price)}
                        </span>
                      </div>
                      <MoneyText value={line.amount} className="font-semibold" />
                    </div>
                  ))}
                </div>

                {preview.book_breakdown.mode === "package" && (
                  <div className="rounded-lg border border-border-color bg-bg-card p-3 text-xs">
                    <p className="font-bold text-text-main">Package Breakdown</p>
                    <div className="mt-1.5 space-y-1 text-text-secondary">
                      <div className="flex justify-between">
                        <span>List price</span>
                        <MoneyText value={preview.book_breakdown.list_price} />
                      </div>
                      <div className="flex justify-between">
                        <span>Excluded deductions ({(preview.book_breakdown.exclusions ?? []).length})</span>
                        <span>-{formatMoney(preview.book_breakdown.deductions)}</span>
                      </div>
                      <div className="flex justify-between border-t border-border-color pt-1 font-semibold text-text-main">
                        <span>Final package charge</span>
                        <MoneyText value={preview.book_breakdown.final_charge} />
                      </div>
                    </div>
                  </div>
                )}

                <div className="flex items-center justify-between border-t border-border-color pt-3">
                  <div>
                    <span className="text-sm font-bold">Total Payable</span>
                    <span className="block text-[11px] text-text-muted">
                      Due {formatDate(preview.due_date)}
                    </span>
                  </div>
                  <MoneyText value={preview.total_amount} className="text-xl font-extrabold text-primary" />
                </div>
              </div>
            )}
          </div>

          <div className="mt-6 flex flex-col gap-2 border-t border-border-color pt-4">
            <button
              type="button"
              className="btn btn-primary w-full justify-center px-4 py-2.5 text-sm"
              disabled={savePending || !isPreviewReady}
              onClick={() => {
                if (formRef.current?.reportValidity()) void onSave(payload, true);
              }}
            >
              {savePending ? "Processing..." : "Save & Issue Invoice"}
            </button>
            <div className="flex gap-2">
              <button
                type="button"
                className="btn btn-secondary flex-1 justify-center px-4 py-2 text-sm"
                disabled={savePending || !isPreviewReady}
                onClick={() => {
                  if (formRef.current?.reportValidity()) void onSave(payload, false);
                }}
              >
                Save as Draft
              </button>
              <button
                type="button"
                className="btn btn-secondary px-4 py-2 text-sm"
                onClick={onCancel}
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      </div>
    </form>
    <ConfirmDialog
      open={pendingChargeRemoval !== null}
      title="Remove charge line?"
      description="This custom charge will be removed from the invoice."
      confirmLabel="Remove line"
      cancelLabel="Keep line"
      danger
      onCancel={() => setPendingChargeRemoval(null)}
      onConfirm={() => {
        if (pendingChargeRemoval) {
          setCustomCharges((prev) => prev.filter((row) => row.id !== pendingChargeRemoval));
        }
        setPendingChargeRemoval(null);
      }}
    />
    </>
  );
}

function FeeTypeForm({
  feeType,
  pending,
  onCancel,
  onSubmit,
}: {
  feeType: Schemas["FeeTypeRead"] | null;
  pending: boolean;
  onCancel: () => void;
  onSubmit: (payload: Schemas["FeeTypeCreate"] | Schemas["FeeTypeUpdate"]) => Promise<void>;
}) {
  const [name, setName] = useState(feeType?.name ?? "");
  const [code, setCode] = useState(feeType?.code ?? "");
  const [frequency, setFrequency] = useState<Schemas["FeeTypeCreate"]["frequency"]>(
    feeType?.frequency ?? "ad_hoc",
  );
  return (
    <form
      className="card space-y-4 p-6"
      onSubmit={(event) => {
        event.preventDefault();
        if (feeType) void onSubmit({ name: name.trim(), frequency, is_active: feeType.is_active });
        else void onSubmit({ name: name.trim(), code: code.trim().toUpperCase(), frequency });
      }}
    >
      <div className="flex items-center justify-between border-b border-border-color pb-3">
        <h2 className="text-lg font-bold">{feeType ? "Edit fee type" : "Create fee type"}</h2>
        <button type="button" className="btn btn-ghost p-2" onClick={onCancel} aria-label="Close">
          <X className="h-4 w-4" />
        </button>
      </div>
      <div className="grid grid-cols-3 gap-4">
        <FormField label="Fee name" required>
          <input
            className={inputClass}
            required
            maxLength={100}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </FormField>
        {!feeType && (
          <FormField label="Code" required hint="Uppercase letters/digits/underscore">
            <input
              className={inputClass}
              required
              minLength={2}
              maxLength={30}
              pattern="[A-Za-z0-9_]+"
              value={code}
              onChange={(e) => setCode(e.target.value.toUpperCase())}
              placeholder="EXAM_FEE"
            />
          </FormField>
        )}
        <FormField label="Frequency" required>
          <select
            className={inputClass}
            value={frequency}
            onChange={(e) => setFrequency(e.target.value as typeof frequency)}
          >
            <option value="once">Once</option>
            <option value="monthly">Monthly</option>
            <option value="yearly">Yearly</option>
            <option value="ad_hoc">As required</option>
          </select>
        </FormField>
      </div>
      <div className="flex justify-end gap-2">
        <button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onCancel}>
          Cancel
        </button>
        <button type="submit" className="btn btn-primary px-5 py-2 text-sm" disabled={pending}>
          {pending ? "Saving..." : feeType ? "Save fee type" : "Create fee type"}
        </button>
      </div>
    </form>
  );
}
