import type { User } from "./types";

export const API_BASE = (process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const listeners = new Set<() => void>();
let currentUser: User | null = null;
export const authStore = {
  subscribe(listener: () => void) { listeners.add(listener); return () => { listeners.delete(listener); }; },
  snapshot: () => currentUser,
  serverSnapshot: () => null,
  hydrate() {
    try { currentUser = JSON.parse(sessionStorage.getItem("proptrust-user") || "null"); } catch { currentUser = null; }
    listeners.forEach(listener => listener());
  },
  set(user: User | null, token?: string) {
    currentUser = user;
    if (user && token) { sessionStorage.setItem("proptrust-token", token); sessionStorage.setItem("proptrust-user", JSON.stringify(user)); }
    else { sessionStorage.removeItem("proptrust-token"); sessionStorage.removeItem("proptrust-user"); }
    listeners.forEach(listener => listener());
  },
};

export class ApiError extends Error {
  constructor(public code: string, message: string, public status: number) { super(message); }
}
export function notify(message: string, kind: "success" | "error" = "success") {
  if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent("proptrust-toast", { detail: { message, kind } }));
}
export async function api<T>(path: string, options: { method?: string; body?: unknown; form?: FormData; public?: boolean } = {}): Promise<T> {
  const token = typeof window !== "undefined" && !options.public ? sessionStorage.getItem("proptrust-token") : null;
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.body !== undefined) headers["Content-Type"] = "application/json";
  let response: Response;
  try { response = await fetch(`${API_BASE}${path}`, { method: options.method || "GET", headers, body: options.form || (options.body !== undefined ? JSON.stringify(options.body) : undefined), cache: "no-store" }); }
  catch { throw new ApiError("network_error", "Cannot reach PropTrust API. Check that the backend is running and the API URL is correct.", 0); }
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    const error = new ApiError(data?.error?.code || "request_failed", data?.error?.message || `Request failed (${response.status})`, response.status);
    if (response.status === 401 && token) { authStore.set(null); notify("Your session expired. Please sign in again.", "error"); }
    throw error;
  }
  return response.json() as Promise<T>;
}
export async function downloadMedia(id: string): Promise<Blob> {
  const token = sessionStorage.getItem("proptrust-token");
  const response = await fetch(`${API_BASE}/media/${id}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (!response.ok) throw new Error("Evidence image is unavailable");
  return response.blob();
}
export const formatScore = (score: number | null | undefined) => score == null ? "—" : score.toFixed(1);
export const formatDate = (date: string | null | undefined) => date ? new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric" }).format(new Date(date)) : "Not recorded";
export const humanize = (value: string) => value.replaceAll("_", " ").replace(/^./, c => c.toUpperCase());
