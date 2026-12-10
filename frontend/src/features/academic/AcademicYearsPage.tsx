import { useEffect, useMemo, useState } from "react";
import { ArrowUpRight, Plus, X } from "lucide-react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { MoneyInput } from "../../components/MoneyInput";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/ToastProvider";
import {
  ErrorState,
  FormField,
  FormSection,
  inputClass,
  LoadingState,
  PageHeading,
} from "../../components/CrudUI";
import { getFriendlyErrorMessage } from "../../lib/errors";
import { formatDate } from "../../lib/format";
import type { Schemas } from "../../lib/api";
import {
  useAcademicYearsQuery,
  useClassesQuery,
  useCommitPromotionMutation,
  useCreateAcademicYearMutation,
  usePromotionPreviewQuery,
  useSetCurrentYearMutation,
  useUpdateAcademicYearMutation,
} from "./api";

type Year = Schemas["AcademicYearRead"];
type PromotionAction = Schemas["PromotionPreviewItem"]["proposed_action"];

export function AcademicYearsPage() {
  const years = useAcademicYearsQuery();
  const classes = useClassesQuery();
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Year | null>(null);
  const [promoteTargetId, setPromoteTargetId] = useState<number | null>(null);
  const toast = useToast();
  const create = useCreateAcademicYearMutation();
  const setCurrent = useSetCurrentYearMutation();
  const update = useUpdateAcademicYearMutation();
  const columns: ColumnDef<Year>[] = [
    { key: "name", header: "Academic year", render: (row) => <span className="font-semibold">{row.year_name}</span> },
    { key: "start", header: "Starts", render: (row) => formatDate(row.start_date) },
    { key: "end", header: "Ends", render: (row) => formatDate(row.end_date) },
    { key: "status", header: "Status", render: (row) => <StatusBadge status={row.is_current ? "active" : "inactive"} /> },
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
              setPromoteTargetId(row.id);
              setFormOpen(false);
            }}
          >
            <ArrowUpRight className="h-3.5 w-3.5" />
            Promote into year
          </button>
          {!row.is_current && (
            <button
              type="button"
              className="btn btn-primary px-3 py-1.5 text-xs"
              disabled={setCurrent.isPending}
              onClick={() => void makeCurrent(row.id)}
            >
              Set current
            </button>
          )}
          <button
            type="button"
            className="btn btn-secondary px-3 py-1.5 text-xs"
            onClick={() => {
              setEditing(row);
              setFormOpen(true);
            }}
          >
            Edit
          </button>
        </div>
      ),
    },
  ];

  async function makeCurrent(id: number) {
    try {
      const current = await setCurrent.mutateAsync(id);
      toast.pushToast("success", `${current.year_name} is now the current academic year.`);
    } catch (error) {
      toast.pushToast("error", getFriendlyErrorMessage(error));
    }
  }

  if (years.isLoading || classes.isLoading)
    return <LoadingState label="Loading academic years..." />;
  if (years.isError || !years.data || classes.isError || !classes.data)
    return (
      <ErrorState label="Unable to load academic years. Check the backend connection and try again." />
    );

  return (
    <div className="space-y-5">
      <PageHeading
        title="Academic years & promotion"
        description="Create school years, select the current year, and run batch year-end student promotions."
        action={
          <button
            type="button"
            className="btn btn-primary px-4 py-2 text-sm"
            onClick={() => {
              setEditing(null);
              setFormOpen((value) => !value);
            }}
          >
            <Plus className="h-4 w-4" />
            Add academic year
          </button>
        }
      />
      {formOpen && (
        <YearForm
          key={editing?.id ?? "new-year"}
          year={editing}
          pending={create.isPending || update.isPending}
          onCancel={() => {
            setFormOpen(false);
            setEditing(null);
          }}
          onSubmit={async (payload) => {
            try {
              if (editing) {
                await update.mutateAsync({
                  id: editing.id,
                  payload: payload as Schemas["AcademicYearUpdate"],
                });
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
          }}
        />
      )}

      {promoteTargetId !== null && (
        <PromotionWizard
          years={years.data}
          classes={classes.data}
          targetYearId={promoteTargetId}
          onClose={() => setPromoteTargetId(null)}
          onSetCurrent={makeCurrent}
        />
      )}

      <section className="card p-5">
        <div className="mb-4 flex items-center justify-between gap-2">
          <h2 className="text-lg font-bold">School years</h2>
          <p className="text-xs text-text-muted">
            {years.data.filter((year: Schemas["AcademicYearRead"]) => year.is_current).length === 1
              ? "One current year"
              : "No current year set"}
          </p>
        </div>
        <DataTable
          columns={columns}
          data={years.data}
          rowKey={(row) => row.id}
          empty={<EmptyState title="No academic years found" description="Create an academic year or adjust your search." />}
          search={{
            label: "Search academic years",
            placeholder: "Year name",
            getSearchText: (row) => row.year_name,
          }}
          pageSize={10}
        />
      </section>
    </div>
  );
}

function PromotionWizard({
  years,
  classes,
  targetYearId,
  onClose,
  onSetCurrent,
}: {
  years: Year[];
  classes: Schemas["SchoolClassRead"][];
  targetYearId: number;
  onClose: () => void;
  onSetCurrent: (id: number) => Promise<void>;
}) {
  const defaultSource =
    years.find((y) => y.is_current && y.id !== targetYearId)?.id ??
    years.find((y) => y.id !== targetYearId)?.id;
  const [fromYearId, setFromYearId] = useState<number | undefined>(defaultSource);
  const preview = usePromotionPreviewQuery(targetYearId, fromYearId);
  const commit = useCommitPromotionMutation(targetYearId);
  const toast = useToast();
  const targetYear = years.find((y) => y.id === targetYearId);

  const [decisions, setDecisions] = useState<
    Record<number, { action: PromotionAction; target_class_id: number | null; monthly_fee: string }>
  >({});

  useEffect(() => {
    if (!preview.data) return;
    setDecisions(
      Object.fromEntries(
        preview.data.items.map((item: Schemas["PromotionPreviewItem"]) => [
          item.student_id,
          {
            action: item.proposed_action,
            target_class_id: item.proposed_class_id ?? item.current_class_id,
            monthly_fee: item.proposed_monthly_fee,
          },
        ]),
      ),
    );
  }, [preview.data]);

  const classById = useMemo(
    () => new Map(classes.map((c) => [c.id, c])),
    [classes],
  );

  async function handleCommit() {
    if (!preview.data) return;
    const eligibleItems = preview.data.items.filter(
      (item: Schemas["PromotionPreviewItem"]) => !item.already_enrolled_in_target,
    );
    if (eligibleItems.length === 0) {
      toast.pushToast("info", "All students are already processed for the target year.");
      return;
    }
    try {
      const result = await commit.mutateAsync({
        from_year_id: preview.data.from_year_id,
        items: eligibleItems.map((item: Schemas["PromotionPreviewItem"]) => {
          const decision = decisions[item.student_id] ?? {
            action: item.proposed_action,
            target_class_id: item.proposed_class_id ?? item.current_class_id,
            monthly_fee: item.proposed_monthly_fee,
          };
          const needsClass = decision.action === "promote" || decision.action === "repeat";
          return {
            student_id: item.student_id,
            action: decision.action,
            target_class_id: needsClass ? decision.target_class_id : null,
            monthly_fee: needsClass ? decision.monthly_fee : null,
          };
        }),
      });
      toast.pushToast(
        "success",
        `Promotion complete: ${result.promoted} promoted, ${result.repeated} repeated, ${result.left} left, ${result.graduated} graduated (skipped ${result.skipped}).`,
      );
    } catch (error) {
      toast.pushToast("error", getFriendlyErrorMessage(error));
    }
  }

  return (
    <FormSection
      title={`Year-end promotion into ${targetYear?.year_name ?? "target year"}`}
      description="Review each student's next action and monthly fee. Previous enrollments remain untouched; already-enrolled students in the target year are skipped safely."
      actions={
        <div className="flex items-center gap-2">
          {targetYear && !targetYear.is_current && (
            <button
              type="button"
              className="btn btn-secondary px-3 py-1.5 text-xs"
              onClick={() => void onSetCurrent(targetYear.id)}
            >
              Mark {targetYear.year_name} as current
            </button>
          )}
          <button type="button" className="btn btn-ghost p-2" onClick={onClose} aria-label="Close wizard">
            <X className="h-4 w-4" />
          </button>
        </div>
      }
    >
      <div className="flex items-end gap-4">
        <FormField label="Promote from academic year" className="w-64">
          <select
            className={inputClass}
            value={fromYearId ?? ""}
            onChange={(e) => setFromYearId(e.target.value ? Number(e.target.value) : undefined)}
          >
            {years
              .filter((y) => y.id !== targetYearId)
              .map((y) => (
                <option key={y.id} value={y.id}>
                  {y.year_name}
                  {y.is_current ? " (Current)" : ""}
                </option>
              ))}
          </select>
        </FormField>
      </div>

      {preview.isLoading && <LoadingState label="Generating promotion preview..." />}
      {preview.isError && (
        <ErrorState label="Could not load promotion preview. Select a valid source academic year." />
      )}
      {preview.data && (
        <div className="space-y-4">
          {preview.data.items.length === 0 ? (
            <p className="text-sm text-text-muted">
              No active enrollments found in {preview.data.from_year_name}.
            </p>
          ) : (
            <div className="table-wrap max-h-96 overflow-y-auto">
              <table>
                <thead>
                  <tr>
                    <th>Student</th>
                    <th>Current Class</th>
                    <th>Action</th>
                    <th>Target Class</th>
                    <th>Next Monthly Fee</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.data.items.map((item: Schemas["PromotionPreviewItem"]) => {
                    const dec = decisions[item.student_id] ?? {
                      action: item.proposed_action,
                      target_class_id: item.proposed_class_id ?? item.current_class_id,
                      monthly_fee: item.proposed_monthly_fee,
                    };
                    const needsClass = dec.action === "promote" || dec.action === "repeat";
                    return (
                      <tr key={item.enrollment_id}>
                        <td>
                          <p className="font-semibold">
                            <bdi>{item.full_name}</bdi>
                          </p>
                          <p className="text-xs text-text-muted">
                            {item.admission_no} · Father: <bdi>{item.father_name}</bdi>
                          </p>
                        </td>
                        <td>{item.current_class_name}</td>
                        <td>
                          <select
                            className={inputClass}
                            disabled={item.already_enrolled_in_target}
                            value={dec.action}
                            onChange={(e) => {
                              const nextAction = e.target.value as PromotionAction;
                              const nextClassId =
                                nextAction === "repeat"
                                  ? item.current_class_id
                                  : item.proposed_class_id ?? item.current_class_id;
                              const nextClass = nextClassId ? classById.get(nextClassId) : undefined;
                              setDecisions((prev) => ({
                                ...prev,
                                [item.student_id]: {
                                  action: nextAction,
                                  target_class_id: nextClassId,
                                  monthly_fee: nextClass?.monthly_fee ?? dec.monthly_fee,
                                },
                              }));
                            }}
                          >
                            <option value="promote">Promote</option>
                            <option value="repeat">Repeat</option>
                            <option value="left">Mark Left</option>
                            <option value="graduate">Graduate</option>
                          </select>
                        </td>
                        <td>
                          {needsClass ? (
                            <select
                              className={inputClass}
                              disabled={item.already_enrolled_in_target}
                              value={dec.target_class_id ?? ""}
                              onChange={(e) => {
                                const cid = Number(e.target.value);
                                const c = classById.get(cid);
                                setDecisions((prev) => ({
                                  ...prev,
                                  [item.student_id]: {
                                    ...dec,
                                    target_class_id: cid,
                                    monthly_fee: c?.monthly_fee ?? dec.monthly_fee,
                                  },
                                }));
                              }}
                            >
                              {classes.map((c) => (
                                <option key={c.id} value={c.id}>
                                  {c.class_name}
                                </option>
                              ))}
                            </select>
                          ) : (
                            <span className="text-xs text-text-muted">—</span>
                          )}
                        </td>
                        <td>
                          {needsClass ? (
                            <MoneyInput
                              disabled={item.already_enrolled_in_target}
                              value={dec.monthly_fee}
                              onChange={(val) =>
                                setDecisions((prev) => ({
                                  ...prev,
                                  [item.student_id]: { ...dec, monthly_fee: val },
                                }))
                              }
                            />
                          ) : (
                            <span className="text-xs text-text-muted">—</span>
                          )}
                        </td>
                        <td>
                          {item.already_enrolled_in_target ? (
                            <StatusBadge status="completed" />
                          ) : (
                            <StatusBadge status="active" />
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          <div className="flex justify-end gap-2">
            <button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onClose}>
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-primary px-5 py-2 text-sm"
              disabled={commit.isPending || preview.data.items.length === 0}
              onClick={() => void handleCommit()}
            >
              {commit.isPending ? "Committing..." : "Commit promotion"}
            </button>
          </div>
        </div>
      )}
    </FormSection>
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
    <form className="space-y-4" onSubmit={(event) => {
      event.preventDefault();
      if (year) void onSubmit({ year_name: name.trim(), start_date: startDate, end_date: endDate });
      else void onSubmit({ year_name: name.trim(), start_date: startDate, end_date: endDate, is_current: isCurrent });
    }}>
      <FormSection
        title={year ? "Edit academic year" : "Create academic year"}
        description="End date must be after start date. Current year can also be changed from the list."
        actions={
          <button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={onCancel}>
            Close
          </button>
        }
      >
        <div className="grid grid-cols-4 gap-3">
          <FormField label="Year name" required>
            <input className={inputClass} required minLength={2} maxLength={20} value={name} onChange={(e) => setName(e.target.value)} placeholder="2026–2027" />
          </FormField>
          <FormField label="Start date" required>
            <input className={inputClass} type="date" required value={startDate} onChange={(e) => setStartDate(e.target.value)} />
          </FormField>
          <FormField label="End date" required>
            <input className={inputClass} type="date" required min={startDate || undefined} value={endDate} onChange={(e) => setEndDate(e.target.value)} />
          </FormField>
          {!year && (
            <label className="checkbox-field self-end pb-2">
              <input type="checkbox" checked={isCurrent} onChange={(e) => setIsCurrent(e.target.checked)} />
              Set as current
            </label>
          )}
        </div>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onCancel}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary px-4 py-2 text-sm" disabled={pending}>
            {pending ? "Saving..." : year ? "Save changes" : "Create year"}
          </button>
        </div>
      </FormSection>
    </form>
  );
}
