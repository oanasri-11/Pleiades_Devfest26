import { createContext, useCallback, useContext, useMemo, useRef, useState } from "react";

const Ctx = createContext(null);
const saved = (k, d) => { try { return localStorage.getItem(k) || d; } catch { return d; } };

// Prototype scenario state: role, page state and walkthrough stage. Not authentication.
export function Provider({ children }) {
  const [role, setRoleRaw] = useState(() => saved("gaith.role", "pub"));
  const [ps, setPs] = useState("ok");
  const [stage, setStage] = useState(0);
  const [pstat, setPstat] = useState("partial");
  const [invState, setInvState] = useState("valid");
  const [toast, setToastRaw] = useState("");
  const [done, setDone] = useState({});
  const [drawer, setDrawer] = useState(false);
  const [dlg, setDlg] = useState(null);
  const [hand, setHand] = useState(false);
  const [viewport, setViewport] = useState("auto");
  const [ctx, setCtx] = useState("0");
  const timer = useRef();

  const setRole = useCallback((r) => { setRoleRaw(r); setPs("ok"); setDrawer(false); try { localStorage.setItem("gaith.role", r); } catch {} }, []);
  const tip = useCallback((m) => { setToastRaw(m); clearTimeout(timer.current); timer.current = setTimeout(() => setToastRaw(""), 3200); }, []);
  const advance = useCallback((n) => setStage((s) => Math.max(s, n || 0)), []);
  const reset = useCallback(() => { setStage(0); setPstat("partial"); setDone({}); tip("أُعيد ضبط السيناريو"); }, [tip]);

  const v = useMemo(() => ({ role, setRole, ps, setPs, stage, advance, reset, pstat, setPstat, invState, setInvState, toast, tip, done, setDone, drawer, setDrawer, dlg, setDlg, hand, setHand, viewport, setViewport, ctx, setCtx }),
    [role, setRole, ps, stage, advance, reset, pstat, invState, toast, tip, done, drawer, dlg, hand, viewport, ctx]);
  return <Ctx.Provider value={v}>{children}</Ctx.Provider>;
}
export const useApp = () => useContext(Ctx);

// Quantities in the blanket walkthrough (100 needed, 40 allocated, 60 pledged, 50 received, 90 confirmed, 10 remaining).
export function stageNums(s) {
  const conf = s >= 5 ? 90 : 0;
  const alloc = s < 2 ? 40 : s >= 5 ? 0 : 90;
  const pend = s === 0 ? 0 : s === 1 ? 60 : s >= 5 ? 0 : 10;
  const rec = s >= 2 ? 50 : 0;
  const rem = 100 - conf;
  return { conf, alloc, pend, rec, rem, unc: Math.max(0, rem - alloc - pend), rep: s >= 4 && s < 5 ? 90 : 0 };
}
