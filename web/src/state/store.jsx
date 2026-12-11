import { createContext, useCallback, useContext, useMemo, useRef, useState } from "react";
import { LIVE, getSession } from "../api/client.js";

const Ctx = createContext(null);
const saved = (k, d) => { try { return localStorage.getItem(k) || d; } catch { return d; } };

export const FIXTURE_WORKSPACES = [
  { key: "fx-aso-alg", org_name: "Al-Amal Relief Association", region_name: "Algiers", org_role: "operator", role_label: "Association Operator", ui_role: "aso", readOnly: false },
  { key: "fx-aso-bja", org_name: "Tadamoun Relief Network", region_name: "Bejaia", org_role: "admin", role_label: "Association Operator", ui_role: "aso", readOnly: false },
  { key: "fx-crd-djf", org_name: "Sahara Logistics Relief Initiative", region_name: "Djelfa", org_role: "coordinator", role_label: "Regional Coordinator", ui_role: "crd", readOnly: false },
  { key: "fx-rep-bld", org_name: "Tadamoun Relief Network", region_name: "Blida", org_role: "assessor", role_label: "Field Reporter & Assessor", ui_role: "rep", readOnly: false },
  { key: "fx-vol-ghr", org_name: "Saharan Emergency Response Network", region_name: "Ghardaia", org_role: "volunteer", role_label: "Field Volunteer", ui_role: "vol", readOnly: false },
  { key: "fx-adm-glb", org_name: "GAITH Global Platform", region_name: "All Regions & Organizations", org_role: "administrator", role_label: "Platform Administrator", ui_role: "adm", readOnly: false },
];

// Application state for workspace context, notifications, and modal dialogs.
export function Provider({ children }) {
  const [role, setRoleRaw] = useState(() => (LIVE && !getSession() ? "pub" : saved("gaith.role", "pub")));
  const [fixtureAuthed, setFixtureAuthedRaw] = useState(() => saved("gaith.fxauth", "") === "1" || saved("gaith.role", "pub") !== "pub");
  const [stage, setStage] = useState(0);
  const [pstat, setPstat] = useState("partial");
  const [toast, setToastRaw] = useState("");
  const [done, setDone] = useState({});
  const [drawer, setDrawer] = useState(false);
  const [dlg, setDlg] = useState(null);
  const [ctx, setCtxRaw] = useState(() => saved("gaith.ctx", "0"));
  const timer = useRef();

  const setRole = useCallback((r) => {
    setRoleRaw(r);
    setDrawer(false);
    try { localStorage.setItem("gaith.role", r); } catch {}
  }, []);
  const setFixtureAuthed = useCallback((v) => {
    const next = !!v;
    setFixtureAuthedRaw(next);
    try { localStorage.setItem("gaith.fxauth", next ? "1" : "0"); } catch {}
  }, []);
  const setCtx = useCallback((c) => {
    const val = String(c);
    setCtxRaw(val);
    try { localStorage.setItem("gaith.ctx", val); } catch {}
  }, []);
  const tip = useCallback((m) => {
    setToastRaw(m);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setToastRaw(""), 3200);
  }, []);
  const advance = useCallback((n) => setStage((s) => Math.max(s, n || 0)), []);

  const v = useMemo(
    () => ({
      role, setRole,
      fixtureAuthed, setFixtureAuthed,
      fixtureWorkspaces: FIXTURE_WORKSPACES,
      stage, advance,
      pstat, setPstat,
      toast, tip,
      done, setDone,
      drawer, setDrawer,
      dlg, setDlg,
      ctx, setCtx,
    }),
    [role, setRole, fixtureAuthed, setFixtureAuthed, stage, advance, pstat, toast, tip, done, drawer, dlg, ctx, setCtx],
  );
  return <Ctx.Provider value={v}>{children}</Ctx.Provider>;
}
export const useApp = () => useContext(Ctx);

// Tracked quantities for fixture-mode operational workflows (100 required baseline).
export function stageNums(s) {
  const conf = s >= 5 ? 90 : 0;
  const alloc = s < 2 ? 40 : s >= 5 ? 0 : 90;
  const pend = s === 0 ? 0 : s === 1 ? 60 : s >= 5 ? 0 : 10;
  const rec = s >= 2 ? 50 : 0;
  const rem = 100 - conf;
  return { conf, alloc, pend, rec, rem, unc: Math.max(0, rem - alloc - pend), rep: s >= 4 && s < 5 ? 90 : 0 };
}
