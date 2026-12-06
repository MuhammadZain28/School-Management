import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, type Schemas } from "../../lib/api";

export const booksKeys = {
  books: (classId?: number) => ["books", classId ?? "all"] as const,
  packages: (classId?: number, yearId?: number) =>
    ["book-packages", classId ?? "all", yearId ?? "all"] as const,
  options: (classId: number, yearId: number) => ["book-options", classId, yearId] as const,
};

export function useBooksQuery(classId?: number) {
  return useQuery<Schemas["BookRead"][]>({
    queryKey: booksKeys.books(classId),
    queryFn: () => {
      const qs = classId ? `?class_id=${classId}` : "";
      return apiRequest<Schemas["BookRead"][]>(`/api/v1/books${qs}`);
    },
  });
}

export function useCreateBookMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["BookCreate"]) =>
      apiRequest<Schemas["BookRead"]>("/api/v1/books", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["books"] });
      void qc.invalidateQueries({ queryKey: ["book-packages"] });
      void qc.invalidateQueries({ queryKey: ["book-options"] });
    },
  });
}

export function useUpdateBookMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: Schemas["BookUpdate"] }) =>
      apiRequest<Schemas["BookRead"]>(`/api/v1/books/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["books"] });
      void qc.invalidateQueries({ queryKey: ["book-packages"] });
      void qc.invalidateQueries({ queryKey: ["book-options"] });
    },
  });
}

export function usePackagesQuery(classId?: number, academicYearId?: number) {
  return useQuery<Schemas["BookPackageRead"][]>({
    queryKey: booksKeys.packages(classId, academicYearId),
    queryFn: () => {
      const params = new URLSearchParams();
      if (classId) params.set("class_id", String(classId));
      if (academicYearId) params.set("academic_year_id", String(academicYearId));
      const qs = params.toString();
      return apiRequest<Schemas["BookPackageRead"][]>(`/api/v1/book-packages${qs ? `?${qs}` : ""}`);
    },
  });
}

export function useCreatePackageMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["BookPackageCreate"]) =>
      apiRequest<Schemas["BookPackageRead"]>("/api/v1/book-packages", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["book-packages"] });
      void qc.invalidateQueries({ queryKey: ["book-options"] });
    },
  });
}

export function useUpdatePackageMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: Schemas["BookPackageUpdate"] }) =>
      apiRequest<Schemas["BookPackageRead"]>(`/api/v1/book-packages/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["book-packages"] });
      void qc.invalidateQueries({ queryKey: ["book-options"] });
    },
  });
}

export function useReplacePackageItemsMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, book_ids }: { id: number; book_ids: number[] }) =>
      apiRequest<Schemas["BookPackageRead"]>(`/api/v1/book-packages/${id}/items`, {
        method: "PUT",
        body: JSON.stringify({ book_ids }),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["book-packages"] });
      void qc.invalidateQueries({ queryKey: ["book-options"] });
    },
  });
}

export function useCopyPackagesMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["CopyPackagesRequest"]) =>
      apiRequest<Schemas["CopyPackagesResult"]>("/api/v1/book-packages/copy", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["book-packages"] });
    },
  });
}

export function useClassBookOptionsQuery(classId: number | null, academicYearId: number | null) {
  return useQuery<Schemas["ClassBookOptionsResponse"]>({
    queryKey: booksKeys.options(classId ?? 0, academicYearId ?? 0),
    enabled: Boolean(classId && academicYearId),
    queryFn: () =>
      apiRequest<Schemas["ClassBookOptionsResponse"]>(
        `/api/v1/classes/${classId}/book-options?academic_year_id=${academicYearId}`,
      ),
  });
}
