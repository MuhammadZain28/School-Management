import { useCallback, useEffect, useState } from "react";
import { BriefcaseBusiness, Check, GraduationCap } from "lucide-react";
import { useToast } from "../../components/ToastProvider";
import { ErrorState, FormField, inputClass, LoadingState, PageHeading, Pagination } from "../../components/CrudUI";
import { getFriendlyErrorMessage } from "../../lib/errors";
import { todayIsoDate } from "../../lib/format";
import type { Schemas } from "../../lib/api";
import { useClassesQuery } from "../academic/api";
import { useVoiceAssistant } from "../voice/VoiceContext";
import {
  useSaveStudentAttendanceMutation,
  useSaveTeacherAttendanceMutation,
  useStudentAttendanceRosterQuery,
  useTeacherAttendanceRosterQuery,
} from "./api";

type AttendanceStatus = "present" | "absent" | "late" | "leave";
type AttendanceMode = "students" | "teachers";
const pageSize = 25;

const statusOptions: { value: AttendanceStatus; label: string }[] = [
  { value: "present", label: "Present" },
  { value: "absent", label: "Absent" },
  { value: "late", label: "Late" },
  { value: "leave", label: "Leave" },
];

export function AttendancePage({ defaultMode }: { defaultMode?: AttendanceMode }) {
  const [mode, setMode] = useState<AttendanceMode>(defaultMode ?? "students");
  const [classId, setClassId] = useState("");
  const [date, setDate] = useState(todayIsoDate());
  const [rosterSearch, setRosterSearch] = useState("");
  const [page, setPage] = useState(1);
  const { registerModuleBinding } = useVoiceAssistant();

  useEffect(() => {
    if (defaultMode) {
      setMode(defaultMode);
      setRosterSearch("");
      setPage(1);
    }
  }, [defaultMode]);
  const classes = useClassesQuery();
  const studentRoster = useStudentAttendanceRosterQuery(classId ? Number(classId) : null, date);
  const teacherRoster = useTeacherAttendanceRosterQuery(mode === "teachers" ? date : "");
  const saveStudents = useSaveStudentAttendanceMutation();
  const saveTeachers = useSaveTeacherAttendanceMutation();
  const toast = useToast();
  const students: Schemas["StudentAttendanceRosterItem"][] = mode === "students" ? studentRoster.data?.items ?? [] : [];
  const staff: Schemas["TeacherAttendanceRosterItem"][] = mode === "teachers" ? teacherRoster.data?.items ?? [] : [];
  const rosterKey = mode === "students"
    ? studentRoster.data?.items.map((item: Schemas["StudentAttendanceRosterItem"]) => `${item.enrollment_id}:${item.status ?? ""}:${item.remarks ?? ""}`).join("|") ?? ""
    : teacherRoster.data?.items.map((item: Schemas["TeacherAttendanceRosterItem"]) => `${item.teacher_id}:${item.status ?? ""}:${item.remarks ?? ""}`).join("|") ?? "";
  const [records, setRecords] = useState<Record<number, { status: AttendanceStatus; remarks: string }>>({});

  useEffect(() => {
    if (mode === "students" && studentRoster.data) {
      setRecords(Object.fromEntries(studentRoster.data.items.map((item: Schemas["StudentAttendanceRosterItem"]) => [
        item.enrollment_id,
        { status: item.status ?? "present", remarks: item.remarks ?? "" },
      ])));
    } else if (mode === "teachers" && teacherRoster.data) {
      setRecords(Object.fromEntries(teacherRoster.data.items.map((item: Schemas["TeacherAttendanceRosterItem"]) => [
        item.teacher_id,
        { status: item.status ?? "present", remarks: item.remarks ?? "" },
      ])));
    }
  }, [mode, date, classId, rosterKey, studentRoster.data, teacherRoster.data]);

  const pending = mode === "students" ? saveStudents.isPending : saveTeachers.isPending;
  const isLoading = classes.isLoading || (mode === "students" ? studentRoster.isLoading : teacherRoster.isLoading);
  const isError = classes.isError || (mode === "students" ? studentRoster.isError : teacherRoster.isError);
  const visibleCount = mode === "students" ? students.length : staff.length;
  const normalizedSearch = rosterSearch.trim().toLocaleLowerCase();
  const filteredStudents = normalizedSearch
    ? students.filter((row) =>
        `${row.roll_number} ${row.full_name} ${row.admission_no} ${row.father_name}`
          .toLocaleLowerCase()
          .includes(normalizedSearch),
      )
    : students;
  const filteredStaff = normalizedSearch
    ? staff.filter((row) => `${row.full_name} ${row.teacher_no} ${row.phone ?? ""}`.toLocaleLowerCase().includes(normalizedSearch))
    : staff;
  const filteredCount = mode === "students" ? filteredStudents.length : filteredStaff.length;
  const pageCount = Math.max(1, Math.ceil(filteredCount / pageSize));
  const currentPage = Math.min(page, pageCount);
  const visibleStudents = filteredStudents.slice((currentPage - 1) * pageSize, currentPage * pageSize);
  const visibleStaff = filteredStaff.slice((currentPage - 1) * pageSize, currentPage * pageSize);

  const saveAttendance = useCallback(async () => {
    try {
      if (mode === "students") {
        await saveStudents.mutateAsync({
          class_id: Number(classId),
          attendance_date: date,
          records: students.map((row: Schemas["StudentAttendanceRosterItem"]) => ({
            enrollment_id: row.enrollment_id,
            status: records[row.enrollment_id]?.status ?? "present",
            remarks: records[row.enrollment_id]?.remarks || null,
          })),
        });
      } else {
        await saveTeachers.mutateAsync({
          attendance_date: date,
          records: staff.map((row: Schemas["TeacherAttendanceRosterItem"]) => ({
            teacher_id: row.teacher_id,
            status: records[row.teacher_id]?.status ?? "present",
            remarks: records[row.teacher_id]?.remarks || null,
          })),
        });
      }
      toast.pushToast("success", `${visibleCount} attendance record(s) saved for ${date}.`);
    } catch (error) {
      toast.pushToast("error", getFriendlyErrorMessage(error));
    }
  }, [classId, date, mode, records, saveStudents, saveTeachers, staff, students, toast, visibleCount]);

  useEffect(() => {
    registerModuleBinding({
      getModuleContext: () => ({
        attendance_class_id: classId ? Number(classId) : null,
        attendance_date: date,
        attendance_count: visibleCount,
      }),
      onMarkAllPresent: () => {
        setRecords((current) =>
          Object.fromEntries(
            Object.keys(current).map((id) => [
              id,
              { ...current[Number(id)], status: "present" as const },
            ]),
          ),
        );
      },
      onSaveAttendanceConfirmed: () => {
        void saveAttendance();
      },
    });
    return () => registerModuleBinding(null);
  }, [classId, date, mode, registerModuleBinding, saveAttendance, visibleCount]);

  if (classes.isLoading) return <LoadingState label="Loading attendance options..." />;
  if (classes.isError || !classes.data) return <ErrorState label="Unable to load classes. Check the backend connection and try again." />;

  return (
    <div className="space-y-5">
      <section className="flex justify-between items-end">
        <PageHeading title="Attendance" description="Record and correct daily student or teacher attendance." />
        <div className="bg-bg-card shadow-md p-1 rounded-full flex gap-2" role="group" aria-label="Attendance type">
          <button type="button" className={`flex items-center gap-2 rounded-full px-4 py-2 text-sm ${mode === "students" ? "btn-primary" : ""}`} onClick={() => { setMode("students"); setRosterSearch(""); setPage(1); }}>
            <GraduationCap size={18} />Students
          </button>
          <button type="button" className={`flex items-center gap-2 rounded-full px-4 py-2 text-sm ${mode === "teachers" ? "btn-primary" : ""}`} onClick={() => { setMode("teachers"); setRosterSearch(""); setPage(1); }}>
            <BriefcaseBusiness size={18} />Teachers
          </button>
        </div>
      </section>
      <section className="card flex flex-wrap items-end gap-3 p-4">
        {mode === "students" && <FormField label="Class"><select className={`${inputClass} min-w-40`} value={classId} onChange={(e) => { setClassId(e.target.value); setPage(1); }}><option value="">Select class</option>{classes.data.map((item: Schemas["SchoolClassRead"]) => <option key={item.id} value={item.id}>{item.class_name}</option>)}</select></FormField>}
        <FormField label="Attendance date"><input className={inputClass} type="date" value={date} onChange={(e) => { setDate(e.target.value); setPage(1); }} /></FormField>
        <button type="button" className="btn btn-secondary px-3 py-2 text-sm" disabled={!visibleCount} onClick={() => setRecords((current) => Object.fromEntries(Object.keys(current).map((id) => [id, { ...current[Number(id)], status: "present" as const }])))}>Mark all present</button>
      </section>
      {isLoading ? <LoadingState label="Loading roster..." /> : isError ? <ErrorState label="Unable to load this attendance roster. Check the selected date and try again." /> : mode === "students" && !classId ? (
        <div className="card p-6 text-sm text-text-muted">Choose a class to load its student roster.</div>
      ) : (
        <section className="card p-4">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div><h2 className="text-lg font-bold">{mode === "students" ? studentRoster.data?.class_name ?? "Student roster" : "Teacher roster"}</h2><p className="text-xs text-text-muted">{mode === "students" ? studentRoster.data?.year_name : "Active staff"} · {filteredCount === visibleCount ? visibleCount : `${filteredCount} of ${visibleCount}`} record(s)</p></div>
            <button type="button" className="btn btn-primary px-4 py-2 text-sm" disabled={pending || !visibleCount} onClick={() => void saveAttendance()}><Check className="h-4 w-4" />{pending ? "Saving..." : "Save attendance"}</button>
          </div>
          {visibleCount > 0 && (
            <div className="mb-3 space-y-1">
              <FormField label={`Search ${mode === "students" ? "students" : "teachers"}`}>
                <input
                  className={inputClass}
                  type="search"
                  placeholder={mode === "students" ? "Name, admission no., or father" : "Name, teacher no., or phone"}
                  value={rosterSearch}
                  onChange={(event) => { setRosterSearch(event.target.value); setPage(1); }}
                />
              </FormField>
              <p className="text-xs text-text-muted">Search and pagination only change the visible rows; saving applies to the full roster.</p>
            </div>
          )}
          {mode === "students" ? students.length === 0 ? <p className="p-5 text-center text-sm text-text-muted">No active students are enrolled in this class.</p> : filteredStudents.length === 0 ? <p className="p-5 text-center text-sm text-text-muted">No students match this search.</p> : (
            <div className="space-y-2">{visibleStudents.map((row: Schemas["StudentAttendanceRosterItem"]) => <AttendanceRow key={row.enrollment_id} id={row.enrollment_id} primary={`Roll #${row.roll_number} · ${row.full_name} (${row.admission_no})`} secondary={`Father: ${row.father_name}`} value={records[row.enrollment_id]} onChange={(value) => setRecords((current) => ({ ...current, [row.enrollment_id]: value }))} />)}</div>
          ) : staff.length === 0 ? <p className="p-5 text-center text-sm text-text-muted">No active teachers in this roster.</p> : filteredStaff.length === 0 ? <p className="p-5 text-center text-sm text-text-muted">No teachers match this search.</p> : (
            <div className="space-y-2">{visibleStaff.map((row: Schemas["TeacherAttendanceRosterItem"]) => <AttendanceRow key={row.teacher_id} id={row.teacher_id} primary={`${row.full_name} (${row.teacher_no})`} secondary={row.phone ?? "No phone"} value={records[row.teacher_id]} onChange={(value) => setRecords((current) => ({ ...current, [row.teacher_id]: value }))} />)}</div>
          )}
          {visibleCount > 0 && <Pagination page={currentPage} pageSize={pageSize} total={filteredCount} onChange={setPage} />}
        </section>
      )}
    </div>
  );
}

function AttendanceRow({ id, primary, secondary, value, onChange }: {
  id: number;
  primary: string;
  secondary: string;
  value?: { status: AttendanceStatus; remarks: string };
  onChange: (value: { status: AttendanceStatus; remarks: string }) => void;
}) {
  const current = value ?? { status: "present" as const, remarks: "" };
  return (
    <div className="grid gap-3 rounded-lg border border-border-color bg-bg-inset p-3 sm:grid-cols-[minmax(12rem,1fr)_10rem_minmax(10rem,0.8fr)] sm:items-center">
      <div><p className="mb-0 font-semibold">{primary}</p><p className="text-xs text-text-muted">{secondary}</p></div>
      <label className="field-wrap"><span className="sr-only">Attendance status for record {id}</span><select className={inputClass} value={current.status} onChange={(e) => onChange({ ...current, status: e.target.value as AttendanceStatus })}>{statusOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label>
      <label className="field-wrap"><span className="sr-only">Remarks for record {id}</span><input className={inputClass} value={current.remarks} maxLength={500} placeholder="Optional remarks" onChange={(e) => onChange({ ...current, remarks: e.target.value })} /></label>
    </div>
  );
}
