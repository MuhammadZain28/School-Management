import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, type Schemas } from "../../lib/api";

export const feeKeys = {
  feeTypes: ["fee-types"] as const,
  invoices: (filters: Record<string, string | number | boolean | undefined>) =>
    ["invoices", filters] as const,
  invoice: (id: number) => ["invoice", id] as const,
  payments: (q: string, page: number) => ["payments", q, page] as const,
  payment: (id: number) => ["payment", id] as const,
};

export function useFeeTypesQuery() {
  return useQuery<Schemas["FeeTypeRead"][]>({
    queryKey: feeKeys.feeTypes,
    queryFn: () => apiRequest<Schemas["FeeTypeRead"][]>("/api/v1/fee-types"),
  });
}

export function useCreateFeeTypeMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["FeeTypeCreate"]) =>
      apiRequest<Schemas["FeeTypeRead"]>("/api/v1/fee-types", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: feeKeys.feeTypes });
    },
  });
}

export function useUpdateFeeTypeMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: Schemas["FeeTypeUpdate"] }) =>
      apiRequest<Schemas["FeeTypeRead"]>(`/api/v1/fee-types/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: feeKeys.feeTypes });
    },
  });
}

export function useInvoicesQuery(filters: {
  q?: string;
  status?: string;
  class_id?: number;
  outstanding_only?: boolean;
  page?: number;
}) {
  return useQuery<Schemas["InvoiceListResponse"]>({
    queryKey: feeKeys.invoices(filters),
    queryFn: () => {
      const params = new URLSearchParams({
        page: String(filters.page ?? 1),
        page_size: "25",
      });
      if (filters.q?.trim()) params.set("q", filters.q.trim());
      if (filters.status) params.set("status", filters.status);
      if (filters.class_id) params.set("class_id", String(filters.class_id));
      if (filters.outstanding_only) params.set("outstanding_only", "true");
      return apiRequest<Schemas["InvoiceListResponse"]>(`/api/v1/invoices?${params.toString()}`);
    },
  });
}

export function useInvoiceDetailQuery(id: number | null) {
  return useQuery<Schemas["InvoiceDetailRead"]>({
    queryKey: feeKeys.invoice(id ?? 0),
    enabled: Boolean(id && id > 0),
    queryFn: () => apiRequest<Schemas["InvoiceDetailRead"]>(`/api/v1/invoices/${id}`),
  });
}

export function usePreviewInvoiceMutation() {
  return useMutation({
    mutationFn: (payload: Schemas["InvoicePreviewRequest"]) =>
      apiRequest<Schemas["InvoicePreviewResponse"]>("/api/v1/invoices/preview", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
  });
}

export function useCreateInvoiceDraftMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["InvoicePreviewRequest"]) =>
      apiRequest<Schemas["InvoiceDetailRead"]>("/api/v1/invoices", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["invoices"] });
    },
  });
}

export function useUpdateInvoiceDraftMutation(id: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["InvoicePreviewRequest"]) =>
      apiRequest<Schemas["InvoiceDetailRead"]>(`/api/v1/invoices/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["invoices"] });
      void qc.invalidateQueries({ queryKey: feeKeys.invoice(id) });
    },
  });
}

export function useIssueInvoiceMutation() {
  const qc = useQueryClient();
  return useMutation<Schemas["InvoiceDetailRead"], Error, number>({
    mutationFn: (id: number) =>
      apiRequest<Schemas["InvoiceDetailRead"]>(`/api/v1/invoices/${id}/issue`, {
        method: "POST",
      }),
    onSuccess: (_data: Schemas["InvoiceDetailRead"], id: number) => {
      void qc.invalidateQueries({ queryKey: ["invoices"] });
      void qc.invalidateQueries({ queryKey: feeKeys.invoice(id) });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useCancelInvoiceMutation() {
  const qc = useQueryClient();
  return useMutation<Schemas["InvoiceDetailRead"], Error, { id: number; reason: string }>({
    mutationFn: ({ id, reason }: { id: number; reason: string }) =>
      apiRequest<Schemas["InvoiceDetailRead"]>(`/api/v1/invoices/${id}/cancel`, {
        method: "POST",
        body: JSON.stringify({ reason }),
      }),
    onSuccess: (_data: Schemas["InvoiceDetailRead"], vars: { id: number; reason: string }) => {
      void qc.invalidateQueries({ queryKey: ["invoices"] });
      void qc.invalidateQueries({ queryKey: feeKeys.invoice(vars.id) });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function usePayInvoiceMutation() {
  const qc = useQueryClient();
  return useMutation<
    Schemas["PaymentDetailRead"],
    Error,
    { invoiceId: number; payload: Schemas["PaymentCreateRequest"] }
  >({
    mutationFn: ({
      invoiceId,
      payload,
    }: {
      invoiceId: number;
      payload: Schemas["PaymentCreateRequest"];
    }) =>
      apiRequest<Schemas["PaymentDetailRead"]>(`/api/v1/invoices/${invoiceId}/payments`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (_data: Schemas["PaymentDetailRead"], vars: { invoiceId: number; payload: Schemas["PaymentCreateRequest"] }) => {
      void qc.invalidateQueries({ queryKey: ["invoices"] });
      void qc.invalidateQueries({ queryKey: feeKeys.invoice(vars.invoiceId) });
      void qc.invalidateQueries({ queryKey: ["payments"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
}

export function useMonthlyGenerateMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["MonthlyGenerateRequest"]) =>
      apiRequest<Schemas["MonthlyGenerateResponse"]>("/api/v1/invoices/monthly/generate", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["invoices"] });
    },
  });
}

export function usePaymentsQuery(q: string, page = 1) {
  return useQuery<Schemas["PaymentListResponse"]>({
    queryKey: feeKeys.payments(q, page),
    queryFn: () => {
      const params = new URLSearchParams({ page: String(page), page_size: "25" });
      if (q.trim()) params.set("q", q.trim());
      return apiRequest<Schemas["PaymentListResponse"]>(`/api/v1/payments?${params.toString()}`);
    },
  });
}

export function usePaymentDetailQuery(id: number | null) {
  return useQuery<Schemas["PaymentDetailRead"]>({
    queryKey: feeKeys.payment(id ?? 0),
    enabled: Boolean(id && id > 0),
    queryFn: () => apiRequest<Schemas["PaymentDetailRead"]>(`/api/v1/payments/${id}`),
  });
}
