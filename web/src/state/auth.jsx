import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, getSession, setSession, subscribe, onExpired, page, LIVE } from "../api/client.js";
import { useApp } from "./store.jsx";

// Real session state (only meaningful when VITE_USE_API=1). Separate from the prototype's role selector in store.jsx:
// when a session exists the UI role comes from the account's memberships, never from the selector.
const Ctx = createContext(null);

// Membership role (backend) → the workspace the UI shows. A person with several memberships picks one in A03.
export const UI_ROLE = {
  owner: "aso", admin: "aso", operator: "aso",
  coordinator: "crd", viewer: "crd",
  assessor: "rep", reporter: "rep", responder: "rep", member: "rep",
  volunteer: "vol",
};
export const ORG_ROLE_AR = {
  owner: "مالك", admin: "مدير", coordinator: "منسّق", operator: "مشغّل", assessor: "مقيّم",
  reporter: "مراسل", volunteer: "متطوع", responder: "مستجيب", member: "عضو", viewer: "مُطّلع",
};

async function loadLabels(memberships) {
  // Names for the organization and region IDs the memberships point at (lists are scoped by the backend).
  const [orgs, regs] = await Promise.all([
    page("/organizations", { limit: 100 }).catch(() => ({ items: [] })),
    page("/regions", { limit: 100 }).catch(() => ({ items: [] })),
  ]);
  const o = Object.fromEntries(orgs.items.map((x) => [x.id, x.name]));
  const r = Object.fromEntries(regs.items.map((x) => [x.id, x.name]));
  return memberships.map((m) => ({ ...m, org_name: o[m.organization_id] || "منظمة", region_name: r[m.region_id] || "منطقة" }));
}

// Platform administrators hold a global role named "admin" or "administrator" (UserRoleRead embeds the role).
async function isPlatformAdmin(userId) {
  try {
    const mine = await api(`/users/${userId}/roles`);
    return mine.some((ur) => ["admin", "administrator"].includes(String(ur.role?.name).toLowerCase()));
  } catch { return false; }
}

export function AuthProvider({ children }) {
  const { setRole } = useApp();
  const [session, setSess] = useState(getSession());
  const [memberships, setMemberships] = useState([]);
  const [admin, setAdmin] = useState(false);
  const [ready, setReady] = useState(!LIVE || !getSession());
  const [expired, setExpired] = useState(false);

  useEffect(() => subscribe((s) => { setSess(s); if (!s) { setMemberships([]); setAdmin(false); } }), []);

  const hydrate = useCallback(async (user) => {
    const [ms, adm] = await Promise.all([
      page("/memberships", { user_id: user.id, membership_status: "active", limit: 100 }).then((p) => loadLabels(p.items)).catch(() => []),
      isPlatformAdmin(user.id),
    ]);
    setMemberships(ms); setAdmin(adm);
    return { ms, adm };
  }, []);

  // No token (new tab, expired, signed out): never show a staff workspace left over from the role selector.
  useEffect(() => { if (LIVE && !getSession()) setRole("pub"); }, [setRole]);

  // Restore after a reload: the token is still in sessionStorage, memberships are re-read from the API.
  useEffect(() => {
    if (!LIVE || !getSession()) return;
    let off = false;
    hydrate(getSession().user).then(({ ms, adm }) => { if (!off) { setRole(adm ? "adm" : UI_ROLE[ms[0]?.org_role] || "rep"); setReady(true); } });
    return () => { off = true; };
  }, [hydrate, setRole]);

  const login = useCallback(async (email, password) => {
    const res = await api("/session/login", { method: "POST", body: { email, password }, auth: false });
    setExpired(false);
    setSession({ token: res.access_token, expires_at: res.expires_at, session_id: res.session_id, user: res.user });
    const { ms, adm } = await hydrate(res.user);
    return { ms, adm };
  }, [hydrate]);

  const logout = useCallback(async () => {
    try { await api("/session/logout", { method: "POST" }); } catch { /* the session is dropped locally either way */ }
    setSession(null); setRole("pub");
  }, [setRole]);

  const enroll = useCallback((body) => api("/session/enroll", { method: "POST", body, auth: false }), []);

  // A 401 anywhere ends the session; the shell shows the session-expired screen once.
  useEffect(() => onExpired(() => { setExpired(true); setRole("pub"); }), [setRole]);

  const v = useMemo(() => ({ live: LIVE, session, user: session?.user || null, memberships, admin, ready, expired, setExpired, login, logout, enroll }),
    [session, memberships, admin, ready, expired, login, logout, enroll]);
  return <Ctx.Provider value={v}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
