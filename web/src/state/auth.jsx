import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, getSession, setSession, subscribe, onExpired, page, LIVE } from "../api/client.js";
import { useApp } from "./store.jsx";

// Real session state (when VITE_USE_API=1). When signed in, UI role and permissions are derived
// strictly from active server-side memberships and global roles.
const Ctx = createContext(null);

// Membership role (backend) -> workspace view in the UI.
export const UI_ROLE = {
  owner: "aso", admin: "aso", operator: "aso",
  coordinator: "crd", viewer: "crd",
  assessor: "rep", reporter: "rep", responder: "rep", member: "rep",
  volunteer: "vol",
};
export const ORG_ROLE_LABEL = {
  owner: "Owner", admin: "Org Admin", coordinator: "Coordinator", operator: "Operator",
  assessor: "Field Assessor", reporter: "Field Reporter", volunteer: "Volunteer",
  responder: "Responder", member: "Member", viewer: "Read-Only Viewer",
  administrator: "Platform Administrator",
};

async function loadLabels(memberships) {
  const [orgs, regs] = await Promise.all([
    page("/organizations", { limit: 100 }).catch(() => ({ items: [] })),
    page("/regions", { limit: 100 }).catch(() => ({ items: [] })),
  ]);
  const o = Object.fromEntries(orgs.items.map((x) => [x.id, x.name]));
  const r = Object.fromEntries(regs.items.map((x) => [x.id, x.name]));
  return memberships.map((m) => ({
    ...m,
    org_name: o[m.organization_id] || "Organization",
    region_name: r[m.region_id] || "Region",
  }));
}

// Platform administrators hold a global role named "admin" or "administrator".
async function isPlatformAdmin(userId) {
  try {
    const mine = await api(`/users/${userId}/roles`);
    return mine.some((ur) => ["admin", "administrator"].includes(String(ur.role?.name).toLowerCase()));
  } catch { return false; }
}

export function AuthProvider({ children }) {
  const { setRole, setCtx } = useApp();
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

  // Unauthenticated in Live API mode defaults to public portal.
  useEffect(() => { if (LIVE && !getSession()) setRole("pub"); }, [setRole]);

  // Restore session after page reload: token lives in sessionStorage, memberships are re-loaded from backend.
  useEffect(() => {
    if (!LIVE || !getSession()) return;
    let off = false;
    hydrate(getSession().user).then(({ ms, adm }) => {
      if (!off) {
        setRole(adm ? "adm" : UI_ROLE[ms[0]?.org_role] || "rep");
        setReady(true);
      }
    });
    return () => { off = true; };
  }, [hydrate, setRole]);

  const login = useCallback(async (email, password) => {
    const res = await api("/session/login", { method: "POST", body: { email, password }, auth: false });
    setExpired(false);
    setSession({ token: res.access_token, expires_at: res.expires_at, session_id: res.session_id, user: res.user });
    const { ms, adm } = await hydrate(res.user);
    setCtx("0");
    return { ms, adm };
  }, [hydrate, setCtx]);

  const logout = useCallback(async () => {
    try { await api("/session/logout", { method: "POST" }); } catch { /* clear local session regardless */ }
    setSession(null);
    setRole("pub");
    setCtx("0");
  }, [setRole, setCtx]);

  const enroll = useCallback((body) => api("/session/enroll", { method: "POST", body, auth: false }), []);

  // Any 401 terminates the session cleanly.
  useEffect(() => onExpired(() => { setExpired(true); setRole("pub"); }), [setRole]);

  const workspaces = useMemo(() => {
    const list = [];
    if (admin) {
      list.push({
        key: "global-admin",
        org_id: null,
        region_id: null,
        org_name: "GAITH Platform Administration",
        region_name: "Global Scope",
        org_role: "administrator",
        role_label: ORG_ROLE_LABEL.administrator,
        ui_role: "adm",
        readOnly: false,
      });
    }
    for (const m of memberships) {
      list.push({
        key: m.id,
        org_id: m.organization_id,
        region_id: m.region_id,
        org_name: m.org_name,
        region_name: m.region_name,
        org_role: m.org_role,
        role_label: ORG_ROLE_LABEL[m.org_role] || m.org_role,
        ui_role: UI_ROLE[m.org_role] || "rep",
        readOnly: m.org_role === "viewer",
      });
    }
    return list;
  }, [admin, memberships]);

  const v = useMemo(
    () => ({
      live: LIVE,
      session,
      user: session?.user || null,
      memberships,
      workspaces,
      admin,
      ready,
      expired,
      setExpired,
      login,
      logout,
      enroll,
    }),
    [session, memberships, workspaces, admin, ready, expired, login, logout, enroll],
  );
  return <Ctx.Provider value={v}>{children}</Ctx.Provider>;
}

export const useAuth = () => useContext(Ctx);
