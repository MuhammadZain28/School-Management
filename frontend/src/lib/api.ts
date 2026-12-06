import createClient from "openapi-fetch";
import type { components, paths } from "./api-types";
import { ApiError, type ApiErrorBody } from "./errors";
import { getBackendConfig } from "./tauri";

export type Schemas = components["schemas"];

let cachedBaseUrl: string | null = null;
let cachedSecret = "";
const authTokenKey = "school-admin-session";

export function getAuthToken(): string | null {
  return window.sessionStorage.getItem(authTokenKey);
}

export function setAuthToken(token: string): void {
  window.sessionStorage.setItem(authTokenKey, token);
}

export function clearAuthToken(): void {
  window.sessionStorage.removeItem(authTokenKey);
}

async function resolveConfig(): Promise<{ url: string; secret: string }> {
  if (cachedBaseUrl === null) {
    const cfg = await getBackendConfig();
    cachedBaseUrl = cfg.url.replace(/\/+$/, "");
    cachedSecret = cfg.secret;
  }
  return { url: cachedBaseUrl, secret: cachedSecret };
}

export async function getApiBaseUrl(): Promise<string> {
  const cfg = await resolveConfig();
  return cfg.url;
}

export async function getApiClient() {
  const { url, secret } = await resolveConfig();
  const headers: Record<string, string> = {};
  const token = getAuthToken();
  if (secret) headers["X-App-Secret"] = secret;
  if (token) headers.Authorization = `Bearer ${token}`;
  return createClient<paths>({
    baseUrl: url,
    headers: Object.keys(headers).length ? headers : undefined,
  });
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const { url, secret } = await resolveConfig();
  const headers = new Headers(init.headers);
  const token = getAuthToken();
  if (secret) {
    headers.set("X-App-Secret", secret);
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let res: Response;
  try {
    res = await fetch(`${url}${path}`, {
      ...init,
      headers,
    });
  } catch {
    throw new ApiError("NETWORK_ERROR", "Backend service is not reachable.", 0);
  }

  if (!res.ok) {
    if (res.status === 401 && getAuthToken()) {
      clearAuthToken();
      window.dispatchEvent(new Event("school-admin-session-expired"));
    }
    let body: ApiErrorBody = {};
    try {
      body = (await res.json()) as ApiErrorBody;
    } catch {
      // Non-JSON error body
    }
    throw new ApiError(
      body.code || `HTTP_${res.status}`,
      body.message || `Request failed with status ${res.status}`,
      res.status,
      body.details,
    );
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export async function downloadCsv(path: string, filename: string): Promise<void> {
  const { url, secret } = await resolveConfig();
  const headers = new Headers();
  const token = getAuthToken();
  if (secret) {
    headers.set("X-App-Secret", secret);
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const res = await fetch(`${url}${path}`, { headers });
  if (!res.ok) {
    throw new ApiError("EXPORT_FAILED", `CSV export failed (${res.status})`, res.status);
  }
  const blob = await res.blob();
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(objectUrl);
}
