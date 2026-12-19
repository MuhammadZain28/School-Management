import { useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Printer } from "lucide-react";
import type { Schemas } from "../lib/api";
import { useInvoiceDetailQuery } from "../features/fees/api";
import { useSettingsQuery } from "../features/settings/api";
import { formatDate, formatMoney } from "../lib/format";
import { LoadingState, ErrorState } from "../components/CrudUI";
import "./print.css";

export function PrintInvoicePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const invoiceId = Number(id);
  const invoice = useInvoiceDetailQuery(Number.isFinite(invoiceId) ? invoiceId : null);
  const settings = useSettingsQuery();

  if (invoice.isLoading || settings.isLoading) return <LoadingState label="Preparing invoice..." />;
  if (invoice.isError || !invoice.data || !settings.data) {
    return <ErrorState label="Unable to load invoice for printing." />;
  }

  const inv = invoice.data;
  const printCfg = settings.data.print_invoice;
  const profile = settings.data.school_profile;
  const paperClass =
    printCfg.paper === "80mm" ? "paper-80mm" : printCfg.paper === "A4" ? "paper-a4" : "paper-a5";
  const copies = printCfg.copies?.length ? printCfg.copies : ["office", "student"];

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
            Print Fee Slip
          </button>
        </div>
      </div>

      <div className={`print-sheet mx-auto space-y-6 bg-white p-6 text-black shadow-md ${paperClass}`}>
        {copies.map((copyLabel: string, idx: number) => (
          <section
            key={copyLabel}
            className={`${idx > 0 ? "border-t-2 border-dashed border-gray-400 pt-5" : ""} space-y-3`}
          >
            <header className="flex items-start justify-between border-b border-gray-300 pb-2">
              <div>
                <h1 className="text-base font-bold text-black">{profile.name}</h1>
                {profile.address && <p className="text-xs text-gray-700">{profile.address}</p>}
                {profile.phone && <p className="text-xs text-gray-700">Phone: {profile.phone}</p>}
                {printCfg.header_note && (
                  <p className="mt-1 text-xs italic text-gray-700">{printCfg.header_note}</p>
                )}
              </div>
              <div className="text-right">
                <span className="inline-block rounded border border-gray-700 px-2 py-0.5 text-[10px] font-bold uppercase">
                  {copyLabel} Copy
                </span>
                <p className="mt-1 text-xs font-bold">Fee Slip: {inv.invoice_no}</p>
                <p className="text-xs">Status: {inv.status.toUpperCase()}</p>
              </div>
            </header>

            <div className="grid grid-cols-2 gap-2 text-xs">
              <div>
                <p><strong>Student:</strong> {inv.student_name}</p>
                <p><strong>Father:</strong> {inv.father_name}</p>
                <p><strong>Admission No:</strong> {inv.admission_no}</p>
                {inv.roll_number != null && <p><strong>Roll No:</strong> {inv.roll_number}</p>}
              </div>
              <div className="text-right">
                <p><strong>Class:</strong> {inv.class_name} ({inv.year_name})</p>
                <p><strong>Invoice Date:</strong> {formatDate(inv.invoice_date)}</p>
                <p><strong>Due Date:</strong> {formatDate(inv.due_date)}</p>
              </div>
            </div>

            <table className="w-full border-collapse text-xs">
              <thead>
                <tr className="border-y border-gray-400 bg-gray-100">
                  <th className="py-1.5 text-left">Description</th>
                  <th className="py-1.5 text-right">Qty</th>
                  <th className="py-1.5 text-right">Amount</th>
                </tr>
              </thead>
              <tbody>
                {inv.items.map((item: Schemas["InvoiceItemRead"]) => (
                  <tr key={item.id} className="border-b border-gray-200">
                    <td className="py-1.5">
                      <span>{item.description}</span>
                      {item.list_price && (
                        <span className="block text-[10px] text-gray-600">
                          Package List: {formatMoney(item.list_price)}
                          {(item.excluded_books ?? []).length > 0
                            ? ` | Excluded: ${(item.excluded_books ?? []).map((e: Schemas["ExcludedBookRead"]) => `${e.book_name} (-${formatMoney(e.deducted_amount)})`).join(", ")}`
                            : ""}
                        </span>
                      )}
                    </td>
                    <td className="py-1.5 text-right">{item.quantity}</td>
                    <td className="py-1.5 text-right font-semibold">{formatMoney(item.amount)}</td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr className="border-t-2 border-gray-700 font-bold">
                  <td colSpan={2} className="py-2 text-right">Total Payable</td>
                  <td className="py-2 text-right">{formatMoney(inv.total_amount)}</td>
                </tr>
              </tfoot>
            </table>

            {printCfg.footer_note && (
              <p className="pt-1 text-center text-[11px] text-gray-700">{printCfg.footer_note}</p>
            )}
          </section>
        ))}
      </div>
    </div>
  );
}
