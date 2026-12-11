import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useApp, stageNums } from "../state/store.jsx";
import { roles, home } from "../data/screens.js";
import { href, hrefId } from "../lib/links.js";
import DataTable from "../components/DataTable.jsx";
import { StatsCharts } from "../components/StatsCharts.jsx";
import { Banner, Btn, Cell, Chips, Icon, Logo, Skeleton } from "../components/ui.jsx";
import { useAuth } from "../state/auth.jsx";
import { FORMS, hasLiveForm } from "../api/forms.js";
import { isLive, isPublicTable, useLiveRows, when, lookups, hasLiveDash, useLiveDash } from "../api/live.js";
import { hasLiveDetail, useLiveDetail } from "../api/detail.js";

const TONE = { p: "primary", s: "", d: "danger" };

export const PageHead = ({ title, tag, act }) => (
  <div className="pagehead">
    <div style={{ minWidth: 0 }}><h1 className="title">{title}</h1><div className="tag">{tag}</div></div>
    {act}
  </div>
);
export const tagFor = (c) => roles[c.role] || "Operations";

// Map filtered row index back to full list index to get the real record ID.
const rowIndex = (shown, all, i) => all.indexOf(shown[i]);

function openDlg(setDlg, d) { setDlg({ ...d, cancel: d.danger ? "Keep" : "Cancel" }); }

// ---------- table pages ----------
export function TablePage({ cfg }) {
  const { setDlg, ctx } = useApp();
  const auth = useAuth();
  const [sp, setSp] = useSearchParams();
  const f = sp.get("f") || "All";
  const live = auth.live && isLive(cfg.id) && (isPublicTable(cfg.id) || !!auth.session);
  const readOnly = auth.live && !!auth.session && !!auth.workspaces[+ctx]?.readOnly;
  const params = useParams();
  const lr = useLiveRows(cfg.id, live, params);
  let rows = live ? lr.rows : cfg.rows;
  const filtered = cfg.fcol != null && f !== "All";
  if (filtered) rows = rows.filter((r) => String(r[cfg.fcol]).startsWith(f));

  const act = !readOnly && cfg.act && !(live && cfg.act.dlg) && (
    cfg.act.to
      ? <Btn kind="primary" lg to={live && cfg.act.live && params.id ? hrefId(cfg.act.live, params.id) : href(cfg.act.to)}>{cfg.act.l}</Btn>
      : <Btn kind="primary" lg onClick={() => openDlg(setDlg, cfg.act.dlg)}>{cfg.act.l}</Btn>
  );
  const head = <PageHead title={cfg.t} tag={tagFor(cfg)} act={act} />;

  if (auth.live && !isLive(cfg.id)) {
    return (
      <>
        {head}
        <Banner tone="warn" icon="info">This view does not have a live backend endpoint configured.</Banner>
      </>
    );
  }
  if (live && lr.status === "loading") return <>{head}<Skeleton /></>;
  if (live && lr.status === "error" && !lr.rows.length) {
    const denied = lr.error?.status === 403 || lr.error?.status === 404;
    return (
      <>
        {head}
        <Banner tone={denied ? "warn" : "err"} icon={denied ? "lock" : "error"}>
          {denied
            ? "Your active role or scope grant does not authorize viewing these records."
            : lr.error?.status === 0
              ? "Unable to reach the backend server. No data was modified."
              : `Unable to load records. ${lr.error?.detail || ""}`}
        </Banner>
        {!denied && <Btn lg onClick={lr.reload}>Retry</Btn>}
      </>
    );
  }

  return (
    <>
      {head}
      {readOnly && <Banner tone="info" icon="visibility">Read-only viewer workspace: mutations are disabled for your role.</Banner>}
      {live && lr.status === "error" && (
        <Banner tone="offline" icon="cloud_off">
          Unable to refresh. Displaying previously loaded data (updated {when(lr.at)}).
        </Banner>
      )}
      {cfg.fcol != null && (
        <div style={{ marginBottom: 12 }}>
          <Chips label="Filter by status" items={["All", ...cfg.filt].map((l) => [l, l])} value={f} onPick={(l) => setSp(l === "All" ? {} : { f: l }, { replace: true })} />
        </div>
      )}
      {cfg.id === "P04" && <StatsCharts rows={rows} />}
      {rows.length === 0 ? (
        <div className="empty">
          <Icon name="inbox" size="xl" />
          <h2>{filtered ? "No matching records" : "No records yet"}</h2>
          <p>{filtered ? (live && lr.next ? "Filtering applies only to loaded records. Load more or reset the filter." : "Adjust the status filter or select All.") : "Records within your authorized scope will appear here."}</p>
        </div>
      ) : (
        <DataTable
          cols={cfg.cols}
          rows={rows}
          to={live ? (lr.to ? (i) => hrefId(lr.to, lr.ids[rowIndex(rows, lr.rows, i)]) : undefined) : cfg.rowTo ? href(cfg.rowTo) : undefined}
          footer={!live}
        />
      )}
      {live && rows.length > 0 && (
        <div className="tfoot">
          <span>Showing {rows.length}{lr.next ? "" : " · End of list"} · Updated {when(lr.at)}</span>
          {lr.next
            ? <Btn onClick={lr.more} disabled={lr.status === "more"}>{lr.status === "more" ? "Loading…" : "Load more"}</Btn>
            : <Btn onClick={lr.reload}>Refresh</Btn>}
        </div>
      )}
      {cfg.note && <div className="note">{cfg.note}</div>}
    </>
  );
}

// ---------- detail pages ----------
function Section({ s }) {
  return (
    <section className="sec">
      <h2>{s.t}</h2>
      {s.type === "text" && (
        <>
          <p className="text">{s.b}</p>
          {s.a && <div style={{ marginTop: 12 }}><Btn to={s.a[2] || href(s.a[1])}>{s.a[0]}</Btn></div>}
        </>
      )}
      {s.type === "steps" && (
        <div className="steps">
          {s.items.map(([t, d], i) => (
            <div className={`step ${d ? "done" : ""}`} key={i}>
              <span className="mark" aria-hidden="true" />
              <span>{t}{d ? "" : " (Unconfirmed)"}</span>
            </div>
          ))}
        </div>
      )}
      {s.type === "table" && <DataTable cols={s.cols} rows={s.rows} small />}
    </section>
  );
}

function dynamic(cfg, stage) {
  const N = stageNums(stage);
  const s = stage;
  if (cfg.type === "need") {
    return {
      title: "Need Details · Blankets",
      kv: [["Item", "Blankets"], ["Priority", "Urgent"], ["Verification", "Verified|ok"], ["Fulfillment", s >= 5 ? "Partial|warn" : "Open|info"], ["Incident", "Algiers Coastal Flooding"]],
      secs: [
        { type: "table", t: "Separated Quantities", cols: ["Metric", "Quantity"], rows: [["Verified required", "100"], ["Confirmed delivered", `${N.conf}`], ["Allocated (pending delivery)", `${N.alloc}`], ["Active public pledges (unreceived)", `${N.pend}`], ["Physically received from donations", `${N.rec}`], ["Reported deliveries pending review", `${N.rep}`], ["Physically remaining", `${N.rem}`], ["Uncovered gap", `${N.unc}`]] },
        { type: "table", t: "Revision History", cols: ["#", "Target", "Priority", "Rationale"], rows: [["1", "100", "Urgent", "Field verification confirmed 100 blankets needed"]] },
      ],
      note: "Donation receipts replenish stock; only verified deliveries fulfill the underlying humanitarian need.",
      acts: [{ l: "Add revision", k: "p", to: "S07" }, { l: "Create mission", k: "s", to: "S16" }],
    };
  }
  if (cfg.type === "mission") {
    return {
      title: "Blanket Distribution · Algiers",
      kv: [["Type", "Commodity"], ["Status", "In Progress|ok"], ["Deadline", "11 Dec · 18:00"], ["Incident", "Algiers Coastal Flooding"]],
      secs: [
        { type: "table", t: "Allocations", cols: ["Item", "Reserved", "Dispatched", "Confirmed", "Status"], rows: [["Blankets · BT-117", s < 2 ? "40" : "90", s >= 3 ? "90" : "0", s >= 5 ? "90" : "0", s >= 5 ? "Confirmed|ok" : s >= 3 ? "Dispatched|info" : "Reserved|warn"]] },
        { type: "table", t: "Assigned Team", cols: ["Volunteer", "Role", "Status"], rows: s < 2 ? [["No assignments yet", "—", "—"]] : [["Karim Madani", "Driver & Distributor", s >= 3 ? "Accepted|ok" : "Offered|warn"]] },
        { type: "text", t: "Eligible Candidates", b: "Volunteers matching active qualification and availability gates are listed with refresh timestamps.", a: ["View candidates", "S18"] },
      ],
      acts: [
        { l: s < 2 ? "Allocate new lot" : "Offer assignment", k: "p", dlg: { t: s < 2 ? "Reserve Stock" : "Offer Assignment", b: s < 2 ? "Enter allocation quantity. Requests exceeding available lot balance or uncovered need are rejected." : "Send this mission assignment offer to Karim Madani after eligibility checks.", ok: "Confirm", msg: "Action completed", qty: s < 2 } },
        { l: "Mission action", k: "s", dlg: { t: "Mission Lifecycle Action", b: "Choose the transition and provide a reason.", ok: "Confirm", msg: "Mission updated", opts: ["Start", "Complete", "Fail", "Cancel"], reason: 1 } },
      ],
    };
  }
  const reported = s >= 4 && s < 5;
  return {
    title: "Delivery Review · HO-0042",
    kv: [["Mission", "Blanket Distribution · Algiers"], ["Handoff Ref", "HO-0042|ltr"], ["Reported By", "Karim Madani"], ["Status", s >= 5 ? "Verified|ok" : s >= 4 ? "Reported|warn" : "Pending Report|mute"], ["Evidence", "Signed Handoff Note"]],
    secs: [
      { type: "table", t: "Delivery Lines", cols: ["Allocation", "Dispatched", "Reported", "Confirmed"], rows: [["Blankets · BT-117", "90", s >= 4 ? "90" : "—", s >= 5 ? "90" : "—"]] },
      { type: "text", t: s >= 5 ? "Verified" : reported ? "Awaiting independent verification" : "No report submitted yet", b: s >= 5 ? "Need and stock records updated with confirmed quantity." : reported ? "Delivery reported and awaiting independent review. Need progress updates only after confirmation." : "Waiting for assigned volunteer delivery report." },
    ],
    acts: reported ? [
      { l: "Confirm delivery", k: "p", dlg: { t: "Confirm Delivery", b: "Enter confirmed quantity per allocation (cannot exceed dispatched units).", ok: "Confirm", msg: "Delivery confirmed (90 units) and need updated", qty: 1, adv: 5, to: "S06" } },
      { l: "Reject report", k: "d", dlg: { t: "Reject Delivery Report", b: "Provide a rejection reason. The observation record remains preserved.", ok: "Reject", msg: "Delivery report rejected", danger: 1, reason: 1 } },
    ] : [],
  };
}

export function DetailPage({ cfg }) {
  const { role, stage, setDlg, ctx } = useApp();
  const auth = useAuth();
  const params = useParams();
  const nav = useNavigate();
  const { tip } = useApp();
  const readOnly = auth.live && !!auth.session && !!auth.workspaces[+ctx]?.readOnly;
  const live = auth.live && !!auth.session && hasLiveDetail(cfg.id);
  const ld = useLiveDetail(cfg.id, params.id || "_static", live, { tip, nav });

  if (auth.live && !hasLiveDetail(cfg.id)) {
    return (
      <>
        <PageHead title={cfg.t} tag={tagFor(cfg)} />
        <Banner tone="warn" icon="info">This detail view is not linked to a live backend resource.</Banner>
      </>
    );
  }
  if (live && !ld.d) {
    if (ld.status === "loading") return <><PageHead title={cfg.t} tag={tagFor(cfg)} /><Skeleton /></>;
    const denied = ld.error?.status === 403 || ld.error?.status === 404;
    return (
      <>
        <PageHead title={cfg.t} tag={tagFor(cfg)} />
        <Banner tone={denied ? "warn" : "err"} icon={denied ? "lock" : "error"}>
          {denied
            ? "This record does not exist or is outside your active role/organization scope."
            : ld.error?.status === 0
              ? "Unable to reach the backend server. Please try again."
              : `Unable to load record. ${ld.error?.detail || ""}`}
        </Banner>
        {!denied && <Btn lg onClick={ld.reload}>Retry</Btn>}
      </>
    );
  }

  const d = live
    ? ld.d
    : ["need", "mission", "delivery"].includes(cfg.type)
      ? dynamic(cfg, stage)
      : { title: cfg.t, kv: cfg.kv || [], secs: cfg.secs || [], acts: cfg.acts || [], note: cfg.note };
  const acts = readOnly ? [] : d.acts.filter((a) => !a.roles || a.roles.includes(role));
  const run = (a) => {
    if (a.dlg) return openDlg(setDlg, a.dlg);
  };

  return (
    <>
      <PageHead title={d.title} tag={tagFor(cfg)} />
      {readOnly && <Banner tone="info" icon="visibility">Read-only viewer workspace: mutating actions are disabled.</Banner>}
      <div className="detail">
        <div className="aside">
          <div>
            {d.kv.map(([l, v]) => <div className="kvrow" key={l}><span>{l}</span><span><Cell v={v} /></span></div>)}
          </div>
          {acts.length > 0 && (
            <div className="actions">
              {acts.map((a) => (a.to || a.path) && !a.dlg
                ? <Btn key={a.l} kind={TONE[a.k]} lg to={a.path || href(a.to)}>{a.l}</Btn>
                : <Btn key={a.l} kind={TONE[a.k]} lg onClick={() => run(a)}>{a.l}</Btn>)}
            </div>
          )}
        </div>
        <div className="body">
          {d.secs.map((s) => <Section key={s.t} s={s} />)}
          {d.note && <div className="note" style={{ marginTop: 0 }}>{d.note}</div>}
        </div>
      </div>
    </>
  );
}

// ---------- forms ----------
export function FormPage({ cfg }) {
  const { done, setDone, advance, setRole, setFixtureAuthed, setCtx, ctx } = useApp();
  const auth = useAuth();
  const nav = useNavigate();
  const params = useParams();
  const [sp] = useSearchParams();
  const [busy, setBusy] = useState(false);
  const liveAuthForm = auth.live && (cfg.id === "A01" || cfg.id === "A02");
  const readOnly = auth.live && !!auth.session && !!auth.workspaces[+ctx]?.readOnly && cfg.id !== "V01";
  const [vals, setVals] = useState({});
  const [errs, setErrs] = useState({});
  const [formErr, setFormErr] = useState("");
  const [review, setReview] = useState(false);
  const df = auth.live && !!auth.session && hasLiveForm(cfg.id);
  const [lf, setLf] = useState(null);
  const [doneTo, setDoneTo] = useState(null);

  useEffect(() => {
    setFormErr("");
    setErrs({});
    setReview(false);
    setDone((d) => (d[cfg.id] ? { ...d, [cfg.id]: "" } : d));
    if (!df) return;
    let off = false;
    setLf(null);
    (async () => {
      try {
        const L = await lookups();
        const r = await FORMS[cfg.id].load({ L, user: auth.user, memberships: auth.memberships, ctx, params, sp });
        if (off) return;
        setLf({ status: "ok", ...r });
        setVals(r.values ? Object.fromEntries(r.values.map((v, i) => [i, v])) : {});
      } catch (error) {
        if (!off) setLf({ status: "error", error });
      }
    })();
    return () => { off = true; };
  }, [df, cfg.id, params.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const dep = df && lf?.dependent ? lf.dependent(vals) : {};
  const fields = df ? (lf?.fields || []).map((f, i) => (dep[i] ? { ...f, o: dep[i] } : f)) : cfg.fields || [];
  const secs = df ? lf?.secs : cfg.secs;
  const show = (f, v) => (f.t === "select" ? (f.o.find((o) => Array.isArray(o) && o[0] === v)?.[1] ?? v) : f.t === "check" ? (v ? "Yes" : "No") : v);
  const doneMsg = done[cfg.id];
  const set = (i, v) => {
    setVals((x) => ({ ...x, [i]: v, ...Object.fromEntries((lf?.resets?.[i] || []).map((j) => [j, ""])) }));
    setErrs((x) => ({ ...x, [i]: "" }));
  };

  const submit = () => {
    if (readOnly) {
      setFormErr("Read-only viewer role cannot submit changes.");
      return;
    }
    const e = {};
    fields.forEach((f, i) => {
      if (f.req && f.t !== "check" && !(vals[i] || "").toString().trim()) e[i] = "This field is required";
    });
    if (Object.keys(e).length) {
      setErrs(e);
      setFormErr("Please complete all required fields before submitting.");
      return;
    }
    if (cfg.review && !review) { setReview(true); setFormErr(""); return; }
    if (liveAuthForm) return submitLiveAuth();
    if (df) return submitData();
    if (auth.live) {
      setFormErr("This form does not have a live backend endpoint configured.");
      return;
    }
    // Fixture mode sign-in and enrollment transitions
    if (cfg.id === "A01") {
      setFixtureAuthed(true);
      setFormErr("");
      setRole("aso");
      setCtx("0");
      nav(href("A03"));
      return;
    }
    if (cfg.id === "A02") {
      setFixtureAuthed(true);
    }
    setFormErr("");
    setDone((d) => ({ ...d, [cfg.id]: cfg.submit.ok }));
    advance(cfg.submit.adv);
  };

  const submitData = async () => {
    setBusy(true); setFormErr("");
    try {
      const L = await lookups();
      const res = await FORMS[cfg.id].submit(fields.map((_, i) => vals[i] ?? ""), lf.meta, { L, user: auth.user, memberships: auth.memberships, ctx, params });
      setDone((d) => ({ ...d, [cfg.id]: res.ok }));
      setDoneTo(res.to || null);
      setReview(false);
    } catch (e) {
      const code = e.code && e.code !== "ERROR" && e.code !== "VALIDATION" ? ` (${e.code})` : "";
      setFormErr(
        e.status === 0 ? "Unable to reach the server. Your form input is preserved."
          : e.status === 403 ? `You do not have permission for this action${code}.`
            : e.status === 409 ? `Conflict with current record state${code}. ${typeof e.detail === "string" ? e.detail : ""} Refresh and retry.`
              : `Unable to save${code}. ${typeof e.detail === "string" ? e.detail : ""} Your input is preserved.`,
      );
      setReview(false);
    } finally { setBusy(false); }
  };

  const submitLiveAuth = async () => {
    setBusy(true); setFormErr("");
    try {
      if (cfg.id === "A01") {
        const { ms, adm } = await auth.login(vals[0].trim(), vals[1]);
        if (!adm && ms.length === 0) {
          await auth.logout();
          return setFormErr("No active organization membership or platform role found for this account.");
        }
        if (adm && ms.length === 0) { setRole("adm"); return nav(href(home.adm)); }
        if (!adm && ms.length === 1) { const r = UI_ROLE_FOR(ms[0].org_role); setRole(r); return nav(href(home[r])); }
        setRole(adm ? "adm" : UI_ROLE_FOR(ms[0].org_role));
        return nav(href("A03"));
      }
      await auth.enroll({ token: vals[0].trim(), full_name: vals[1].trim(), phone: (vals[2] || "").trim() || null, password: vals[3] });
      setDone((d) => ({ ...d, [cfg.id]: cfg.submit.ok }));
    } catch (e) {
      const m = {
        INVALID_CREDENTIALS: "Invalid email or password.",
        INVITATION_INVALID: "This invitation token is invalid, expired, or already used. Request a new invitation from an administrator.",
        ACCOUNT_EXISTS: "An account with this email already exists. Please sign in instead.",
        VALIDATION: "Check all fields: password must be 8 to 72 UTF-8 bytes with a valid email.",
        NETWORK: "Unable to reach the server. Your input is preserved.",
      }[e.code];
      setFormErr(m || `Unable to complete request. ${typeof e.detail === "string" ? e.detail : ""}`);
    } finally { setBusy(false); }
  };

  const next = () => {
    setDone((d) => ({ ...d, [cfg.id]: "" }));
    setReview(false);
    if (df && doneTo) return nav(doneTo);
    if (cfg.submit.to) nav(href(liveAuthForm && cfg.id === "A02" ? "A01" : cfg.submit.to));
  };

  if (df && !lf) return <div className="formbox"><div style={{ marginBottom: 20 }}><h1 className="title">{cfg.t}</h1></div><Skeleton /></div>;
  if (df && lf.status === "error") {
    return (
      <div className="formbox">
        <h1 className="title">{cfg.t}</h1>
        <Banner tone={lf.error?.status === 403 || lf.error?.status === 404 ? "warn" : "err"} icon="error">
          {lf.error?.status === 403 || lf.error?.status === 404
            ? "Your active role or scope grant does not authorize this form, or the referenced record is unavailable."
            : "Unable to load form data from the server. Try again."}
        </Banner>
      </div>
    );
  }

  const head = (
    <div style={{ marginBottom: cfg.bare ? 16 : 20 }}>
      <h1 className="title">{cfg.t}</h1>
      <div className="tag">{tagFor(cfg)}</div>
    </div>
  );

  return (
    <>
      {cfg.bare && (
        <div className="auth-logo">
          <Link to={href("P01")} aria-label="GAITH"><Logo width={144} /></Link>
        </div>
      )}
      <div className={`formbox ${cfg.bare ? "bare" : ""}`}>
        {head}
        {readOnly && <Banner tone="warn" icon="lock">Read-only viewer workspace: form submission is disabled.</Banner>}
        {doneMsg ? (
          <>
            <div className="banner ok" role="status" style={{ padding: 16 }}>
              <Icon name="check_circle" size="lg" />
              <span style={{ fontSize: 16, lineHeight: "26px" }}>{doneMsg}</span>
            </div>
            <Btn kind="primary" lg onClick={next}>Continue</Btn>
          </>
        ) : (
          <form onSubmit={(e) => { e.preventDefault(); submit(); }} noValidate>
            {cfg.warn && <div className="banner warn"><Icon name="warning" /><span>{cfg.warn}</span></div>}
            {df && lf?.warn && <div className="banner warn" role="status"><Icon name="warning" /><span>{lf.warn}</span></div>}
            {review ? (
              <div className="review">
                <div>Review details before submitting</div>
                {fields.map((f, i) => <div className="kvrow" key={i}><span>{f.l}</span><span>{show(f, vals[i]) || "—"}</span></div>)}
              </div>
            ) : fields.map((f, i) => <Field key={i} id={`${cfg.id}-${i}`} f={f} v={vals[i] || ""} err={errs[i]} on={(v) => set(i, v)} />)}
            {formErr && <div className="banner err" role="alert"><Icon name="error" /><span>{formErr}</span></div>}
            <div className="formactions">
              {review && <Btn lg onClick={() => setReview(false)}>Edit</Btn>}
              <button type="submit" className="btn primary lg" disabled={busy || readOnly}>
                {busy ? "Submitting…" : review ? "Confirm & submit" : cfg.submit.l}
              </button>
            </div>
            {cfg.links && (
              <div className="formlinks">
                {cfg.links.map(([l, to]) => <Link key={to} to={href(to)}>{l}</Link>)}
              </div>
            )}
          </form>
        )}
      </div>
      {secs && secs.length > 0 && (
        <div style={{ marginTop: 32, maxWidth: 720 }}>
          {secs.map((s) => <Section key={s.t} s={s} />)}
          {cfg.note && <div className="note">{cfg.note}</div>}
        </div>
      )}
    </>
  );
}

function UI_ROLE_FOR(orgRole) {
  return {
    owner: "aso", admin: "aso", operator: "aso",
    coordinator: "crd", viewer: "crd",
    assessor: "rep", reporter: "rep", responder: "rep", member: "rep",
    volunteer: "vol",
  }[orgRole] || "rep";
}

function Field({ id, f, v, err, on }) {
  const common = {
    id,
    "aria-invalid": !!err,
    "aria-describedby": [f.h && `${id}-h`, err && `${id}-e`].filter(Boolean).join(" ") || undefined,
    value: v,
    onChange: (e) => on(e.target.value),
  };
  let control;
  if (f.t === "select") {
    control = (
      <select className="select" {...common}>
        <option value="">Select…</option>
        {f.o.map((o) => (Array.isArray(o) ? <option key={o[0]} value={o[0]}>{o[1]}</option> : <option key={o}>{o}</option>))}
      </select>
    );
  } else if (f.t === "area") {
    control = <textarea className="textarea" {...common} />;
  } else if (f.t === "check") {
    control = (
      <label className="check">
        <input type="checkbox" id={id} checked={v === "1"} onChange={(e) => on(e.target.checked ? "1" : "")} />
        Yes
      </label>
    );
  } else if (f.t === "ltr") {
    control = <input className="input latin" dir="ltr" placeholder={f.ph} {...common} />;
  } else if (f.t === "pass") {
    control = <input className="input latin" type="password" dir="ltr" autoComplete="current-password" {...common} />;
  } else if (f.t === "date" || f.t === "datetime") {
    control = <input className="input latin" type={f.t === "date" ? "date" : "datetime-local"} dir="ltr" {...common} />;
  } else if (f.t === "number") {
    control = <input className="input latin" type="number" inputMode="numeric" dir="ltr" {...common} />;
  } else {
    control = <input className="input" placeholder={f.ph} {...common} />;
  }
  return (
    <div className="field">
      <label htmlFor={id}>{f.l}{f.req && <span className="req" aria-hidden="true"> *</span>}</label>
      {control}
      {f.h && <div className="hint" id={`${id}-h`}>{f.h}</div>}
      {err && <div className="ferr" id={`${id}-e`}><Icon name="error" size="sm" />{err}</div>}
    </div>
  );
}

// ---------- dashboards ----------
const DOT = { ok: "ok", warn: "warn", err: "err", info: "info", mute: "mute" };
export function DashPage({ cfg }) {
  const auth = useAuth();
  const live = auth.live && !!auth.session && hasLiveDash(cfg.id);
  const ld = useLiveDash(cfg.id, live);
  if (live && ld.status === "loading") return <><PageHead title={cfg.t} tag={tagFor(cfg)} /><Skeleton /></>;
  if (live && ld.status === "error") {
    return (
      <>
        <PageHead title={cfg.t} tag={tagFor(cfg)} />
        <Banner tone="err" icon="error">Unable to load dashboard queues from the server.</Banner>
        <Btn lg onClick={ld.reload}>Retry</Btn>
      </>
    );
  }
  const blocks = live ? ld.blocks : cfg.blocks;
  return (
    <>
      <PageHead title={cfg.t} tag={tagFor(cfg)} />
      <div className="dash">
        {blocks.map((b) => (
          <section key={b.t}>
            <div className="dhead"><h2>{b.t}</h2><Link to={href(b.to)}>View all</Link></div>
            {b.rows.map((r, i) => (
              <Link key={r[0] + i} to={r[4] || href(r[3])} className="drow">
                <span className={`dot lg ${DOT[r[2]]}`} aria-hidden="true" />
                <span className="l">{r[0]}</span>
                <span className="v">{r[1]}</span>
              </Link>
            ))}
            {b.denied && <p className="muted" style={{ padding: "16px 0", fontSize: 14 }}>Your current role does not authorize this queue.</p>}
            {!b.denied && b.rows.length === 0 && (
              <p className="muted" style={{ padding: "16px 0", fontSize: 14 }}>
                {b.failed ? "Unable to load this queue." : "Nothing waiting in this queue."}
              </p>
            )}
          </section>
        ))}
      </div>
      <div className="note" style={{ marginTop: 20 }}>
        {live
          ? `Showing top items from active operational queues (updated ${when(ld.at)}).`
          : cfg.note || "Showing top active operational items across participating organizations."}
      </div>
    </>
  );
}

// ---------- workspace picker ----------
export function ScopesPage() {
  const { setRole, setCtx, fixtureWorkspaces } = useApp();
  const auth = useAuth();
  const live = auth.live && !!auth.session;
  const rows = live ? auth.workspaces : fixtureWorkspaces;
  if (live && !auth.ready) return <div className="narrow"><Skeleton /></div>;
  return (
    <div className="narrow">
      <h1 className="title">Select Workspace</h1>
      <p className="soft" style={{ marginTop: 4 }}>
        {rows.length > 1
          ? "Choose the organization, region, or platform role you want to operate under."
          : "Your active operational workspace"}
      </p>
      {live && rows.length === 0 && (
        <Banner tone="warn" icon="info">
          No active organization memberships or platform roles were found for this account. Contact an administrator.
        </Banner>
      )}
      <div className="scopelist">
        {rows.map((w, i) => (
          <Link
            key={w.key}
            className="scope"
            to={href(home[w.ui_role])}
            onClick={() => { setRole(w.ui_role); setCtx(String(i)); }}
          >
            <div style={{ flex: 1 }}>
              <div className="o">{w.org_name}</div>
              <div className="r">{w.region_name} · Role: {w.role_label}{w.readOnly ? " (Read-only)" : ""}</div>
            </div>
            <Icon name="chevron_right" size="lg" />
          </Link>
        ))}
      </div>
    </div>
  );
}
