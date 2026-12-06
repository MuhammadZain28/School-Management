import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, type Schemas } from "../../lib/api";

export const teacherKeys = {
  list: (q: string, status: string, page: number) => ["teachers", q, status, page] as const,
  detail: (id: number) => ["teacher", id] as const,
  attendance: (id: number) => ["teacher-attendance", id] as const,
};

export function useTeachersQuery(q: string, status: string, page = 1) {
  return useQuery<Schemas["TeacherListResponse"]>({
    queryKey: teacherKeys.list(q, status, page),
    queryFn: () => {
      const params = new URLSearchParams({ page: String(page), page_size: "25" });
      if (q.trim()) params.set("q", q.trim());
      if (status) params.set("status", status);
      return apiRequest<Schemas["TeacherListResponse"]>(`/api/v1/teachers?${params.toString()}`);
    },
  });
}

export function useTeacherQuery(id: number) {
  return useQuery<Schemas["TeacherRead"]>({
    queryKey: teacherKeys.detail(id),
    queryFn: () => apiRequest<Schemas["TeacherRead"]>(`/api/v1/teachers/${id}`),
  });
}

export function useTeacherAttendanceHistoryQuery(id: number) {
  return useQuery<Schemas["TeacherAttendanceHistoryItem"][]>({
    queryKey: teacherKeys.attendance(id),
    queryFn: () =>
      apiRequest<Schemas["TeacherAttendanceHistoryItem"][]>(`/api/v1/teachers/${id}/attendance`),
  });
}

export function useCreateTeacherMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["TeacherCreate"]) =>
      apiRequest<Schemas["TeacherRead"]>("/api/v1/teachers", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["teachers"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useUpdateTeacherMutation(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["TeacherUpdate"]) =>
      apiRequest<Schemas["TeacherRead"]>(`/api/v1/teachers/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["teachers"] });
      void qc.invalidateQueries({ queryKey: teacherKeys.detail(id) });
    },
  });
}

export function useUpdateTeacherStatusMutation(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["TeacherStatusUpdate"]) =>
      apiRequest<Schemas["TeacherRead"]>(`/api/v1/teachers/${id}/status`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["teachers"] });
      void qc.invalidateQueries({ queryKey: teacherKeys.detail(id) });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}
