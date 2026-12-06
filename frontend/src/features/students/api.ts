import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, type Schemas } from "../../lib/api";

export const studentKeys = {
  list: (q: string, classId: number | null, status: string, page: number) =>
    ["students", q, classId, status, page] as const,
  detail: (id: number) => ["student", id] as const,
  enrollments: (id: number) => ["student-enrollments", id] as const,
  invoices: (id: number) => ["student-invoices", id] as const,
  attendance: (id: number) => ["student-attendance-history", id] as const,
};

export function useStudentsQuery(q: string, classId: number | null, status: string, page = 1) {
  return useQuery<Schemas["StudentListResponse"]>({
    queryKey: studentKeys.list(q, classId, status, page),
    queryFn: () => {
      const params = new URLSearchParams({ page: String(page), page_size: "25" });
      if (q.trim()) params.set("q", q.trim());
      if (classId) params.set("class_id", String(classId));
      if (status) params.set("status", status);
      return apiRequest<Schemas["StudentListResponse"]>(`/api/v1/students?${params.toString()}`);
    },
  });
}

export function useStudentDetailQuery(id: number) {
  return useQuery<Schemas["StudentDetailRead"]>({
    queryKey: studentKeys.detail(id),
    queryFn: () => apiRequest<Schemas["StudentDetailRead"]>(`/api/v1/students/${id}`),
  });
}

export function useStudentEnrollmentsQuery(id: number) {
  return useQuery<Schemas["EnrollmentRead"][]>({
    queryKey: studentKeys.enrollments(id),
    queryFn: () => apiRequest<Schemas["EnrollmentRead"][]>(`/api/v1/students/${id}/enrollments`),
  });
}

export function useStudentInvoicesQuery(id: number) {
  return useQuery<Schemas["StudentInvoicesResponse"]>({
    queryKey: studentKeys.invoices(id),
    queryFn: () =>
      apiRequest<Schemas["StudentInvoicesResponse"]>(`/api/v1/students/${id}/invoices`),
  });
}

export function useStudentAttendanceHistoryQuery(id: number) {
  return useQuery<Schemas["StudentAttendanceHistoryItem"][]>({
    queryKey: studentKeys.attendance(id),
    queryFn: () =>
      apiRequest<Schemas["StudentAttendanceHistoryItem"][]>(
        `/api/v1/students/${id}/attendance`,
      ),
  });
}

export function useAdmitStudentMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["AdmissionCreateRequest"]) =>
      apiRequest<Schemas["AdmissionCreateResponse"]>("/api/v1/students/admissions", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["students"] });
      void qc.invalidateQueries({ queryKey: ["invoices"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useUpdateStudentMutation(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["StudentUpdateRequest"]) =>
      apiRequest<Schemas["StudentDetailRead"]>(`/api/v1/students/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["students"] });
      void qc.invalidateQueries({ queryKey: studentKeys.detail(id) });
    },
  });
}

export function useChangeStudentStatusMutation(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["StudentStatusChangeRequest"]) =>
      apiRequest<Schemas["StudentDetailRead"]>(`/api/v1/students/${id}/status`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["students"] });
      void qc.invalidateQueries({ queryKey: studentKeys.detail(id) });
      void qc.invalidateQueries({ queryKey: studentKeys.enrollments(id) });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useChangeStudentStatusAction() {
  const qc = useQueryClient();
  return useMutation<
    Schemas["StudentDetailRead"],
    Error,
    { id: number; payload: Schemas["StudentStatusChangeRequest"] }
  >({
    mutationFn: ({ id, payload }: { id: number; payload: Schemas["StudentStatusChangeRequest"] }) =>
      apiRequest<Schemas["StudentDetailRead"]>(`/api/v1/students/${id}/status`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (_data: Schemas["StudentDetailRead"], vars: { id: number; payload: Schemas["StudentStatusChangeRequest"] }) => {
      void qc.invalidateQueries({ queryKey: ["students"] });
      void qc.invalidateQueries({ queryKey: studentKeys.detail(vars.id) });
      void qc.invalidateQueries({ queryKey: studentKeys.enrollments(vars.id) });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useUpdateEnrollmentMutation(studentId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      enrollmentId,
      payload,
    }: {
      enrollmentId: number;
      payload: Schemas["EnrollmentUpdateRequest"];
    }) =>
      apiRequest<Schemas["EnrollmentRead"]>(`/api/v1/enrollments/${enrollmentId}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: studentKeys.detail(studentId) });
      void qc.invalidateQueries({ queryKey: studentKeys.enrollments(studentId) });
      void qc.invalidateQueries({ queryKey: ["students"] });
    },
  });
}
