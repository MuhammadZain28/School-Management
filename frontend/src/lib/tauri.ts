import { invoke } from "@tauri-apps/api/core";

export interface BackendConfig {
  url: string;
  secret: string;
}

export interface AppInfo {
  version: string;
  data_dir: string;
}

function isTauriRuntime(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

export async function getBackendConfig(): Promise<BackendConfig> {
  if (isTauriRuntime()) {
    try {
      return await invoke<BackendConfig>("get_backend_url");
    } catch {
      // Fallback for dev preview
    }
  }
  const envUrl = import.meta.env.VITE_API_BASE_URL as string | undefined;
  return {
    url: envUrl || "http://127.0.0.1:8000",
    secret: "",
  };
}

export async function getAppInfo(): Promise<AppInfo> {
  if (isTauriRuntime()) {
    try {
      return await invoke<AppInfo>("get_app_info");
    } catch {
      // Fallback
    }
  }
  return {
    version: "0.1.0",
    data_dir: "data",
  };
}

export async function openBackupFolder(folder?: string): Promise<void> {
  if (isTauriRuntime()) {
    await invoke("open_backup_folder", { folder: folder ?? null });
  }
}

export async function getDatabaseUrl(): Promise<string> {
  if (isTauriRuntime()) {
    return await invoke<string>("get_database_url");
  }
  return "";
}

export async function setDatabaseUrl(databaseUrl: string): Promise<void> {
  if (!isTauriRuntime()) {
    throw new Error("Database connection settings can only be changed in the desktop application.");
  }
  await invoke("set_database_url", { databaseUrl });
}
