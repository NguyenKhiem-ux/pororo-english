import { authenticatedFetch, assertSessionToken, assertSessionVersion, sessionVersion } from "./auth-session";
import { ApiError } from "./api-error";
export { ApiError } from "./api-error";

export async function apiRequest<T>(token: string, path: string, options: RequestInit = {}): Promise<T> {
  const version = sessionVersion();
  assertSessionToken(token);
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const response = await authenticatedFetch(path, {
    ...options,
    headers,
    cache: "no-store",
  });
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  assertSessionVersion(version);
  if (!response.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail)
      ? detail.map((item: { loc?: (string | number)[]; msg: string }) => `${item.loc?.slice(1).join(".")}: ${item.msg}`).join("; ")
      : typeof detail === "string" ? detail : `Yêu cầu thất bại (${response.status})`;
    throw new ApiError(message, response.status, detail);
  }
  return data as T;
}

export function adminRequest<T>(token: string, path: string, options: RequestInit = {}): Promise<T> {
  return apiRequest<T>(token, `/admin${path}`, options);
}

export async function loadApiOptions<T>(token: string, path: string, signal: AbortSignal, limit = 100): Promise<T[]> {
  const items: T[] = [];
  while (true) {
    const separator = path.includes("?") ? "&" : "?";
    const page = await apiRequest<{ items: T[]; total: number }>(token, `${path}${separator}limit=${limit}&offset=${items.length}`, { signal });
    items.push(...page.items);
    if (items.length >= page.total || page.items.length === 0) return items;
  }
}

export async function loadAdminOptions<T>(token: string, path: string, signal: AbortSignal): Promise<T[]> {
  return loadApiOptions<T>(token, `/admin${path}`, signal);
}

