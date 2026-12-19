import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm, Controller } from "react-hook-form";
import { Link, useNavigate } from "react-router-dom";
import { CheckCircle2, Eye, Pencil, Plus, Printer, Search, UserCheck, UserMinus, X } from "lucide-react";
import { z } from "zod";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { EmptyState } from "../../components/EmptyState";
import { MoneyInput } from "../../components/MoneyInput";
import { MoneyText } from "../../components/MoneyText";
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
import { extractFieldErrors, getFriendlyErrorMessage } from "../../lib/errors";
import { formatDate, formatMoney, todayIsoDate } from "../../lib/format";
import { useAcademicYearsQuery, useClassesQuery } from "../academic/api";
import { useClassBookOptionsQuery } from "../books/api";
import { useVoiceAssistant } from "../voice/VoiceContext";
import {
  useAdmitStudentMutation,
  useChangeStudentStatusAction,
  useChangeStudentStatusMutation,
  useStudentAttendanceHistoryQuery,
  useStudentDetailQuery,
  useStudentEnrollmentsQuery,
  useStudentInvoicesQuery,
  useStudentsQuery,
  useUpdateEnrollmentMutation,
  useUpdateStudentMutation,
} from "./api";
import type { Schemas } from "../../lib/api";

const pageSize = 25;

const admissionSchema = z.object({
  full_name: z.string().trim().min(1, "Student full name is required").max(150),
  father_name: z.string().trim().min(1, "Father's name is required").max(150),
  contact_number: z.string().trim().max(30).optional().default(""),
  address: z.string().trim().optional().default(""),
  date_of_birth: z.string().optional().default(""),
  gender: z.enum(["", "male", "female", "other"]).default(""),
  admission_date: z.string().min(1, "Admission date is required"),
  class_id: z.string().min(1, "Please select a class"),
  monthly_fee: z
    .string()
    .regex(/^\d+(\.\d{1,2})?$/, "Enter a valid monthly fee (e.g. 2000.00)"),
  admission_fee: z
    .string()
    .regex(/^\d+(\.\d{1,2})?$/, "Enter a valid admission fee (e.g. 5000.00)"),
  generate_admission_invoice: z.boolean(),
});

type AdmissionFormValues = z.infer<typeof admissionSchema>;

export function StudentsPage({ defaultShowAdmission = false }: { defaultShowAdmission?: boolean }) {
  const [query, setQuery] = useState("");
  const [classId, setClassId] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [showAdmission, setShowAdmission] = useState(defaultShowAdmission);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [profileId, setProfileId] = useState<number | null>(null);
  const [pendingStatus, setPendingStatus] = useState<{
    id: number;
    name: string;
    next: "active" | "left";
  } | null>(null);
  const [lastAdmission, setLastAdmission] = useState<Schemas["AdmissionCreateResponse"] | null>(
    null,
  );
  const navigate = useNavigate();

  useEffect(() => {
    if (defaultShowAdmission) {
      setShowAdmission(true);
      setEditingId(null);
      setProfileId(null);
    }
  }, [defaultShowAdmission]);

  const students = useStudentsQuery(query, classId ? Number(classId) : null, status, page);
  const classes = useClassesQuery();
  const academicYears = useAcademicYearsQuery();
  const currentYearId =
    academicYears.data?.find((year: Schemas["AcademicYearRead"]) => year.is_current)?.id ?? null;
  const toast = useToast();
  const admit = useAdmitStudentMutation();
  const changeStatus = useChangeStudentStatusAction();

  const columns: ColumnDef<Schemas["StudentListItem"]>[] = [
    {
      key: "roll",
      header: "Roll no.",
      render: (row) =>
        row.current_roll_number != null ? (
          <span className="font-mono font-bold text-primary">#{row.current_roll_number}</span>
        ) : (
          "—"
        ),
    },
    {
      key: "admission",
      header: "Admission no.",
      render: (row) => <span className="font-semibold">{row.admission_no}</span>,
    },
    {
      key: "name",
      header: "Student",
      render: (row) => (
        <>
          <span className="font-semibold">{row.full_name}</span>
          <span className="block text-xs text-text-muted">Father: {row.father_name}</span>
        </>
      ),
    },
    {
      key: "class",
      header: "Class / year",
      render: (row) =>
        row.current_class_name
          ? `${row.current_class_name} · ${row.current_year_name ?? "—"}`
          : "—",
    },
    {
      key: "contact",
      header: "Contact",
      render: (row) => row.contact_number ?? "—",
    },
    {
      key: "admitted",
      header: "Admission date",
      render: (row) => formatDate(row.admission_date),
    },
    {
      key: "status",
      header: "Status",
      render: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: "actions",
      header: "Actions",
      align: "right",
      render: (row) => (
        <div className="flex justify-end gap-2">
          <button
            type="button"
            className="btn border border-sky-200 bg-sky-50 px-3 py-1.5 text-xs text-sky-700 hover:bg-sky-100"
            onClick={() => {
              setProfileId(row.id);
              setEditingId(null);
              setShowAdmission(false);
            }}
          >
            <Eye className="h-3.5 w-3.5" />
            Profile
          </button>
          <button
            type="button"
            className="btn border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-700 hover:bg-amber-100"
            onClick={() => {
              setEditingId(row.id);
              setProfileId(null);
              setShowAdmission(false);
            }}
          >
            <Pencil className="h-3.5 w-3.5" />
            Edit
          </button>
          {(row.status === "active" || row.status === "left") && (
            <button
              type="button"
              className={
                row.status === "active"
                  ? "btn border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs text-rose-700 hover:bg-rose-100"
                  : "btn border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs text-emerald-700 hover:bg-emerald-100"
              }
              onClick={() =>
                setPendingStatus({
                  id: row.id,
                  name: row.full_name,
                  next: row.status === "active" ? "left" : "active",
                })
              }
            >
              {row.status === "active" ? (
                <UserMinus className="h-3.5 w-3.5" />
              ) : (
                <UserCheck className="h-3.5 w-3.5" />
              )}
              {row.status === "active" ? "Mark left" : "Mark active"}
            </button>
          )}
        </div>
      ),
    },
  ];

  async function updateStatus(studentId: number, next: "active" | "left") {
    try {
      await changeStatus.mutateAsync({ id: studentId, payload: { status: next } });
      toast.pushToast("success", "Student status updated.");
    } catch (error) {
      toast.pushToast("error", getFriendlyErrorMessage(error));
    }
  }

  if (students.isLoading || classes.isLoading || academicYears.isLoading) {
    return <LoadingState label="Loading student records..." />;
  }
  if (
    students.isError ||
    classes.isError ||
    academicYears.isError ||
    !students.data ||
    !classes.data ||
    !academicYears.data
  ) {
    return (
      <ErrorState label="Unable to load student records. Check the backend connection and try again." />
    );
  }

  return (
    <div className="space-y-5">
      <ConfirmDialog
        open={pendingStatus !== null}
        title={pendingStatus?.next === "active" ? "Mark student active?" : "Mark student left?"}
        description={
          pendingStatus
            ? `${pendingStatus.name} will be marked ${pendingStatus.next}.`
            : ""
        }
        confirmLabel={pendingStatus?.next === "active" ? "Mark active" : "Mark left"}
        danger={pendingStatus?.next === "left"}
        isPending={changeStatus.isPending}
        onCancel={() => setPendingStatus(null)}
        onConfirm={() => {
          if (!pendingStatus) return;
          void updateStatus(pendingStatus.id, pendingStatus.next).finally(() =>
            setPendingStatus(null),
          );
        }}
      />
      <PageHeading
        title="Students & Admissions"
        description="Admit students, configure class fees and book purchases, and manage student profiles."
        action={
          <button
            type="button"
            className="btn btn-primary px-4 py-2 text-sm"
            onClick={() => {
              setShowAdmission((value) => !value);
              setEditingId(null);
              setProfileId(null);
              setLastAdmission(null);
            }}
          >
            <Plus className="h-4 w-4" />
            New admission
          </button>
        }
      />

      {lastAdmission && (
        <section
          aria-live="polite"
          className="card flex items-center justify-between gap-4 border border-success-border bg-success-bg p-5"
        >
          <div className="flex items-start gap-3">
            <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-success" />
            <div>
              <h2 className="text-base font-bold text-text-main">
                Admission Recorded: {lastAdmission.student.full_name} (
                {lastAdmission.student.admission_no})
              </h2>
              <p className="mt-0.5 text-xs text-text-secondary">
                Roll No <strong>{lastAdmission.enrollment.roll_number}</strong> · Enrolled in{" "}
                {lastAdmission.enrollment.class_name} ({lastAdmission.enrollment.year_name}) · Monthly
                fee <MoneyText value={lastAdmission.enrollment.monthly_fee} />
                {lastAdmission.invoice
                  ? ` · Invoice ${lastAdmission.invoice.invoice_no} issued for ${formatMoney(lastAdmission.invoice.total_amount)}`
                  : " · No admission invoice generated."}
              </p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {lastAdmission.invoice && (
              <>
                <Link
                  to={`/print/invoice/${lastAdmission.invoice.id}`}
                  className="btn btn-secondary px-3 py-1.5 text-xs"
                >
                  <Printer className="h-3.5 w-3.5" />
                  Print Fee Slip
                </Link>
                <button
                  type="button"
                  className="btn btn-primary px-3 py-1.5 text-xs"
                  onClick={() => navigate(`/fees?q=${encodeURIComponent(lastAdmission.invoice!.invoice_no)}`)}
                >
                  Collect Payment
                </button>
              </>
            )}
            <button
              type="button"
              className="btn btn-secondary px-3 py-1.5 text-xs"
              onClick={() => {
                setLastAdmission(null);
                setShowAdmission(true);
              }}
            >
              Admit Another
            </button>
            <button
              type="button"
              className="btn btn-ghost p-1.5 text-xs"
              onClick={() => setLastAdmission(null)}
              aria-label="Dismiss admission confirmation"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </section>
      )}

      {showAdmission && (
        <AdmissionForm
          classOptions={classes.data.filter((item: Schemas["SchoolClassRead"]) => item.is_active)}
          academicYearId={currentYearId}
          pending={admit.isPending}
          onCancel={() => {
            setShowAdmission(false);
            if (defaultShowAdmission) navigate("/students");
          }}
          onVoiceSubmitted={(result) => {
            setLastAdmission(result);
            setShowAdmission(false);
          }}
          onSubmit={async (payload, setServerError) => {
            try {
              const result = await admit.mutateAsync(payload);
              toast.pushToast(
                "success",
                `Admission saved for ${result.student.full_name} (${result.student.admission_no}).`,
              );
              setLastAdmission(result);
              setShowAdmission(false);
            } catch (error) {
              const fields = extractFieldErrors(error);
              if (fields.length > 0) {
                for (const f of fields) {
                  setServerError(f.path, f.message);
                }
              }
              toast.pushToast("error", getFriendlyErrorMessage(error));
            }
          }}
        />
      )}

      {profileId !== null && (
        <StudentProfilePanel
          id={profileId}
          onClose={() => setProfileId(null)}
          onEdit={() => {
            setEditingId(profileId);
            setProfileId(null);
          }}
        />
      )}

      {editingId !== null && (
        <StudentEditor
          id={editingId}
          classOptions={classes.data.filter((item: Schemas["SchoolClassRead"]) => item.is_active)}
          onClose={() => setEditingId(null)}
          onSaved={() => {
            setEditingId(null);
            toast.pushToast("success", "Student record updated.");
          }}
        />
      )}

      <section className="card p-5">
        <div className="mb-4 flex items-end gap-3">
          <FormField label="Search student" className="flex-1">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-text-muted" />
              <input
                className={`${inputClass} ps-9`}
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  setPage(1);
                }}
                placeholder="Name, father's name, contact, roll no., or admission no."
              />
            </div>
          </FormField>
          <FormField label="Class">
            <select
              className={`${inputClass} min-w-40`}
              value={classId}
              onChange={(event) => {
                setClassId(event.target.value);
                setPage(1);
              }}
            >
              <option value="">All classes</option>
              {classes.data.map((item: Schemas["SchoolClassRead"]) => (
                <option key={item.id} value={item.id}>
                  {item.class_name}
                </option>
              ))}
            </select>
          </FormField>
          <FormField label="Status">
            <select
              className={`${inputClass} min-w-36`}
              value={status}
              onChange={(event) => {
                setStatus(event.target.value);
                setPage(1);
              }}
            >
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="left">Left</option>
              <option value="graduated">Graduated</option>
            </select>
          </FormField>
        </div>
        <DataTable
          columns={columns}
          data={students.data.items}
          rowKey={(row) => row.id}
          empty={
            <EmptyState
              title="No students found"
              description="Try changing the filters or add a new admission."
            />
          }
        />
        <Pagination page={page} pageSize={pageSize} total={students.data.total} onChange={setPage} />
      </section>
    </div>
  );
}

function AdmissionForm({
  classOptions,
  academicYearId,
  pending,
  onCancel,
  onVoiceSubmitted,
  onSubmit,
}: {
  classOptions: Schemas["SchoolClassRead"][];
  academicYearId: number | null;
  pending: boolean;
  onCancel: () => void;
  onVoiceSubmitted: (result: Schemas["AdmissionCreateResponse"]) => void;
  onSubmit: (
    payload: Schemas["AdmissionCreateRequest"],
    setFieldError: (path: string, message: string) => void,
  ) => Promise<void>;
}) {
  const { registerAdmissionBinding, setActiveField, activeField } = useVoiceAssistant();
  const fieldRefs = useRef<Record<string, HTMLElement | null>>({});

  const form = useForm<AdmissionFormValues>({
    resolver: zodResolver(admissionSchema) as never,
    defaultValues: {
      full_name: "",
      father_name: "",
      contact_number: "",
      address: "",
      date_of_birth: "",
      gender: "",
      admission_date: todayIsoDate(),
      class_id: "",
      monthly_fee: "0.00",
      admission_fee: "0.00",
      generate_admission_invoice: true,
    },
  });

  const selectedClassId = form.watch("class_id");
  const admissionFeeVal = form.watch("admission_fee");
  const generateInvoice = form.watch("generate_admission_invoice");

  const [bookMode, setBookMode] = useState<"none" | "package" | "individual">("none");
  const [packageId, setPackageId] = useState("");
  const [excludedBookIds, setExcludedBookIds] = useState<number[]>([]);
  const [bookIds, setBookIds] = useState<number[]>([]);
  const [discardOpen, setDiscardOpen] = useState(false);

  const bookOptions = useClassBookOptionsQuery(
    selectedClassId ? Number(selectedClassId) : null,
    academicYearId,
  );
  const activePackages =
    bookOptions.data?.packages.filter((item: Schemas["BookPackageRead"]) => item.is_active) ?? [];
  const activeBooks =
    bookOptions.data?.books.filter((item: Schemas["BookRead"]) => item.is_active) ?? [];
  const selectedPackage = activePackages.find(
    (item: Schemas["BookPackageRead"]) => String(item.id) === packageId,
  );

  const missingIndividualBooks = bookMode === "individual" && bookIds.length === 0;
  const missingPackage = bookMode === "package" && !packageId;
  const bookSelectionPending =
    bookMode !== "none" && (bookOptions.isLoading || bookOptions.isError || !bookOptions.data);

  const resetAll = useCallback(() => {
    form.reset({
      full_name: "",
      father_name: "",
      contact_number: "",
      address: "",
      date_of_birth: "",
      gender: "",
      admission_date: todayIsoDate(),
      class_id: "",
      monthly_fee: "0.00",
      admission_fee: "0.00",
      generate_admission_invoice: true,
    });
    setBookMode("none");
    setPackageId("");
    setExcludedBookIds([]);
    setBookIds([]);
  }, [form]);

  // Bind Admission Form to Voice Assistant
  useEffect(() => {
    registerAdmissionBinding({
      getFormState: () => {
        const v = form.getValues();
        return {
          full_name: v.full_name,
          father_name: v.father_name,
          contact_number: v.contact_number ?? "",
          address: v.address ?? "",
          date_of_birth: v.date_of_birth ?? "",
          gender: v.gender ?? "",
          admission_date: v.admission_date,
          class_id: v.class_id ? Number(v.class_id) : null,
          monthly_fee: v.monthly_fee,
          admission_fee: v.admission_fee,
          generate_admission_invoice: v.generate_admission_invoice,
        };
      },
      setFieldValue: (field, value, extraUpdates) => {
        if (field === "class_id") {
          form.setValue("class_id", value ? String(value) : "", { shouldValidate: true });
          setBookMode("none");
          setPackageId("");
          setExcludedBookIds([]);
          setBookIds([]);
        } else if (field === "generate_admission_invoice") {
          form.setValue("generate_admission_invoice", Boolean(value));
        } else {
          form.setValue(field as keyof AdmissionFormValues, String(value ?? ""), {
            shouldValidate: true,
          });
        }
        if (extraUpdates) {
          for (const upd of extraUpdates) {
            if (upd.field === "class_id") {
              form.setValue("class_id", upd.value ? String(upd.value) : "", {
                shouldValidate: true,
              });
              setBookMode("none");
              setPackageId("");
              setExcludedBookIds([]);
              setBookIds([]);
            } else if (upd.field === "generate_admission_invoice") {
              form.setValue("generate_admission_invoice", Boolean(upd.value));
            } else {
              form.setValue(upd.field as keyof AdmissionFormValues, String(upd.value ?? ""), {
                shouldValidate: true,
              });
            }
          }
        }
      },
      focusField: (field) => {
        setActiveField(field);
        fieldRefs.current[field]?.focus();
      },
      clearForm: resetAll,
      onSubmitted: (result) => {
        onVoiceSubmitted(result as unknown as Schemas["AdmissionCreateResponse"]);
      },
    });
    return () => registerAdmissionBinding(null);
  }, [form, onVoiceSubmitted, registerAdmissionBinding, resetAll, setActiveField]);

  const errors = form.formState.errors;
  const setServerError = (path: string, message: string) => {
    const key = path as keyof AdmissionFormValues;
    if (key in form.getValues()) {
      form.setError(key, { type: "server", message });
    }
  };

  const handleClassChange = (val: string) => {
    form.setValue("class_id", val, { shouldValidate: true });
    const selected = classOptions.find((item) => String(item.id) === val);
    form.setValue("monthly_fee", selected?.monthly_fee ?? "0.00", { shouldValidate: true });
    form.setValue("admission_fee", selected?.admission_fee ?? "0.00", { shouldValidate: true });
    setBookMode("none");
    setPackageId("");
    setExcludedBookIds([]);
    setBookIds([]);
  };

  const onValidSubmit = form.handleSubmit(async (values) => {
    await onSubmit(
      {
        full_name: values.full_name.trim(),
        father_name: values.father_name.trim(),
        contact_number: values.contact_number?.trim() || null,
        address: values.address?.trim() || null,
        date_of_birth: values.date_of_birth || null,
        gender: values.gender ? (values.gender as "male" | "female" | "other") : null,
        admission_date: values.admission_date,
        class_id: Number(values.class_id),
        monthly_fee: values.monthly_fee,
        admission_fee: values.admission_fee,
        generate_admission_invoice: values.generate_admission_invoice,
        books:
          bookMode === "package"
            ? { mode: "package", package_id: Number(packageId), excluded_book_ids: excludedBookIds }
            : bookMode === "individual"
              ? { mode: "individual", book_ids: bookIds }
              : { mode: "none" },
      },
      setServerError,
    );
  });

  const includedCount = selectedPackage
    ? selectedPackage.items.length - excludedBookIds.length
    : 0;

  return (
    <>
    <form className="card space-y-5 p-6" onSubmit={(e) => void onValidSubmit(e)} noValidate>
      <div className="flex items-center justify-between border-b border-border-color pb-3">
        <div>
          <h2 className="text-lg font-bold">New Student Admission</h2>
          <p className="text-xs text-text-muted">
            Creates the student record, current academic-year enrollment, and optional admission
            invoice atomically.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-ghost p-2"
          onClick={() => setDiscardOpen(true)}
          aria-label="Close admission form"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <FormSection title="1. Student Details" description="Required personal and guardian contact details.">
        <div className="grid grid-cols-3 gap-4">
          <FormField
            label="Student full name"
            required
            error={errors.full_name?.message}
            highlighted={activeField === "full_name"}
          >
            <input
              className={inputClass}
              maxLength={150}
              placeholder="e.g. Ali Ahmed"
              {...form.register("full_name")}
              ref={(el) => {
                form.register("full_name").ref(el);
                fieldRefs.current.full_name = el;
              }}
              onFocus={() => setActiveField("full_name")}
            />
          </FormField>

          <FormField
            label="Father's name"
            required
            error={errors.father_name?.message}
            highlighted={activeField === "father_name"}
          >
            <input
              className={inputClass}
              maxLength={150}
              placeholder="e.g. Ahmed Raza"
              {...form.register("father_name")}
              ref={(el) => {
                form.register("father_name").ref(el);
                fieldRefs.current.father_name = el;
              }}
              onFocus={() => setActiveField("father_name")}
            />
          </FormField>

          <FormField
            label="Contact number"
            error={errors.contact_number?.message}
            hint="Leading zeroes are preserved (e.g. 03001234567)"
            highlighted={activeField === "contact_number"}
          >
            <input
              className={inputClass}
              type="tel"
              inputMode="tel"
              maxLength={30}
              placeholder="03001234567"
              {...form.register("contact_number")}
              ref={(el) => {
                form.register("contact_number").ref(el);
                fieldRefs.current.contact_number = el;
              }}
              onFocus={() => setActiveField("contact_number")}
            />
          </FormField>

          <FormField
            label="Date of birth"
            error={errors.date_of_birth?.message}
            highlighted={activeField === "date_of_birth"}
          >
            <input
              className={inputClass}
              type="date"
              max={todayIsoDate()}
              {...form.register("date_of_birth")}
              ref={(el) => {
                form.register("date_of_birth").ref(el);
                fieldRefs.current.date_of_birth = el;
              }}
              onFocus={() => setActiveField("date_of_birth")}
            />
          </FormField>

          <FormField
            label="Gender"
            error={errors.gender?.message}
            highlighted={activeField === "gender"}
          >
            <select
              className={inputClass}
              {...form.register("gender")}
              ref={(el) => {
                form.register("gender").ref(el);
                fieldRefs.current.gender = el;
              }}
              onFocus={() => setActiveField("gender")}
            >
              <option value="">Not specified</option>
              <option value="male">Male</option>
              <option value="female">Female</option>
              <option value="other">Other</option>
            </select>
          </FormField>

          <FormField
            label="Address"
            error={errors.address?.message}
            highlighted={activeField === "address"}
          >
            <input
              className={inputClass}
              placeholder="Street, city"
              {...form.register("address")}
              ref={(el) => {
                form.register("address").ref(el);
                fieldRefs.current.address = el;
              }}
              onFocus={() => setActiveField("address")}
            />
          </FormField>
        </div>
      </FormSection>

      <FormSection
        title="2. Class Enrollment & Fee Configuration"
        description="Selecting a class fills its default monthly and admission fees, which you can adjust for this student."
      >
        <div className="grid grid-cols-4 gap-4">
          <FormField
            label="Admission date"
            required
            error={errors.admission_date?.message}
            highlighted={activeField === "admission_date"}
          >
            <input
              className={inputClass}
              type="date"
              {...form.register("admission_date")}
              ref={(el) => {
                form.register("admission_date").ref(el);
                fieldRefs.current.admission_date = el;
              }}
              onFocus={() => setActiveField("admission_date")}
            />
          </FormField>

          <FormField
            label="Class"
            required
            error={errors.class_id?.message}
            highlighted={activeField === "class_id"}
          >
            <select
              className={inputClass}
              value={selectedClassId}
              onChange={(e) => handleClassChange(e.target.value)}
              ref={(el) => {
                fieldRefs.current.class_id = el;
              }}
              onFocus={() => setActiveField("class_id")}
            >
              <option value="">Select a class</option>
              {classOptions.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.sort_order}. {item.class_name}
                </option>
              ))}
            </select>
          </FormField>

          <FormField
            label="Monthly fee"
            required
            error={errors.monthly_fee?.message}
            highlighted={activeField === "monthly_fee"}
          >
            <Controller
              control={form.control}
              name="monthly_fee"
              render={({ field }) => (
                <MoneyInput
                  ref={(el) => {
                    field.ref(el);
                    fieldRefs.current.monthly_fee = el;
                  }}
                  value={field.value}
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                  onFocus={() => setActiveField("monthly_fee")}
                />
              )}
            />
          </FormField>

          <FormField
            label="Admission fee"
            required
            error={errors.admission_fee?.message}
            highlighted={activeField === "admission_fee"}
          >
            <Controller
              control={form.control}
              name="admission_fee"
              render={({ field }) => (
                <MoneyInput
                  ref={(el) => {
                    field.ref(el);
                    fieldRefs.current.admission_fee = el;
                  }}
                  value={field.value}
                  onChange={field.onChange}
                  onBlur={field.onBlur}
                  onFocus={() => setActiveField("admission_fee")}
                />
              )}
            />
          </FormField>
        </div>
      </FormSection>

      <FormSection
        title="3. Admission Invoice & Course Books"
        description="Generate the admission invoice automatically and optionally include a course-book package or individual books."
      >
        <div className="flex items-center justify-between gap-4">
          <label className="checkbox-field font-medium">
            <input type="checkbox" {...form.register("generate_admission_invoice")} />
            Generate admission fee invoice ({formatMoney(admissionFeeVal || "0.00")})
          </label>
          <span className="text-xs text-text-muted">
            {generateInvoice
              ? "An issued admission invoice will be created immediately."
              : "Admission fee invoice disabled; book purchases below still issue a book-only invoice."}
          </span>
        </div>

        <div className="grid grid-cols-3 gap-3 pt-1">
          {(
            [
              { mode: "none", label: "No books" },
              {
                mode: "package",
                label: "Course package",
                disabled: !selectedClassId || !academicYearId || activePackages.length === 0,
              },
              {
                mode: "individual",
                label: "Individual books",
                disabled: !selectedClassId || !academicYearId || activeBooks.length === 0,
              },
            ] as const
          ).map((opt) => (
            <label
              key={opt.mode}
              className={`radio-field cursor-pointer rounded-lg border px-3 py-2.5 text-xs font-semibold ${
                bookMode === opt.mode
                  ? "border-primary bg-primary-light/50 text-primary"
                  : "border-border-color bg-bg-card text-text-main"
              } ${"disabled" in opt && opt.disabled ? "cursor-not-allowed opacity-50" : ""}`}
            >
              <input
                type="radio"
                name="admission-book-mode"
                checked={bookMode === opt.mode}
                disabled={"disabled" in opt ? opt.disabled : false}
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

        {selectedClassId && !academicYearId && (
          <p className="text-xs font-medium text-warning">
            Set a current academic year before selecting books.
          </p>
        )}

        {bookMode === "package" && bookOptions.data && (
          <div className="space-y-3 rounded-lg border border-border-color bg-bg-card p-4">
            <FormField label="Course package" required>
              <select
                className={inputClass}
                required
                value={packageId}
                onChange={(event) => {
                  setPackageId(event.target.value);
                  setExcludedBookIds([]);
                }}
              >
                <option value="">Select package</option>
                {activePackages.map((item: Schemas["BookPackageRead"]) => (
                  <option key={item.id} value={item.id}>
                    {item.package_name} · Full price {formatMoney(item.package_price)}
                  </option>
                ))}
              </select>
            </FormField>

            {selectedPackage && (
              <fieldset className="rounded-lg border border-border-color bg-bg-inset p-3">
                <legend className="px-1.5 text-xs font-bold text-text-main">
                  Package books ({includedCount} of {selectedPackage.items.length} selected — uncheck
                  any book not purchased)
                </legend>
                <div className="mt-1 grid grid-cols-2 gap-2">
                  {selectedPackage.items.map((item: Schemas["BookPackageRead"]["items"][number]) => {
                    const isIncluded = !excludedBookIds.includes(item.book_id);
                    return (
                      <label
                        key={item.book_id}
                        className={`checkbox-field rounded-md border px-2.5 py-2 ${
                          isIncluded
                            ? "border-border-color bg-bg-card"
                            : "border-dashed border-warning-border bg-warning-bg/40 text-text-muted"
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={isIncluded}
                          onChange={(event) => {
                            const checked = event.target.checked;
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
            <legend className="px-1.5 text-xs font-bold text-text-main">
              Select individual books ({bookIds.length} selected)
            </legend>
            <div className="mt-1 grid grid-cols-2 gap-2">
              {activeBooks.map((item: Schemas["BookRead"]) => (
                <label
                  key={item.id}
                  className="checkbox-field rounded-md border border-border-color bg-bg-inset px-2.5 py-2"
                >
                  <input
                    type="checkbox"
                    checked={bookIds.includes(item.id)}
                    onChange={(event) =>
                      setBookIds((current) =>
                        event.target.checked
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
            {missingIndividualBooks && (
              <p className="mt-2 text-xs font-medium text-warning" role="alert">
                Select at least one book or choose “No books”.
              </p>
            )}
          </fieldset>
        )}
      </FormSection>

      <div className="flex items-center justify-end gap-2 border-t border-border-color pt-4">
        <button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={() => setDiscardOpen(true)}>
          Cancel
        </button>
        <button
          type="submit"
          className="btn btn-primary px-5 py-2 text-sm"
          disabled={pending || bookSelectionPending || missingIndividualBooks || missingPackage}
        >
          {pending ? "Saving Admission..." : "Save Admission"}
        </button>
      </div>
    </form>
    <ConfirmDialog
      open={discardOpen}
      title="Discard admission?"
      description="Unsaved admission form values will be discarded."
      confirmLabel="Discard form"
      cancelLabel="Keep editing"
      danger
      onCancel={() => setDiscardOpen(false)}
      onConfirm={() => {
        setDiscardOpen(false);
        onCancel();
      }}
    />
    </>
  );
}

function StudentProfilePanel({
  id,
  onClose,
  onEdit,
}: {
  id: number;
  onClose: () => void;
  onEdit: () => void;
}) {
  const [tab, setTab] = useState<"overview" | "enrollments" | "invoices" | "attendance">("overview");
  const detail = useStudentDetailQuery(id);
  const enrollments = useStudentEnrollmentsQuery(id);
  const invoices = useStudentInvoicesQuery(id);
  const attendance = useStudentAttendanceHistoryQuery(id);

  if (detail.isLoading) return <LoadingState label="Loading student profile..." />;
  if (detail.isError || !detail.data) {
    return <ErrorState label="Unable to load student profile." />;
  }
  const st = detail.data;

  return (
    <section className="card space-y-4 p-6">
      <div className="flex items-start justify-between border-b border-border-color pb-3">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-lg font-bold">{st.full_name}</h2>
            <StatusBadge status={st.status} />
          </div>
          <p className="text-xs text-text-muted">
            {st.admission_no} · Father: {st.father_name}
            {st.current_enrollment
              ? ` · ${st.current_enrollment.class_name} (${st.current_enrollment.year_name})`
              : ""}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button type="button" className="btn btn-secondary px-3 py-1.5 text-xs" onClick={onEdit}>
            Edit Student
          </button>
          <button
            type="button"
            className="btn btn-ghost p-1.5"
            onClick={onClose}
            aria-label="Close profile"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="flex gap-2 border-b border-border-color pb-2" role="tablist">
        {(
          [
            { id: "overview", label: "Overview" },
            { id: "enrollments", label: "Enrollments" },
            { id: "invoices", label: "Invoices" },
            { id: "attendance", label: "Attendance" },
          ] as const
        ).map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={tab === t.id}
            className={`rounded-md px-3 py-1.5 text-xs font-semibold ${
              tab === t.id ? "bg-primary text-text-inverse" : "text-text-secondary hover:bg-bg-muted"
            }`}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "overview" && (
        <div className="grid grid-cols-3 gap-4 rounded-xl bg-bg-inset p-4 text-sm">
          <div>
            <span className="block text-xs text-text-muted">Admission Date</span>
            <span className="font-semibold">{formatDate(st.admission_date)}</span>
          </div>
          <div>
            <span className="block text-xs text-text-muted">Contact Number</span>
            <span className="font-semibold">{st.contact_number || "—"}</span>
          </div>
          <div>
            <span className="block text-xs text-text-muted">Date of Birth / Gender</span>
            <span className="font-semibold">
              {formatDate(st.date_of_birth)} · {st.gender || "—"}
            </span>
          </div>
          <div className="col-span-3">
            <span className="block text-xs text-text-muted">Address</span>
            <span className="font-medium">{st.address || "—"}</span>
          </div>
        </div>
      )}

      {tab === "enrollments" && (
        <DataTable<Schemas["EnrollmentRead"]>
          columns={[
            {
              key: "roll",
              header: "Roll No",
              render: (r) => <span className="font-mono font-bold">#{r.roll_number}</span>,
            },
            { key: "year", header: "Academic Year", render: (r) => r.year_name },
            { key: "class", header: "Class", render: (r) => r.class_name },
            {
              key: "monthly",
              header: "Monthly Fee",
              align: "right",
              render: (r) => <MoneyText value={r.monthly_fee} />,
            },
            {
              key: "adm",
              header: "Admission Fee",
              align: "right",
              render: (r) => <MoneyText value={r.admission_fee} />,
            },
            { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
          ]}
          data={enrollments.data ?? []}
          rowKey={(r) => r.id}
          empty={<EmptyState title="No enrollment records" />}
        />
      )}

      {tab === "invoices" && (
        <DataTable<Schemas["InvoiceSummaryRead"]>
          columns={[
            { key: "no", header: "Invoice No", render: (r) => r.invoice_no },
            { key: "type", header: "Type", render: (r) => r.invoice_type },
            { key: "date", header: "Date", render: (r) => formatDate(r.invoice_date) },
            {
              key: "total",
              header: "Total",
              align: "right",
              render: (r) => <MoneyText value={r.total_amount} />,
            },
            { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
            {
              key: "print",
              header: "Print",
              align: "right",
              render: (r) => (
                <Link to={`/print/invoice/${r.id}`} className="btn btn-secondary px-2.5 py-1 text-xs">
                  Print
                </Link>
              ),
            },
          ]}
          data={invoices.data?.items ?? []}
          rowKey={(r) => r.id}
          empty={<EmptyState title="No invoices yet" />}
        />
      )}

      {tab === "attendance" && (
        <DataTable<Schemas["StudentAttendanceHistoryItem"]>
          columns={[
            { key: "date", header: "Date", render: (r) => formatDate(r.attendance_date) },
            { key: "class", header: "Class", render: (r) => `${r.class_name} (${r.year_name})` },
            { key: "status", header: "Status", render: (r) => <StatusBadge status={r.status} /> },
            { key: "remarks", header: "Remarks", render: (r) => r.remarks || "—" },
          ]}
          data={attendance.data ?? []}
          rowKey={(r) => r.id}
          empty={<EmptyState title="No attendance records" />}
        />
      )}
    </section>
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
  const updateEnrollment = useUpdateEnrollmentMutation(id);
  const toast = useToast();
  const [status, setStatus] = useState<Schemas["StudentStatusChangeRequest"]["status"]>("active");
  const [classId, setClassId] = useState("");
  const [monthlyFee, setMonthlyFee] = useState("0.00");
  const [discardOpen, setDiscardOpen] = useState(false);
  const [fields, setFields] = useState({
    full_name: "",
    father_name: "",
    contact_number: "",
    address: "",
    date_of_birth: "",
    gender: "",
  });

  useEffect(() => {
    if (!detail.data) return;
    const student = detail.data;
    setFields({
      full_name: student.full_name,
      father_name: student.father_name,
      contact_number: student.contact_number ?? "",
      address: student.address ?? "",
      date_of_birth: student.date_of_birth ?? "",
      gender: student.gender ?? "",
    });
    setStatus(student.status);
    setClassId(String(student.current_enrollment?.class_id ?? ""));
    setMonthlyFee(student.current_enrollment?.monthly_fee ?? "0.00");
  }, [detail.data]);

  const activeEnrollment = useMemo(
    () =>
      detail.data?.current_enrollment?.status === "active"
        ? detail.data.current_enrollment
        : null,
    [detail.data],
  );

  if (detail.isLoading) return <LoadingState label="Loading student details..." />;
  if (detail.isError || !detail.data) {
    return <ErrorState label="Unable to load this student. Close the editor and try again." />;
  }
  const student = detail.data;
  const set = (key: keyof typeof fields, value: string) =>
    setFields((current) => ({ ...current, [key]: value }));

  return (
    <>
    <form
      className="card space-y-4 p-6"
      onSubmit={async (event) => {
        event.preventDefault();
        try {
          await update.mutateAsync({
            full_name: fields.full_name.trim(),
            father_name: fields.father_name.trim(),
            contact_number: fields.contact_number || null,
            address: fields.address,
            date_of_birth: fields.date_of_birth || null,
            gender: fields.gender ? (fields.gender as "male" | "female" | "other") : null,
          });
          if (status !== student.status) {
            await statusMutation.mutateAsync({
              status,
              class_id: classId ? Number(classId) : undefined,
              monthly_fee: monthlyFee || undefined,
            });
          } else if (
            activeEnrollment &&
            (Number(classId) !== activeEnrollment.class_id ||
              monthlyFee !== activeEnrollment.monthly_fee)
          ) {
            await updateEnrollment.mutateAsync({
              enrollmentId: activeEnrollment.id,
              payload: {
                class_id: classId ? Number(classId) : undefined,
                monthly_fee: monthlyFee || undefined,
              },
            });
          }
          onSaved();
        } catch (error) {
          toast.pushToast("error", getFriendlyErrorMessage(error));
        }
      }}
    >
      <div className="flex items-center justify-between border-b border-border-color pb-3">
        <div>
          <h2 className="text-lg font-bold">Edit {student.admission_no}</h2>
          <p className="text-xs text-text-muted">
            Update contact details, current enrollment fee/class, and permitted status.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-ghost p-2"
          onClick={() => setDiscardOpen(true)}
          aria-label="Close editor"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
      <div className="grid grid-cols-3 gap-4">
        <FormField label="Student full name" required>
          <input
            className={inputClass}
            required
            value={fields.full_name}
            onChange={(e) => set("full_name", e.target.value)}
          />
        </FormField>
        <FormField label="Father's name" required>
          <input
            className={inputClass}
            required
            value={fields.father_name}
            onChange={(e) => set("father_name", e.target.value)}
          />
        </FormField>
        <FormField label="Contact number">
          <input
            className={inputClass}
            value={fields.contact_number}
            onChange={(e) => set("contact_number", e.target.value)}
          />
        </FormField>
        <FormField label="Date of birth">
          <input
            className={inputClass}
            type="date"
            value={fields.date_of_birth}
            onChange={(e) => set("date_of_birth", e.target.value)}
          />
        </FormField>
        <FormField label="Gender">
          <select
            className={inputClass}
            value={fields.gender}
            onChange={(e) => set("gender", e.target.value)}
          >
            <option value="">Not specified</option>
            <option value="male">Male</option>
            <option value="female">Female</option>
            <option value="other">Other</option>
          </select>
        </FormField>
        <FormField label="Status">
          <select
            className={inputClass}
            value={status}
            onChange={(e) => setStatus(e.target.value as typeof status)}
          >
            {student.status === "graduated" ? (
              <option value="graduated">Graduated</option>
            ) : (
              <>
                <option value="active">Active</option>
                <option value="left">Left</option>
              </>
            )}
          </select>
        </FormField>
        {(activeEnrollment || (status === "active" && student.status === "left")) && (
          <>
            <FormField label="Current Class">
              <select
                className={inputClass}
                required
                value={classId}
                onChange={(e) => setClassId(e.target.value)}
              >
                <option value="">Select class</option>
                {classOptions.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.class_name}
                  </option>
                ))}
              </select>
            </FormField>
            <FormField label="Monthly fee">
              <MoneyInput value={monthlyFee} onChange={setMonthlyFee} />
            </FormField>
          </>
        )}
        <FormField label="Address" className="col-span-3">
          <textarea
            className={`${inputClass} h-20 py-2`}
            value={fields.address}
            onChange={(e) => set("address", e.target.value)}
          />
        </FormField>
      </div>
      <div className="flex justify-end gap-2">
        <button type="button" className="btn btn-secondary px-4 py-2 text-sm" onClick={() => setDiscardOpen(true)}>
          Cancel
        </button>
        <button
          type="submit"
          className="btn btn-primary px-5 py-2 text-sm"
          disabled={update.isPending || statusMutation.isPending || updateEnrollment.isPending}
        >
          {update.isPending || statusMutation.isPending || updateEnrollment.isPending
            ? "Saving..."
            : "Save changes"}
        </button>
      </div>
    </form>
    <ConfirmDialog
      open={discardOpen}
      title="Discard student changes?"
      description="Unsaved changes to this student will be discarded."
      confirmLabel="Discard changes"
      cancelLabel="Keep editing"
      danger
      onCancel={() => setDiscardOpen(false)}
      onConfirm={() => {
        setDiscardOpen(false);
        onClose();
      }}
    />
    </>
  );
}
