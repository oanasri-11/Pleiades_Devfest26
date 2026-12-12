import { createContext, useCallback, useContext, useMemo, useRef, useState } from "react";
import { getSession } from "../api/client.js";

const Ctx = createContext(null);
const saved = (k, d) => { try { return localStorage.getItem(k) || d; } catch { return d; } };

// Application state for workspace context, notifications, and modal dialogs.
export function Provider({ children }) {
  const [role, setRoleRaw] = useState(() => (!getSession() ? "pub" : saved("gaith.role", "pub")));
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
      stage, advance,
      pstat, setPstat,
      toast, tip,
      done, setDone,
      drawer, setDrawer,
      dlg, setDlg,
      ctx, setCtx,
    }),
    [role, setRole, stage, advance, pstat, toast, tip, done, drawer, dlg, ctx, setCtx],
  );
  return <Ctx.Provider value={v}>{children}</Ctx.Provider>;
}
export const useApp = () => useContext(Ctx);

// Tracked quantities for the staged operational workflow demo (100 required baseline).
export function stageNums(s) {
  const conf = s >= 5 ? 90 : 0;
  const alloc = s < 2 ? 40 : s >= 5 ? 0 : 90;
  const pend = s === 0 ? 0 : s === 1 ? 60 : s >= 5 ? 0 : 10;
  const rec = s >= 2 ? 50 : 0;
  const rem = 100 - conf;
  return { conf, alloc, pend, rec, rem, unc: Math.max(0, rem - alloc - pend), rep: s >= 4 && s < 5 ? 90 : 0 };
}
