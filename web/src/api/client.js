// Authenticated API client for the GAITH FastAPI backend (/api/v1).
// Uses Authorization: Bearer <JWT> only (no cookies). Session lives in sessionStorage
// and domain errors map to {code, retryable, detail}.
export const BASE = "/api/v1";
export const LIVE = true; // the web app always talks to the backend (no fixture mode)
const KEY = "gaith.session";

export class ApiError extends Error {
  constructor(status, code, detail, retryable = false) {
    super(typeof detail === "string" ? detail : code || "request failed");
    this.status = status; this.code = code; this.detail = detail; this.retryable = retryable;
  }
}

const read = () => { try { return JSON.parse(sessionStorage.getItem(KEY)); } catch { return null; } };
let session = read();
const subs = new Set();
const emit = () => subs.forEach((f) => f(session));

const expSubs = new Set();
export const onExpired = (f) => { expSubs.add(f); return () => expSubs.delete(f); };
export const getSession = () => session;
export const subscribe = (f) => { subs.add(f); return () => subs.delete(f); };
export function setSession(s) {
  session = s;
  try { s ? sessionStorage.setItem(KEY, JSON.stringify(s)) : sessionStorage.removeItem(KEY); } catch { /* storage unavailable */ }
  emit();
}

const qs = (q) => {
  const p = new URLSearchParams();
  Object.entries(q || {}).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") p.set(k, v); });
  const s = p.toString();
  return s ? `?${s}` : "";
};

// auth: true sends Bearer token and clears local session on 401. auth: false is for public endpoints.
export async function api(path, { method = "GET", body, query, auth = true, quiet = false } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET" && method !== "DELETE") headers["Idempotency-Key"] = crypto.randomUUID();
  if (auth && session?.token) headers.Authorization = `Bearer ${session.token}`;
  let res;
  try {
    res = await fetch(BASE + path + qs(query), { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined });
  } catch {
    console.error(`[GAITH API] ${method} ${path} failed (network error)`);
    throw new ApiError(0, "NETWORK", "Unable to reach the server", true);
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    if (!quiet || (res.status !== 403 && res.status !== 404)) {
      console.error(`[GAITH API] ${method} ${path} failed (${res.status})`);
    }
    if (res.status === 401 && auth && session) { setSession(null); expSubs.forEach((f) => f()); }
    const detail = Array.isArray(data?.detail) ? data.detail.map((d) => d.msg).join(", ") : data?.detail;
    throw new ApiError(res.status, data?.code || (res.status === 422 ? "VALIDATION" : "ERROR"), detail, !!data?.retryable);
  }
  return data;
}

export const page = (path, { cursor, limit = 25, quiet = false, ...query } = {}) => api(path, { query: { ...query, cursor, limit }, quiet });
