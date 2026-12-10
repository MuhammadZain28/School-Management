import { useState } from "react";
import { Plus } from "lucide-react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { MoneyInput } from "../../components/MoneyInput";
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
import { formatMoney } from "../../lib/format";
import type { Schemas } from "../../lib/api";
import { useClassesQuery, useCreateClassMutation, useUpdateClassMutation } from "./api";

type SchoolClass = Schemas["SchoolClassRead"];
type ClassFormValues = Omit<Schemas["SchoolClassCreate"], "is_active">;

export function ClassesPage() {
  const classes = useClassesQuery();
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<SchoolClass | null>(null);
  const toast = useToast();
  const create = useCreateClassMutation();
  const update = useUpdateClassMutation();
  const columns: ColumnDef<SchoolClass>[] = [
    { key: "order", header: "Order", render: (row) => <span className="font-semibold">{row.sort_order}</span> },
    { key: "name", header: "Class", render: (row) => <span className="font-semibold">{row.class_name}</span> },
    { key: "monthly", header: "Monthly fee", align: "right", render: (row) => formatMoney(row.monthly_fee) },
    { key: "admission", header: "Admission fee", align: "right", render: (row) => formatMoney(row.admission_fee) },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (row) => (
        <button
          type="button"
          className="btn btn-secondary px-3 py-1.5 text-xs"
          onClick={() => { setEditing(row); setFormOpen(true); }}
        >
          Edit
        </button>
      ),
    },
  ];

  if (classes.isLoading) return <LoadingState label="Loading classes..." />;
  if (classes.isError || !classes.data) return <ErrorState label="Unable to load classes. Check the backend connection and try again." />;

  const nextSortOrder = Math.max(0, ...classes.data.map((item: SchoolClass) => item.sort_order)) + 1;

  return (
    <div className="space-y-5">
      <PageHeading
        title="Class management"
        description="Set class order and default fees. Promotion follows the next configured order; the highest order is the graduation level."
        action={
          <button
            type="button"
            className="btn btn-primary px-4 py-2 text-sm"
            onClick={() => { setEditing(null); setFormOpen((value) => !value); }}
          >
            <Plus className="h-4 w-4" />Add class
          </button>
        }
      />
      {formOpen && (
        <ClassForm
          key={editing?.id ?? "new-class"}
          schoolClass={editing}
          nextSortOrder={nextSortOrder}
          pending={create.isPending || update.isPending}
          onCancel={() => { setFormOpen(false); setEditing(null); }}
          onSubmit={async (payload) => {
            try {
              if (editing) {
                await update.mutateAsync({
                  id: editing.id,
                  payload,
                });
                toast.pushToast("success", "Class updated.");
              } else {
                const result = await create.mutateAsync({ ...payload, is_active: true });
                toast.pushToast("success", `${result.class_name} created.`);
              }
              setFormOpen(false);
              setEditing(null);
            } catch (error) {
              toast.pushToast("error", getFriendlyErrorMessage(error));
            }
          }}
        />
      )}
      <section className="card p-4 sm:p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-lg font-bold">Classes by promotion order</h2>
          <p className="text-xs text-text-muted">{classes.data.length} configured</p>
        </div>
        <DataTable
          columns={columns}
          data={classes.data}
          rowKey={(row) => row.id}
          empty={<EmptyState title="No classes found" description="Create a class to configure its order and default fees." />}
          search={{
            label: "Search classes",
            placeholder: "Class name or order",
            getSearchText: (row) => `${row.class_name} ${row.sort_order}`,
          }}
          pageSize={10}
        />
      </section>
    </div>
  );
}

function ClassForm({
  schoolClass,
  nextSortOrder,
  pending,
  onCancel,
  onSubmit,
}: {
  schoolClass: SchoolClass | null;
  nextSortOrder: number;
  pending: boolean;
  onCancel: () => void;
  onSubmit: (payload: ClassFormValues) => Promise<void>;
}) {
  const [name, setName] = useState(schoolClass?.class_name ?? "");
  const [sortOrder, setSortOrder] = useState(String(schoolClass?.sort_order ?? nextSortOrder));
  const [monthlyFee, setMonthlyFee] = useState(schoolClass?.monthly_fee ?? "0.00");
  const [admissionFee, setAdmissionFee] = useState(schoolClass?.admission_fee ?? "0.00");
  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        const payload = {
          class_name: name.trim(),
          sort_order: Number(sortOrder),
          monthly_fee: monthlyFee,
          admission_fee: admissionFee,
        };
        void onSubmit(payload);
      }}
    >
      <FormSection
        title={schoolClass ? "Edit class" : "Create class"}
        description="Each class needs a unique positive order. Fee changes apply to new admissions only."
        actions={
          <button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={onCancel}>
            Close
          </button>
        }
      >
        <div className="grid grid-cols-4 gap-3">
          <FormField label="Class name" required>
            <input className={inputClass} required maxLength={30} value={name} onChange={(event) => setName(event.target.value)} />
          </FormField>
          <FormField label="Promotion order" required>
            <input className={inputClass} type="number" min={1} max={32767} step={1} required value={sortOrder} onChange={(event) => setSortOrder(event.target.value)} />
          </FormField>
          <FormField label="Default monthly fee (Rs.)" required>
            <MoneyInput required value={monthlyFee} onChange={setMonthlyFee} />
          </FormField>
          <FormField label="Default admission fee (Rs.)" required>
            <MoneyInput required value={admissionFee} onChange={setAdmissionFee} />
          </FormField>
        </div>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={onCancel}>Cancel</button>
          <button type="submit" className="btn btn-primary px-4 py-2 text-sm" disabled={pending}>
            {pending ? "Saving..." : schoolClass ? "Save changes" : "Create class"}
          </button>
        </div>
      </FormSection>
    </form>
  );
}
