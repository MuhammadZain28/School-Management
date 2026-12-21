import { useEffect, useState } from "react";
import { Database, FolderOpen, Mic, RefreshCw, SlidersHorizontal, ListOrdered, HardDrive } from "lucide-react";
import { relaunch } from "@tauri-apps/plugin-process";
import { useToast } from "../../components/ToastProvider";
import { checkForUpdate, installAvailableUpdate } from "../../components/UpdaterCheck";
import {
  ErrorState,
  FormField,
  FormSection,
  inputClass,
  LoadingState,
  PageHeading,
} from "../../components/CrudUI";
import { getFriendlyErrorMessage } from "../../lib/errors";
import { getDatabaseUrl, openBackupFolder, setDatabaseUrl } from "../../lib/tauri";
import {
  useNumberSequencesQuery,
  useSettingsQuery,
  useTriggerBackupMutation,
  useUpdateNumberSequenceMutation,
  useUpdateSettingsMutation,
  useUpdateVoiceSettingsMutation,
  useVoiceSettingsQuery,
} from "./api";
import { useVoiceCatalogueQuery } from "../voice/api";
import type { Schemas } from "../../lib/api";

export function SettingsPage() {
  const [activeTab, setActiveTab] = useState("general");
  const settings = useSettingsQuery();
  const voiceSettings = useVoiceSettingsQuery();
  const sequences = useNumberSequencesQuery();
  const voiceCatalogue = useVoiceCatalogueQuery();
  const update = useUpdateSettingsMutation();
  const updateVoice = useUpdateVoiceSettingsMutation();
  const backup = useTriggerBackupMutation();
  const toast = useToast();
  if (settings.isLoading) return <LoadingState label="Loading school settings..." />;
  if (settings.isError || !settings.data)
    return (
      <ErrorState label="Unable to load settings. Check the backend connection and try again." />
    );

  const voiceEnabled = voiceSettings.data?.enabled ?? settings.data.voice.enabled;
  const tabs = [
    { id: "general", label: "General", icon: SlidersHorizontal },
    { id: "voice", label: "Voice", icon: Mic },
    { id: "sequences", label: "Number sequences", icon: ListOrdered },
    { id: "database", label: "Database", icon: Database },
    { id: "backup", label: "Backup", icon: HardDrive },
    { id: "updates", label: "Updates", icon: RefreshCw },
  ];

  return (
    <div className="space-y-5">
      <PageHeading
        title="Settings"
        description="Configure the application, database connection, voice assistant, and local backups."
      />
      <div className="flex flex-wrap gap-2 border-b border-border-color pb-3">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              type="button"
              className={`btn px-3 py-2 text-sm ${activeTab === tab.id ? "btn-primary" : "btn-secondary"}`}
              onClick={() => setActiveTab(tab.id)}
            >
              <Icon className="h-4 w-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {activeTab === "general" && (
        <SettingsForm
          key={settings.data.school_profile.name + settings.data.school_timezone}
          settings={settings.data}
          pending={update.isPending}
          onSave={async (payload) => {
            try {
              await update.mutateAsync(payload);
              toast.pushToast("success", "School settings saved.");
            } catch (error) {
              toast.pushToast("error", getFriendlyErrorMessage(error));
            }
          }}
        />
      )}

      {activeTab === "voice" && (
        <div className="space-y-5">
          <FormSection
            title="Voice assistant (Fixed English Command Catalogue)"
            description="Speech capture stays off until explicitly activated from the header or Voice Assistant panel. Audio and transcripts are never stored."
          >
            <div className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary-light text-primary">
                  <Mic className="h-5 w-5" />
                </span>
                <div>
                  <p className="font-semibold">Fixed-command voice navigation &amp; admission entry</p>
                  <p className="text-xs text-text-muted">
                    Catalogue: {voiceSettings.data?.command_catalog ?? settings.data.voice.command_catalog}
                    {" · "}Audio stored: No · Consequential actions require confirmation
                  </p>
                </div>
              </div>
              <label className="checkbox-field cursor-pointer">
                <input
                  type="checkbox"
                  checked={voiceEnabled}
                  disabled={updateVoice.isPending}
                  onChange={async (e) => {
                    try {
                      await updateVoice.mutateAsync({ enabled: e.target.checked });
                      toast.pushToast("success", e.target.checked ? "Voice Assistant enabled." : "Voice Assistant disabled.");
                    } catch (error) {
                      toast.pushToast("error", getFriendlyErrorMessage(error));
                    }
                  }}
                />
                {voiceEnabled ? "Enabled" : "Disabled"}
              </label>
            </div>
          </FormSection>
          <VoiceCommandCatalogueSection
            catalogue={voiceCatalogue.data}
            loading={voiceCatalogue.isLoading}
            error={voiceCatalogue.isError}
          />
        </div>
      )}

      {activeTab === "sequences" && sequences.data && sequences.data.length > 0 && (
        <NumberSequencesSection sequences={sequences.data} />
      )}

      {activeTab === "database" && <DatabaseSettingsTab />}
      {activeTab === "updates" && <UpdatesSettingsTab />}

      {activeTab === "backup" && (
        <FormSection
          title="Create database backup"
          description="Write a verified backup to the configured local folder."
          actions={
            <div className="flex gap-2">
              <button type="button" className="btn btn-secondary px-3 py-2 text-sm" onClick={() => void openBackupFolder(settings.data?.backup_folder)}>
                <FolderOpen className="h-4 w-4" />
                Open backup folder
              </button>
              <button
                type="button"
                className="btn btn-primary px-4 py-2 text-sm"
                disabled={backup.isPending}
                onClick={async () => {
                  try {
                    const result = await backup.mutateAsync();
                    toast.pushToast("success", `Backup created: ${result.filename}`);
                  } catch (error) {
                    toast.pushToast("error", getFriendlyErrorMessage(error));
                  }
                }}
              >
                {backup.isPending ? "Creating backup..." : "Create backup"}
              </button>
            </div>
          }
        >
          <p className="text-sm text-text-secondary">
            Target folder: <code className="font-mono text-xs">{settings.data.backup_folder}</code>
          </p>
        </FormSection>
      )}
    </div>
  );
}

function DatabaseSettingsTab() {
  const [databaseUrl, setDatabaseUrlValue] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const toast = useToast();

  useEffect(() => {
    void getDatabaseUrl()
      .then(setDatabaseUrlValue)
      .catch((error) => toast.pushToast("error", getFriendlyErrorMessage(error)))
      .finally(() => setLoading(false));
  }, [toast]);

  return (
    <FormSection
      title="Database connection"
      description="Set the PostgreSQL connection used by the desktop backend. The application must restart after saving."
    >
      {loading ? (
        <LoadingState label="Loading database configuration..." />
      ) : (
        <form
          className="space-y-3"
          onSubmit={async (event) => {
            event.preventDefault();
          }}
        >
          <FormField label="PostgreSQL connection URL" required>
            <input
              className={inputClass}
              required
              value={databaseUrl}
              onChange={(event) => setDatabaseUrlValue(event.target.value)}
              placeholder="postgresql://user:password@host:5432/database"
            />
          </FormField>
          <p className="text-xs text-text-muted">
            Environment variable SCHOOL_DATABASE_URL takes precedence over this setting.
          </p>
          <div className="flex justify-end">
            <button
              type="button"
              className="btn btn-primary px-4 py-2 text-sm"
              disabled={saving || !databaseUrl.trim()}
              onClick={async () => {
                setSaving(true);
                try {
                  await setDatabaseUrl(databaseUrl);
                  toast.pushToast("success", "Database connection saved. Restarting...");
                  await relaunch();
                } catch (error) {
                  toast.pushToast("error", getFriendlyErrorMessage(error));
                } finally {
                  setSaving(false);
                }
              }}
            >
              {saving ? "Saving..." : "Save & restart"}
            </button>
          </div>
        </form>
      )}
    </FormSection>
  );
}

const VOICE_GROUP_LABELS: Record<string, string> = {
  navigation: "Navigation",
  admission: "Student admission",
  class: "Class selection",
  form: "Form and session controls",
  voice: "Voice controls",
  attendance: "Attendance",
  fees: "Fees",
  reports: "Reports",
};

function VoiceCommandCatalogueSection({
  catalogue,
  loading,
  error,
}: {
  catalogue?: Schemas["VoiceCommandCatalogItem"][];
  loading: boolean;
  error: boolean;
}) {
  if (loading) return <LoadingState label="Loading voice commands..." />;
  if (error) return <ErrorState label="Unable to load the voice command catalogue." />;

  const groups = new Map<string, Schemas["VoiceCommandCatalogItem"][]>();
  for (const item of catalogue ?? []) {
    const items = groups.get(item.group) ?? [];
    items.push(item);
    groups.set(item.group, items);
  }

  return (
    <FormSection
      title="Supported voice commands"
      description="Fixed canonical phrases recognized by the Voice Assistant."
    >
      {groups.size === 0 ? (
        <p className="text-sm text-text-muted">No voice commands are available.</p>
      ) : (
        <div className="max-h-[34rem] space-y-5 overflow-y-auto pe-2">
          {[...groups.entries()].map(([group, items]) => (
            <section key={group} className="space-y-2">
              <h3 className="text-sm font-bold uppercase tracking-wide text-text-muted">
                {VOICE_GROUP_LABELS[group] ?? group}
              </h3>
              <div className="divide-y divide-border-color rounded-lg border border-border-color">
                {items.map((item) => (
                  <details key={item.command_name} className="group px-3 py-2">
                    <summary className="cursor-pointer list-none">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <p className="font-semibold text-primary">"{item.canonical_phrase}"</p>
                          <p className="text-xs text-text-secondary">{item.description}</p>
                        </div>
                        {item.requires_confirmation && (
                          <span className="shrink-0 rounded-full bg-amber-100 px-2 py-1 text-[11px] font-semibold text-amber-800">
                            Confirmation required
                          </span>
                        )}
                      </div>
                    </summary>
                    {item.aliases.length > 0 && (
                      <p className="mt-2 text-xs text-text-muted">
                        <span className="font-semibold">Aliases:</span>{" "}
                        {item.aliases.map((alias) => `"${alias}"`).join(", ")}
                      </p>
                    )}
                  </details>
                ))}
              </div>
            </section>
          ))}
        </div>
      )}
    </FormSection>
  );
}

function UpdatesSettingsTab() {
  const [checking, setChecking] = useState(false);
  const [installing, setInstalling] = useState(false);
  const [status, setStatus] = useState("Updates have not been checked in Settings.");
  const toast = useToast();

  return (
    <FormSection
      title="Application updates"
      description="Check the configured GitHub release channel for signed desktop updates."
      actions={
        <button
          type="button"
          className="btn btn-secondary px-3 py-2 text-sm"
          disabled={checking || installing}
          onClick={async () => {
            setChecking(true);
            try {
              const result = await checkForUpdate();
              setStatus(result.available ? `Version ${result.version} is available.` : "This application is up to date.");
            } catch (error) {
              const message = getFriendlyErrorMessage(error);
              setStatus(message);
              toast.pushToast("error", message);
            } finally {
              setChecking(false);
            }
          }}
        >
          <RefreshCw className={`h-4 w-4 ${checking ? "animate-spin" : ""}`} />
          {checking ? "Checking..." : "Check for updates"}
        </button>
      }
    >
      <div className="space-y-3">
        <p className="text-sm text-text-secondary">{status}</p>
        <button
          type="button"
          className="btn btn-primary px-4 py-2 text-sm"
          disabled={checking || installing}
          onClick={async () => {
            if (!window.confirm("Download and install the available update now?")) return;
            setInstalling(true);
            try {
              await installAvailableUpdate();
            } catch (error) {
              const message = getFriendlyErrorMessage(error);
              setStatus(message);
              toast.pushToast("error", message);
              setInstalling(false);
            }
          }}
        >
          {installing ? "Installing..." : "Download & install update"}
        </button>
      </div>
    </FormSection>
  );
}

function NumberSequencesSection({ sequences }: { sequences: Schemas["NumberSequenceRead"][] }) {
  return (
    <FormSection
      title="Number sequences"
      description="Customize prefixes and formatting for admission, invoice, receipt, and teacher numbers. Sequence counters never reuse old numbers."
    >
      <div className="space-y-3">
        {sequences.map((seq) => (
          <SequenceRow key={seq.key} seq={seq} />
        ))}
      </div>
    </FormSection>
  );
}

function SequenceRow({ seq }: { seq: Schemas["NumberSequenceRead"] }) {
  const [prefix, setPrefix] = useState(seq.prefix);
  const [padding, setPadding] = useState(String(seq.padding));
  const [includeYear, setIncludeYear] = useState(seq.include_year);
  const [resetYearly, setResetYearly] = useState(seq.reset_yearly);
  const update = useUpdateNumberSequenceMutation();
  const toast = useToast();

  return (
    <form
      className="grid grid-cols-[10rem_1fr_7rem_auto_auto_auto] items-end gap-3 rounded-lg border border-border-color bg-bg-inset p-3"
      onSubmit={async (e) => {
        e.preventDefault();
        try {
          await update.mutateAsync({
            key: seq.key,
            payload: {
              prefix: prefix.trim(),
              padding: Number(padding),
              include_year: includeYear,
              reset_yearly: resetYearly,
            },
          });
          toast.pushToast("success", `Sequence '${seq.key}' updated.`);
        } catch (error) {
          toast.pushToast("error", getFriendlyErrorMessage(error));
        }
      }}
    >
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">Key</p>
        <p className="font-mono text-sm font-bold">{seq.key}</p>
        <p className="text-xs text-text-muted">Next: {seq.next_value}</p>
      </div>
      <FormField label="Prefix">
        <input
          className={inputClass}
          maxLength={20}
          value={prefix}
          onChange={(e) => setPrefix(e.target.value)}
        />
      </FormField>
      <FormField label="Padding">
        <input
          className={inputClass}
          type="number"
          min={1}
          max={12}
          value={padding}
          onChange={(e) => setPadding(e.target.value)}
        />
      </FormField>
      <label className="checkbox-field pb-2">
        <input
          type="checkbox"
          checked={includeYear}
          onChange={(e) => setIncludeYear(e.target.checked)}
        />
        Include year
      </label>
      <label className="checkbox-field pb-2">
        <input
          type="checkbox"
          checked={resetYearly}
          onChange={(e) => setResetYearly(e.target.checked)}
        />
        Reset yearly
      </label>
      <button
        type="submit"
        className="btn btn-secondary px-3 py-2 text-xs"
        disabled={update.isPending}
      >
        {update.isPending ? "Saving..." : "Save"}
      </button>
    </form>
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
      <FormSection title="School profile" description="Printed at the top of invoices, fee receipts, and reports.">
        <div className="grid grid-cols-3 gap-3">
          <FormField label="School name" required><input className={inputClass} required maxLength={150} value={profile.name} onChange={(e) => setProfile((current) => ({ ...current, name: e.target.value }))} /></FormField>
          <FormField label="Phone"><input className={inputClass} value={profile.phone} onChange={(e) => setProfile((current) => ({ ...current, phone: e.target.value }))} /></FormField>
          <FormField label="Email"><input className={inputClass} type="email" value={profile.email} onChange={(e) => setProfile((current) => ({ ...current, email: e.target.value }))} /></FormField>
          <FormField label="Timezone" required><input className={inputClass} required value={timezone} onChange={(e) => setTimezone(e.target.value)} placeholder="Asia/Karachi" /></FormField>
          <FormField label="Default invoice due days"><input className={inputClass} type="number" min={0} max={365} value={dueDays} onChange={(e) => setDueDays(e.target.value)} /></FormField>
          <FormField label="Address" className="col-span-3"><textarea className={`${inputClass} h-20 py-2`} value={profile.address} onChange={(e) => setProfile((current) => ({ ...current, address: e.target.value }))} /></FormField>
        </div>
      </FormSection>
      <FormSection title="Attendance rules" description="Control how daily student and teacher attendance statuses are counted in reports.">
        <div className="grid grid-cols-3 gap-3">
          <label className="checkbox-field"><input type="checkbox" checked={lateAsPresent} onChange={(e) => setLateAsPresent(e.target.checked)} />Count late as present</label>
          <label className="checkbox-field"><input type="checkbox" checked={leaveAsAbsent} onChange={(e) => setLeaveAsAbsent(e.target.checked)} />Count leave as absence</label>
          <label className="checkbox-field"><input type="checkbox" checked={futureAttendance} onChange={(e) => setFutureAttendance(e.target.checked)} />Allow future attendance dates</label>
        </div>
      </FormSection>
      <FormSection title="Printed documents" description="Configure paper size (A4, A5, or 80 mm thermal roll) and footer notes.">
        <div className="grid grid-cols-2 gap-3">
          <FormField label="Invoice paper size"><select className={inputClass} value={invoicePaper} onChange={(e) => setInvoicePaper(e.target.value as typeof invoicePaper)}><option value="A4">A4</option><option value="A5">A5</option><option value="80mm">80 mm</option></select></FormField>
          <FormField label="Receipt paper size"><select className={inputClass} value={receiptPaper} onChange={(e) => setReceiptPaper(e.target.value as typeof receiptPaper)}><option value="A4">A4</option><option value="A5">A5</option><option value="80mm">80 mm</option></select></FormField>
          <FormField label="Invoice header note"><input className={inputClass} value={invoiceHeader} onChange={(e) => setInvoiceHeader(e.target.value)} /></FormField>
          <FormField label="Invoice footer note"><input className={inputClass} value={invoiceFooter} onChange={(e) => setInvoiceFooter(e.target.value)} /></FormField>
          <FormField label="Receipt footer note"><input className={inputClass} value={receiptFooter} onChange={(e) => setReceiptFooter(e.target.value)} /></FormField>
        </div>
      </FormSection>
      <FormSection title="Backup retention">
        <div className="grid grid-cols-2 gap-3">
          <FormField label="Backup folder" required><input className={inputClass} required maxLength={500} value={backupFolder} onChange={(e) => setBackupFolder(e.target.value)} /></FormField>
          <FormField label="Keep backups for (days)"><input className={inputClass} type="number" min={1} max={3650} value={backupDays} onChange={(e) => setBackupDays(e.target.value)} /></FormField>
        </div>
      </FormSection>
      <div className="flex justify-end"><button type="submit" className="btn btn-primary px-5 py-2.5 text-sm" disabled={pending}>{pending ? "Saving..." : "Save settings"}</button></div>
    </form>
  );
}
