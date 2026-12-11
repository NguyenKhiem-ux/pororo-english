"use client";

import { ApiError } from "./api-error";

type Marker = { version: string; sessionId: string | null };
type Tokens = { access_token: string; expires_in: number; session_id: string; session_expires_at: string };
type AuthReason = "expired" | "disabled" | "changed" | "logout";
class EndedSessionError extends ApiError {}
const tokenKey = "pororo-admin-token";
const markerKey = "pororo-auth-session"; // Non-secret version only; refresh credentials stay HttpOnly.
const listeners = new Set<(reason: AuthReason) => void>();
let started = false;
let channel: BroadcastChannel | null = null;
let observed: Marker | null = null;
let refreshPromise: { version: string; promise: Promise<string> } | null = null;

function marker(): Marker | null {
  const raw = localStorage.getItem(markerKey);
  if (!raw) return null;
  try {
    const value = JSON.parse(raw);
    return typeof value.version === "string" && (value.sessionId === null || typeof value.sessionId === "string") ? value : null;
  } catch { return null; }
}

function notify(reason: AuthReason) {
  listeners.forEach((listener) => listener(reason));
}

function clearAccess() { sessionStorage.removeItem(tokenKey); }

function writeMarker(value: Marker, reason?: AuthReason) {
  localStorage.setItem(markerKey, JSON.stringify(value));
  observed = value;
  channel?.postMessage({ type: "state", marker: value, reason });
}

function runtime() {
  if (started) return;
  observed = marker();
  function changed(reason: AuthReason = "changed") {
    const next = marker();
    if (next?.version !== observed?.version) {
      observed = next;
      clearAccess();
      notify(reason);
    }
  }
  window.addEventListener("storage", (event) => { if (event.key === markerKey) changed(); });
  if (typeof BroadcastChannel !== "undefined") {
    channel = new BroadcastChannel("pororo-auth");
    channel.onmessage = ({ data }) => {
      if (data?.type === "state") changed(data.reason ?? "changed");
      if (data?.type === "access" && typeof data.marker?.version === "string" && typeof data.marker?.sessionId === "string"
        && marker()?.version === data.marker.version && marker()?.sessionId === data.marker.sessionId) {
        const claims = tokenClaims(data.token);
        if (claims && claims.sid === data.marker.sessionId && claims.exp >= (tokenClaims(currentToken())?.exp ?? 0)) sessionStorage.setItem(tokenKey, data.token);
      }
    };
  }
  started = true;
}

function tokenClaims(token: string | null): { sid: string; exp: number } | null {
  try {
    const part = (token ?? "").split(".")[1];
    const value = JSON.parse(atob(part.replace(/-/g, "+").replace(/_/g, "/")));
    return typeof value.sid === "string" && typeof value.exp === "number" ? value : null;
  } catch { return null; }
}

function currentToken() {
  const token = sessionStorage.getItem(tokenKey);
  return tokenClaims(token)?.sid === marker()?.sessionId ? token : null;
}

function usable(token: string | null) {
  return (tokenClaims(token)?.exp ?? 0) * 1000 > Date.now() + 30_000;
}

export function sessionVersion() {
  runtime();
  return marker()?.version ?? "";
}

export function assertSessionVersion(version: string) {
  if (sessionVersion() !== version) throw new ApiError("Phiên đăng nhập đã thay đổi. Vui lòng thử lại.", 409, null);
}

export function assertSessionToken(token: string) {
  if (!marker()?.sessionId || tokenClaims(token)?.sid !== marker()?.sessionId) {
    throw new ApiError("Yêu cầu thuộc phiên đăng nhập cũ. Vui lòng thử lại.", 409, null);
  }
}

export function subscribeAuth(listener: (reason: AuthReason) => void) {
  runtime();
  listeners.add(listener);
  return () => { listeners.delete(listener); };
}

async function locked<T>(work: () => Promise<T>): Promise<T> {
  runtime();
  if (!navigator.locks) throw new ApiError("Trình duyệt chưa hỗ trợ quản lý phiên an toàn giữa các tab. Vui lòng cập nhật trình duyệt.", 0, null);
  return navigator.locks.request("pororo-auth-session", work);
}

async function authPost(path: string, body?: object, sessionId?: string | null) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15_000);
  try {
    return await fetch(`/api/auth/${path}`, {
      method: "POST", credentials: "same-origin", cache: "no-store", signal: controller.signal,
      headers: { "Content-Type": "application/json", "X-Pororo-CSRF": "1", ...(sessionId ? { "X-Pororo-Session": sessionId } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Không thể kết nối máy chủ. Vui lòng kiểm tra mạng và thử lại.", 0, null);
  } finally { clearTimeout(timeout); }
}

async function responseError(response: Response) {
  const data = await response.json().catch(() => null);
  return new ApiError(typeof data?.detail === "string" ? data.detail : `Yêu cầu xác thực thất bại (${response.status}).`, response.status, data?.detail);
}

function expire(expected: Marker, reason: AuthReason) {
  if (marker()?.version !== expected.version) return;
  clearAccess();
  writeMarker({ version: crypto.randomUUID(), sessionId: null }, reason);
  if (expected.sessionId || reason === "logout" || reason === "disabled") notify(reason);
}

function accept(data: Tokens, expected: Marker) {
  assertSessionVersion(expected.version);
  if (!data.access_token || tokenClaims(data.access_token)?.sid !== data.session_id || (expected.sessionId && expected.sessionId !== data.session_id)) {
    throw new ApiError("Máy chủ trả dữ liệu phiên không hợp lệ.", 500, null);
  }
  const next = { ...expected, sessionId: data.session_id };
  writeMarker(next);
  sessionStorage.setItem(tokenKey, data.access_token);
  channel?.postMessage({ type: "access", marker: next, token: data.access_token });
  return data.access_token;
}

async function refresh(expected: Marker, force = false): Promise<string> {
  if (refreshPromise?.version === expected.version) return refreshPromise.promise;
  const task = locked(async () => {
    assertSessionVersion(expected.version);
    if (!force && usable(currentToken())) return currentToken()!;
    const response = await authPost("refresh", undefined, expected.sessionId);
    assertSessionVersion(expected.version);
    if (response.status === 401 || (response.status === 403 && response.headers.get("X-Pororo-Auth-Error") === "account_disabled")) {
      const reason = response.status === 403 ? "disabled" : "expired";
      const error = await responseError(response);
      assertSessionVersion(expected.version);
      expire(expected, reason);
      throw new EndedSessionError(error.message, error.status, error.detail);
    }
    if (!response.ok) throw await responseError(response);
    const data: Tokens = await response.json();
    return accept(data, expected);
  });
  refreshPromise = { version: expected.version, promise: task };
  try { return await task; }
  finally { if (refreshPromise?.promise === task) refreshPromise = null; }
}

export async function restoreSession(): Promise<string | null> {
  runtime();
  let expected = marker();
  if (!expected) {
    expected = { version: crypto.randomUUID(), sessionId: null };
    writeMarker(expected);
  }
  // Do not trust a cached access token on reload; verify the browser's refresh session.
  try { return await refresh(expected, true); }
  catch (error) {
    if (error instanceof EndedSessionError) return null;
    throw error;
  }
}

export async function loginSession(email: string, password: string): Promise<string> {
  const before = sessionVersion();
  return locked(async () => {
    assertSessionVersion(before);
    clearAccess();
    const expected = { version: crypto.randomUUID(), sessionId: null };
    writeMarker(expected, "changed");
    const response = await authPost("login", { email, password });
    assertSessionVersion(expected.version);
    if (!response.ok) throw await responseError(response);
    return accept(await response.json(), expected);
  });
}

export async function logoutSession(): Promise<void> {
  const expected = marker();
  if (!expected) return;
  return locked(async () => {
    assertSessionVersion(expected.version);
    const response = await authPost("logout", undefined, expected.sessionId);
    assertSessionVersion(expected.version);
    if (!response.ok) throw await responseError(response);
    expire(expected, "logout");
  });
}

export async function authenticatedFetch(path: string, options: RequestInit = {}): Promise<Response> {
  runtime();
  const expected = marker();
  if (!expected?.sessionId) throw new ApiError("Vui lòng đăng nhập lại.", 401, null);
  let access = currentToken();
  if (!usable(access)) access = await refresh(expected);
  const send = async (token: string) => {
    assertSessionVersion(expected.version);
    if (options.signal?.aborted) throw new DOMException("Aborted", "AbortError");
    const headers = new Headers(options.headers);
    headers.set("Authorization", `Bearer ${token}`);
    let response: Response;
    try { response = await fetch(`/api${path}`, { ...options, headers, credentials: "same-origin", cache: "no-store" }); }
    catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") throw error;
      throw new ApiError("Không thể kết nối máy chủ. Vui lòng kiểm tra mạng và thử lại.", 0, null);
    }
    assertSessionVersion(expected.version);
    return response;
  };
  let response = await send(access!);
  if (response.status === 401 && response.headers.get("X-Pororo-Auth-Error") === "access_expired") {
    // The Backend emits this code before entering any business handler. Never retry network/5xx writes.
    if (options.body instanceof ReadableStream) throw new ApiError("Không thể gửi lại nội dung dạng stream. Vui lòng thử lại.", 401, null);
    access = currentToken() !== access && usable(currentToken()) ? currentToken() : await refresh(expected, true);
    response = await send(access!); // Exactly one retry, including for mutations.
  }
  if (response.status === 401) expire(expected, "expired");
  else if (response.status === 403 && response.headers.get("X-Pororo-Auth-Error") === "account_disabled") expire(expected, "disabled");
  return response;
}
