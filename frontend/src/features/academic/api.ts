import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, type Schemas } from "../../lib/api";

export const academicKeys = {
  classes: ["classes"] as const,
  years: ["academic-years"] as const,
  promotionPreview: (targetId: number, fromId?: number) =>
    ["promotion-preview", targetId, fromId ?? null] as const,
};

export function useClassesQuery() {
  return useQuery<Schemas["SchoolClassRead"][]>({
    queryKey: academicKeys.classes,
    queryFn: () => apiRequest<Schemas["SchoolClassRead"][]>("/api/v1/classes"),
  });
}

export function useCreateClassMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["SchoolClassCreate"]) =>
      apiRequest<Schemas["SchoolClassRead"]>("/api/v1/classes", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: academicKeys.classes });
      void qc.invalidateQueries({ queryKey: ["book-options"] });
      void qc.invalidateQueries({ queryKey: ["promotion-preview"] });
    },
  });
}

export function useUpdateClassMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: Schemas["SchoolClassUpdate"] }) =>
      apiRequest<Schemas["SchoolClassRead"]>(`/api/v1/classes/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: academicKeys.classes });
      void qc.invalidateQueries({ queryKey: ["book-options"] });
      void qc.invalidateQueries({ queryKey: ["book-packages"] });
      void qc.invalidateQueries({ queryKey: ["promotion-preview"] });
      void qc.invalidateQueries({ queryKey: ["students"] });
      void qc.invalidateQueries({ queryKey: ["student"] });
    },
  });
}

export function useAcademicYearsQuery() {
  return useQuery<Schemas["AcademicYearRead"][]>({
    queryKey: academicKeys.years,
    queryFn: () => apiRequest<Schemas["AcademicYearRead"][]>("/api/v1/academic-years"),
  });
}

export function useCreateAcademicYearMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["AcademicYearCreate"]) =>
      apiRequest<Schemas["AcademicYearRead"]>("/api/v1/academic-years", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: academicKeys.years });
    },
  });
}

export function useUpdateAcademicYearMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: Schemas["AcademicYearUpdate"] }) =>
      apiRequest<Schemas["AcademicYearRead"]>(`/api/v1/academic-years/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: academicKeys.years });
    },
  });
}

export function useSetCurrentYearMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (yearId: number) =>
      apiRequest<Schemas["AcademicYearRead"]>(`/api/v1/academic-years/${yearId}/set-current`, {
        method: "POST",
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: academicKeys.years });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function usePromotionPreviewQuery(targetYearId: number | null, fromYearId?: number) {
  return useQuery({
    queryKey: academicKeys.promotionPreview(targetYearId ?? 0, fromYearId),
    enabled: targetYearId !== null && targetYearId > 0,
    queryFn: () => {
      const params = fromYearId ? `?from_year_id=${fromYearId}` : "";
      return apiRequest<Schemas["PromotionPreviewResponse"]>(
        `/api/v1/academic-years/${targetYearId}/promotion/preview${params}`,
      );
    },
  });
}

export function useCommitPromotionMutation(targetYearId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["PromotionCommitRequest"]) =>
      apiRequest<Schemas["PromotionCommitResult"]>(
        `/api/v1/academic-years/${targetYearId}/promotion/commit`,
        {
          method: "POST",
          body: JSON.stringify(payload),
        },
      ),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["promotion-preview"] });
      void qc.invalidateQueries({ queryKey: ["students"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}
