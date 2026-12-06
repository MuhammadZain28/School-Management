import { useState } from "react";
import { useToast } from "../../components/ToastProvider";
import { ErrorState, FormField, inputClass, LoadingState, PageHeading } from "../../components/CrudUI";
import { getFriendlyErrorMessage } from "../../lib/errors";
import { useSettingsQuery, useTriggerBackupMutation, useUpdateSettingsMutation } from "./api";
import type { Schemas } from "../../lib/api";

export function SettingsPage() {
  const settings = useSettingsQuery();
  const update = useUpdateSettingsMutation();
  const backup = useTriggerBackupMutation();
  const toast = useToast();
  if (settings.isLoading) return <LoadingState label="Loading school settings..." />;
  if (settings.isError || !settings.data) return <ErrorState label="Unable to load settings. Check the backend connection and try again." />;

  return (
    <div className="space-y-5">
      <PageHeading title="Settings & backup" description="Configure school details, attendance rules, printed documents, and local backups." />
      <SettingsForm key={settings.data.school_profile.name + settings.data.school_timezone} settings={settings.data} pending={update.isPending} onSave={async (payload) => {
        try {
          await update.mutateAsync(payload);
          toast.pushToast("success", "School settings saved.");
        } catch (error) {
          toast.pushToast("error", getFriendlyErrorMessage(error));
        }
      }} />
      <section className="card flex flex-wrap items-center justify-between gap-4 p-5">
        <div><h2 className="text-lg font-bold">Create database backup</h2><p className="text-sm text-text-secondary">Write a backup to the configured backup folder.</p></div>
        <button type="button" className="btn btn-primary px-4 py-2 text-sm" disabled={backup.isPending} onClick={async () => {
          try {
            const result = await backup.mutateAsync();
            toast.pushToast("success", `Backup created: ${result.filename}`);
          } catch (error) {
            toast.pushToast("error", getFriendlyErrorMessage(error));
          }
        }}>{backup.isPending ? "Creating backup..." : "Create backup"}</button>
      </section>
    </div>
  );
}

function SettingsForm({ settings, pending, onSave }: {
  settings: Schemas["AppSettingsRead"];
  pending: boolean;
  onSave: (payload: Schemas["AppSettingsUpdate"]) => Promise<void>;
}) {
  const [profile, setProfile] = useState(settings.school_profile);
  const [timezone, setTimezone] = useState(settings.school_timezone);
  const [dueDays, setDueDays] = useState(String(settings.fees_default_due_days));
  const [invoicePaper, setInvoicePaper] = useState(settings.print_invoice.paper);
  const [invoiceHeader, setInvoiceHeader] = useState(settings.print_invoice.header_note);
  const [invoiceFooter, setInvoiceFooter] = useState(settings.print_invoice.footer_note);
  const [receiptPaper, setReceiptPaper] = useState(settings.print_receipt.paper);
  const [receiptFooter, setReceiptFooter] = useState(settings.print_receipt.footer_note);
  const [lateAsPresent, setLateAsPresent] = useState(settings.attendance_count_late_as_present);
  const [leaveAsAbsent, setLeaveAsAbsent] = useState(settings.attendance_leave_counts_as_absence);
  const [futureAttendance, setFutureAttendance] = useState(settings.attendance_allow_future_dates);
  const [backupFolder, setBackupFolder] = useState(settings.backup_folder);
  const [backupDays, setBackupDays] = useState(String(settings.backup_keep_days));

  return (
    <form className="space-y-5" onSubmit={(event) => {
      event.preventDefault();
      void onSave({
        school_profile: profile,
        school_timezone: timezone,
        fees_default_due_days: Number(dueDays),
        print_invoice: { paper: invoicePaper, header_note: invoiceHeader, footer_note: invoiceFooter, copies: settings.print_invoice.copies ?? ["office", "student"] },
        print_receipt: { paper: receiptPaper, footer_note: receiptFooter },
        attendance_count_late_as_present: lateAsPresent,
        attendance_leave_counts_as_absence: leaveAsAbsent,
        attendance_allow_future_dates: futureAttendance,
        backup_folder: backupFolder,
        backup_keep_days: Number(backupDays),
      });
    }}>
      <section className="card space-y-4 p-5">
        <h2 className="text-lg font-bold">School profile</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <FormField label="School name"><input className={inputClass} required maxLength={150} value={profile.name} onChange={(e) => setProfile((current) => ({ ...current, name: e.target.value }))} /></FormField>
          <FormField label="Phone"><input className={inputClass} value={profile.phone} onChange={(e) => setProfile((current) => ({ ...current, phone: e.target.value }))} /></FormField>
          <FormField label="Email"><input className={inputClass} type="email" value={profile.email} onChange={(e) => setProfile((current) => ({ ...current, email: e.target.value }))} /></FormField>
          <FormField label="Timezone"><input className={inputClass} required value={timezone} onChange={(e) => setTimezone(e.target.value)} placeholder="Asia/Karachi" /></FormField>
          <FormField label="Default invoice due days"><input className={inputClass} type="number" min={0} max={365} value={dueDays} onChange={(e) => setDueDays(e.target.value)} /></FormField>
          <FormField label="Address" className="sm:col-span-2 lg:col-span-3"><textarea className={`${inputClass} h-20 py-2`} value={profile.address} onChange={(e) => setProfile((current) => ({ ...current, address: e.target.value }))} /></FormField>
        </div>
      </section>
      <section className="card space-y-4 p-5">
        <h2 className="text-lg font-bold">Attendance rules</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <label className="checkbox-field"><input type="checkbox" checked={lateAsPresent} onChange={(e) => setLateAsPresent(e.target.checked)} />Count late as present</label>
          <label className="checkbox-field"><input type="checkbox" checked={leaveAsAbsent} onChange={(e) => setLeaveAsAbsent(e.target.checked)} />Count leave as absence</label>
          <label className="checkbox-field"><input type="checkbox" checked={futureAttendance} onChange={(e) => setFutureAttendance(e.target.checked)} />Allow future attendance dates</label>
        </div>
      </section>
      <section className="card space-y-4 p-5">
        <h2 className="text-lg font-bold">Printed documents</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <FormField label="Invoice paper size"><select className={inputClass} value={invoicePaper} onChange={(e) => setInvoicePaper(e.target.value as typeof invoicePaper)}><option value="A4">A4</option><option value="A5">A5</option><option value="80mm">80 mm</option></select></FormField>
          <FormField label="Receipt paper size"><select className={inputClass} value={receiptPaper} onChange={(e) => setReceiptPaper(e.target.value as typeof receiptPaper)}><option value="A4">A4</option><option value="A5">A5</option><option value="80mm">80 mm</option></select></FormField>
          <FormField label="Invoice header note"><input className={inputClass} value={invoiceHeader} onChange={(e) => setInvoiceHeader(e.target.value)} /></FormField>
          <FormField label="Invoice footer note"><input className={inputClass} value={invoiceFooter} onChange={(e) => setInvoiceFooter(e.target.value)} /></FormField>
          <FormField label="Receipt footer note"><input className={inputClass} value={receiptFooter} onChange={(e) => setReceiptFooter(e.target.value)} /></FormField>
        </div>
      </section>
      <section className="card space-y-4 p-5">
        <h2 className="text-lg font-bold">Backup retention</h2>
        <div className="grid gap-3 sm:grid-cols-2">
          <FormField label="Backup folder"><input className={inputClass} required maxLength={500} value={backupFolder} onChange={(e) => setBackupFolder(e.target.value)} /></FormField>
          <FormField label="Keep backups for (days)"><input className={inputClass} type="number" min={1} max={3650} value={backupDays} onChange={(e) => setBackupDays(e.target.value)} /></FormField>
        </div>
      </section>
      <div className="flex justify-end"><button type="submit" className="btn btn-primary px-5 py-2.5 text-sm" disabled={pending}>{pending ? "Saving..." : "Save settings"}</button></div>
    </form>
  );
}
