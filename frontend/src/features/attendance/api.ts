import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, type Schemas } from "../../lib/api";

export const attendanceKeys = {
  students: (classId: number, date: string) => ["attendance-students", classId, date] as const,
  teachers: (date: string) => ["attendance-teachers", date] as const,
};

export function useStudentAttendanceRosterQuery(classId: number | null, date: string) {
  return useQuery<Schemas["StudentAttendanceRosterResponse"]>({
    queryKey: attendanceKeys.students(classId ?? 0, date),
    enabled: Boolean(classId && date),
    queryFn: () =>
      apiRequest<Schemas["StudentAttendanceRosterResponse"]>(
        `/api/v1/attendance/students?class_id=${classId}&date=${date}`,
      ),
  });
}

export function useSaveStudentAttendanceMutation() {
  const qc = useQueryClient();
  return useMutation<
    Schemas["AttendanceSaveResult"],
    Error,
    Schemas["StudentAttendanceSaveRequest"]
  >({
    mutationFn: (payload: Schemas["StudentAttendanceSaveRequest"]) =>
      apiRequest<Schemas["AttendanceSaveResult"]>("/api/v1/attendance/students", {
        method: "PUT",
        body: JSON.stringify(payload),
      }),
    onSuccess: (_data: Schemas["AttendanceSaveResult"], vars: Schemas["StudentAttendanceSaveRequest"]) => {
      void qc.invalidateQueries({
        queryKey: attendanceKeys.students(vars.class_id, vars.attendance_date),
      });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useTeacherAttendanceRosterQuery(date: string) {
  return useQuery<Schemas["TeacherAttendanceRosterResponse"]>({
    queryKey: attendanceKeys.teachers(date),
    enabled: Boolean(date),
    queryFn: () =>
      apiRequest<Schemas["TeacherAttendanceRosterResponse"]>(
        `/api/v1/attendance/teachers?date=${date}`,
      ),
  });
}

export function useSaveTeacherAttendanceMutation() {
  const qc = useQueryClient();
  return useMutation<
    Schemas["AttendanceSaveResult"],
    Error,
    Schemas["TeacherAttendanceSaveRequest"]
  >({
    mutationFn: (payload: Schemas["TeacherAttendanceSaveRequest"]) =>
      apiRequest<Schemas["AttendanceSaveResult"]>("/api/v1/attendance/teachers", {
        method: "PUT",
        body: JSON.stringify(payload),
      }),
    onSuccess: (_data: Schemas["AttendanceSaveResult"], vars: Schemas["TeacherAttendanceSaveRequest"]) => {
      void qc.invalidateQueries({
        queryKey: attendanceKeys.teachers(vars.attendance_date),
      });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}
