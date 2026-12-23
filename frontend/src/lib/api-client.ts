// Calls Django from the browser.
//
// The access token lives only in this variable. It is gone after a page reload, and then
// the HttpOnly refresh cookie gets a new one. Never put tokens in localStorage.

import type { Face } from "./api";

export type User = {
  id: number;
  email: string;
  username: string;
  is_email_verified: boolean;
  site_language: "uz" | "en" | "ru";
  profile: Face;
};

export type LoginAnswer = { access: string; user: User };

export type ApiError = { code: string; fields: Record<string, string[]> };

export type ApiResult<T> = { ok: true; data: T } | { ok: false; status: number; error: ApiError };

let accessToken: string | null = null;
let refreshing: Promise<RefreshResult> | null = null;

/** "unknown" means that the server did not answer, so we cannot say who this is. */
export type RefreshResult = { status: "user"; user: User } | { status: "guest" } | { status: "unknown" };

export function setAccessToken(token: string | null) {
  accessToken = token;
}

async function send<T>(method: string, path: string, body?: unknown): Promise<ApiResult<T>> {
  // For a file, the browser itself writes the content type.
  const isForm = body instanceof FormData;
  const headers: Record<string, string> = isForm ? {} : { "Content-Type": "application/json" };
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  try {
    const response = await fetch(`/api/v1/${path}`, {
      method,
      headers,
      body: body === undefined || isForm ? body : JSON.stringify(body),
    });
    if (response.ok && response.headers.has("Content-Disposition")) {
      return { ok: true, data: (await response.blob()) as T };
    }
    const text = await response.text();
    if (response.ok) return { ok: true, data: (text ? JSON.parse(text) : null) as T };
    const error = text.startsWith("{") ? JSON.parse(text) : {};
    return {
      ok: false,
      status: response.status,
      error: { code: error.code ?? "server", fields: error.fields ?? {} },
    };
  } catch {
    return { ok: false, status: 0, error: { code: "network", fields: {} } };
  }
}

/** Get a new access token with the refresh cookie. Calls at the same time share one request. */
export function refresh(): Promise<RefreshResult> {
  refreshing ??= (async (): Promise<RefreshResult> => {
    accessToken = null;
    const result = await send<LoginAnswer | null>("POST", "auth/refresh");
    if (!result.ok) return { status: result.status === 401 ? "guest" : "unknown" };
    if (!result.data) return { status: "guest" };
    accessToken = result.data.access;
    return { status: "user", user: result.data.user };
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

/** One request. If the access token is too old, get a new one and try once more. */
export async function api<T = null>(
  method: "GET" | "POST" | "PATCH" | "PUT" | "DELETE",
  path: string,
  body?: unknown,
) {
  const result = await send<T>(method, path, body);
  if (result.ok || result.status !== 401) return result;
  const login = await refresh();
  return login.status === "user" ? send<T>(method, path, body) : result;
}
