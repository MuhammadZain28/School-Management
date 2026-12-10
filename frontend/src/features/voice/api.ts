import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, type Schemas } from "../../lib/api";

export const voiceKeys = {
  catalogue: ["voice", "catalogue"] as const,
};

export function useVoiceCatalogueQuery() {
  return useQuery<Schemas["VoiceCommandCatalogItem"][]>({
    queryKey: voiceKeys.catalogue,
    queryFn: () => apiRequest<Schemas["VoiceCommandCatalogItem"][]>("/api/v1/voice/catalogue"),
  });
}

export function useVoiceTurnMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["VoiceTurnRequest"]) =>
      apiRequest<Schemas["VoiceTurnResponse"]>("/api/v1/voice/turn", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (data: Schemas["VoiceTurnResponse"]) => {
      if (data.admission_result || data.ui_action === "invoice_issued") {
        void qc.invalidateQueries({ queryKey: ["students"] });
        void qc.invalidateQueries({ queryKey: ["invoices"] });
        void qc.invalidateQueries({ queryKey: ["dashboard"] });
      }
    },
  });
}

export function useConfirmVoiceCommandMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      commandId,
      payload,
    }: {
      commandId: number;
      payload: Schemas["VoiceConfirmRequest"];
    }) =>
      apiRequest<Schemas["VoiceConfirmResponse"]>(`/api/v1/voice/commands/${commandId}/confirm`, {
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

export function useCancelVoiceCommandMutation() {
  return useMutation({
    mutationFn: (commandId: number) =>
      apiRequest<Schemas["VoiceCancelResponse"]>(`/api/v1/voice/commands/${commandId}/cancel`, {
        method: "POST",
      }),
  });
}

export function useCloseVoiceSessionMutation() {
  return useMutation({
    mutationFn: (sessionId: string) =>
      apiRequest<Schemas["VoiceSessionCloseResponse"]>(`/api/v1/voice/sessions/${sessionId}/close`, {
        method: "POST",
      }),
  });
}
