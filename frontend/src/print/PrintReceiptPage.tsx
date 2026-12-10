import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Printer } from "lucide-react";
import type { Schemas } from "../lib/api";
import { usePaymentDetailQuery } from "../features/fees/api";
import { useSettingsQuery } from "../features/settings/api";
import { formatDateTime, formatMoney } from "../lib/format";
import { LoadingState, ErrorState } from "../components/CrudUI";
import "./print.css";

export function PrintReceiptPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const paymentId = Number(id);
  const detail = usePaymentDetailQuery(Number.isFinite(paymentId) ? paymentId : null);
  const settings = useSettingsQuery();

  if (detail.isLoading || settings.isLoading) return <LoadingState label="Preparing receipt..." />;
  if (detail.isError || !detail.data || !settings.data) {
    return <ErrorState label="Unable to load receipt for printing." />;
  }

  const { payment, invoice } = detail.data;
  const printCfg = settings.data.print_receipt;
  const profile = settings.data.school_profile;
  const paperClass =
    printCfg.paper === "80mm" ? "paper-80mm" : printCfg.paper === "A4" ? "paper-a4" : "paper-a5";

  return (
    <div className="min-h-screen bg-bg-main p-6">
      <style>{`@page { size: ${printCfg.paper === "80mm" ? "80mm auto" : printCfg.paper}; margin: 8mm; }`}</style>
      <div className="no-print mx-auto mb-4 flex max-w-3xl items-center justify-between">
        <button type="button" className="btn btn-secondary px-3 py-2 text-xs" onClick={() => navigate(-1)}>
          <ArrowLeft className="h-4 w-4" />
          Back
        </button>
        <div className="flex items-center gap-2">
          <span className="text-xs text-text-muted">Paper: {printCfg.paper}</span>
          <button type="button" className="btn btn-primary px-4 py-2 text-xs" onClick={() => window.print()}>
            <Printer className="h-4 w-4" />
            Print Receipt
          </button>
        </div>
      </div>

      <div className={`print-sheet mx-auto space-y-4 bg-white p-6 text-black shadow-md ${paperClass}`}>
        <header className="border-b border-gray-300 pb-3 text-center">
          <h1 className="text-base font-bold text-black">{profile.name}</h1>
          {profile.address && <p className="text-xs text-gray-700">{profile.address}</p>}
          {profile.phone && <p className="text-xs text-gray-700">Phone: {profile.phone}</p>}
          <p className="mt-2 text-sm font-bold uppercase tracking-wide">Payment Receipt</p>
        </header>

        <div className="grid grid-cols-2 gap-2 text-xs">
          <div>
            <p><strong>Receipt No:</strong> {payment.receipt_no}</p>
            <p><strong>Invoice No:</strong> {invoice.invoice_no}</p>
            <p><strong>Method:</strong> {payment.payment_method.replace(/_/g, " ").toUpperCase()}</p>
          </div>
          <div className="text-right">
            <p><strong>Date:</strong> {formatDateTime(payment.payment_date)}</p>
            <p><strong>Student:</strong> {invoice.student_name}</p>
            <p><strong>Adm No:</strong> {invoice.admission_no} · {invoice.class_name}</p>
          </div>
        </div>

        <table className="w-full border-collapse text-xs">
          <thead>
            <tr className="border-y border-gray-400 bg-gray-100">
              <th className="py-1.5 text-left">Fee Line</th>
              <th className="py-1.5 text-right">Amount</th>
            </tr>
          </thead>
          <tbody>
            {invoice.items.map((item: Schemas["InvoiceItemRead"]) => (
              <tr key={item.id} className="border-b border-gray-200">
                <td className="py-1.5">{item.description} × {item.quantity}</td>
                <td className="py-1.5 text-right">{formatMoney(item.amount)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="border-t-2 border-gray-700 font-bold">
              <td className="py-2 text-right">Amount Paid (Full)</td>
              <td className="py-2 text-right">{formatMoney(payment.amount_paid)}</td>
            </tr>
          </tfoot>
        </table>

        {printCfg.footer_note && (
          <p className="pt-2 text-center text-[11px] text-gray-700">{printCfg.footer_note}</p>
        )}
      </div>
    </div>
  );
}
