import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest, type Schemas } from "../../lib/api";

export const settingsKeys = {
  all: ["settings"] as const,
  health: ["health"] as const,
  sequences: ["settings", "sequences"] as const,
  voice: ["settings", "voice"] as const,
};

export function useHealthQuery() {
  return useQuery({
    queryKey: settingsKeys.health,
    queryFn: () => apiRequest<Schemas["HealthResponse"]>("/api/v1/health"),
    retry: 1,
    refetchOnWindowFocus: false,
  });
}

export function useSettingsQuery() {
  return useQuery({
    queryKey: settingsKeys.all,
    queryFn: () => apiRequest<Schemas["AppSettingsRead"]>("/api/v1/settings"),
  });
}

export function useUpdateSettingsMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["AppSettingsUpdate"]) =>
      apiRequest<Schemas["AppSettingsRead"]>("/api/v1/settings", {
        method: "PUT",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: settingsKeys.all });
      void qc.invalidateQueries({ queryKey: settingsKeys.voice });
    },
  });
}

export function useNumberSequencesQuery() {
  return useQuery({
    queryKey: settingsKeys.sequences,
    queryFn: () =>
      apiRequest<Schemas["NumberSequenceRead"][]>("/api/v1/settings/number-sequences"),
  });
}

export function useUpdateNumberSequenceMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      key,
      payload,
    }: {
      key: string;
      payload: Schemas["NumberSequenceUpdate"];
    }) =>
      apiRequest<Schemas["NumberSequenceRead"]>(`/api/v1/settings/number-sequences/${key}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: settingsKeys.sequences });
    },
  });
}

export function useVoiceSettingsQuery() {
  return useQuery({
    queryKey: settingsKeys.voice,
    queryFn: () => apiRequest<Schemas["VoiceSettings"]>("/api/v1/settings/voice"),
  });
}

export function useUpdateVoiceSettingsMutation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Schemas["VoiceSettingsUpdate"]) =>
      apiRequest<Schemas["VoiceSettings"]>("/api/v1/settings/voice", {
        method: "PUT",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: settingsKeys.voice });
      void qc.invalidateQueries({ queryKey: settingsKeys.all });
    },
  });
}

export function useTriggerBackupMutation() {
  return useMutation({
    mutationFn: () =>
      apiRequest<Schemas["BackupResult"]>("/api/v1/system/backup", {
        method: "POST",
      }),
  });
}
