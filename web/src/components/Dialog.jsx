import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useApp } from "../state/store.jsx";
import { href } from "../lib/links.js";

// Confirmation dialog for impactful actions. Failure states keep the dialog open with input intact.
export default function Dialog() {
  const { dlg, setDlg, tip, advance, setPstat } = useApp();
  const nav = useNavigate();
  const [opt, setOpt] = useState(0);
  const [text, setText] = useState("");
  const [qty, setQty] = useState("90");
  const [lines, setLines] = useState({});
  const [err, setErr] = useState("");
  const first = useRef();
  useEffect(() => {
    setOpt(0);
    setText("");
    setQty(dlg?.qtyDefault != null ? String(dlg.qtyDefault) : "90");
    setLines(Object.fromEntries((dlg?.lines || []).map((l) => [l.id, String(l.value ?? "")])));
    setErr("");
    if (dlg) setTimeout(() => first.current?.focus(), 0);
  }, [dlg]);
  useEffect(() => {
    if (!dlg) return;
    const k = (e) => e.key === "Escape" && setDlg(null);
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [dlg, setDlg]);
  if (!dlg) return null;

  const confirm = async () => {
    if (dlg.run) {
      if (dlg.reasonRequired && !text.trim()) return setErr("Please provide a reason first.");
      try {
        await dlg.run({
          reason: text.trim(),
          option: dlg.opts?.[opt],
          optionIndex: opt,
          quantity: Number(qty),
          lines: Object.fromEntries(Object.entries(lines).map(([k, v]) => [k, Number(v)])),
        });
        setDlg(null);
      } catch (e) {
        const code = e.code && e.code !== "ERROR" ? ` (${e.code})` : "";
        setErr(
          e.status === 0 ? "Unable to reach the server. Action was not executed and your input is preserved."
            : e.status === 409 ? `Record conflict or stale state${code}. Refresh and try again.`
              : e.status === 403 ? `You do not have permission for this action${code}.`
                : `Unable to complete action${code}. ${typeof e.detail === "string" ? e.detail : ""}`,
        );
      }
      return;
    }
    if (dlg.reasonRequired && !text.trim()) return setErr("Please provide a reason first.");
    advance(dlg.adv);
    if (dlg.cancelPledge) setPstat("cancelled");
    setDlg(null);
    tip(dlg.msg);
    if (dlg.to) nav(href(dlg.to));
  };

  const danger = dlg.danger || dlg.cancelPledge;
  return (
    <div className="dlg-scrim" onMouseDown={(e) => e.target === e.currentTarget && setDlg(null)}>
      <div className="dlg" role="dialog" aria-modal="true" aria-labelledby="dlg-t">
        <h2 id="dlg-t">{dlg.t}</h2>
        <p className="b">{dlg.b}</p>
        {dlg.opts && (
          <fieldset className="opts">
            <legend className="sr">Options</legend>
            {dlg.opts.map((o, i) => (
              <label className="opt" key={o}>
                <input ref={i === 0 ? first : null} type="radio" name="dlg-opt" checked={opt === i} onChange={() => setOpt(i)} />
                {o}
              </label>
            ))}
          </fieldset>
        )}
        {dlg.qty && (
          <>
            <label className="lbl" htmlFor="dlg-q">Quantity</label>
            <input id="dlg-q" className="input latin" inputMode="numeric" value={qty} onChange={(e) => setQty(e.target.value)} />
          </>
        )}
        {dlg.lines && dlg.lines.map((l) => (
          <div key={l.id}>
            <label className="lbl" htmlFor={`dl-${l.id}`}>{l.label}{l.max != null ? ` (Max ${l.max})` : ""}</label>
            <input
              id={`dl-${l.id}`}
              className="input latin"
              inputMode="numeric"
              value={lines[l.id] ?? ""}
              onChange={(e) => setLines((x) => ({ ...x, [l.id]: e.target.value.replace(/\D/g, "") }))}
            />
          </div>
        ))}
        {dlg.reason && (
          <>
            <label className="lbl" htmlFor="dlg-r">{dlg.reasonLabel || "Reason"}</label>
            <textarea id="dlg-r" ref={dlg.opts ? null : first} className="textarea" value={text} onChange={(e) => setText(e.target.value)} />
          </>
        )}
        {err && <div className="banner err" role="alert" style={{ marginTop: 12, marginBottom: 0 }}>{err}</div>}
        <div className="acts">
          <button type="button" className="btn primary lg" ref={!dlg.opts && !dlg.reason ? first : null} onClick={() => setDlg(null)}>
            {dlg.cancel || (danger ? "Keep" : "Cancel")}
          </button>
          <button type="button" className={`btn lg ${danger ? "danger" : ""}`} onClick={confirm}>{dlg.ok}</button>
        </div>
      </div>
    </div>
  );
}
