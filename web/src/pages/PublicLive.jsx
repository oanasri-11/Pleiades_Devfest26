import { useCallback, useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useApp } from "../state/store.jsx";
import { getOffers, createPledge, pledgeStatus, cancelPledge } from "../api/public.js";
import { when } from "../api/live.js";
import { savePledge, savedPledges } from "../lib/pledges.js";
import { href } from "../lib/links.js";
import { Banner, Btn, Chips, Icon, Skeleton } from "../components/ui.jsx";

// Public donor pages backed by the real API (VITE_USE_API=1).
const errMsg = (e) => (
  e.status === 0 ? "Unable to connect. Nothing was recorded and your input is preserved."
    : e.status === 409 ? "Collection point capacity changed: it cannot accept this quantity right now. Try a smaller quantity or another point."
      : e.status === 422 ? "Invalid quantity. Enter a positive whole number."
        : e.status === 404 ? "This offer is no longer available."
          : `Unable to complete request. ${typeof e.detail === "string" ? e.detail : ""}`
);

function useOffers() {
  const [s, setS] = useState({ status: "loading", items: [], error: null, at: null });
  const load = useCallback(() => {
    setS((x) => ({ ...x, status: "loading", error: null }));
    getOffers()
      .then((items) => setS({ status: "ok", items, error: null, at: new Date() }))
      .catch((error) => setS((x) => ({ ...x, status: "error", error })));
  }, []);
  useEffect(load, [load]);
  return { ...s, reload: load };
}

export function LiveHome() {
  const [sp, setSp] = useSearchParams();
  const o = useOffers();
  const regionMap = new Map();
  for (const x of o.items) {
    if (!regionMap.has(x.region_id)) regionMap.set(x.region_id, x.region_name || `Region ${regionMap.size + 1}`);
  }
  const regionEntries = [...regionMap.entries()];
  const reg = sp.get("region") || "";
  const list = o.items.filter((x) => !reg || x.region_id === reg);

  return (
    <div className="pubhome">
      {o.status === "error" && (
        <Banner tone={o.error?.status === 0 ? "offline" : "err"} icon={o.error?.status === 0 ? "cloud_off" : "error"}>
          {o.error?.status === 0 ? "Unable to reach the server." : "Failed to load verified shortages."}{" "}
          <button type="button" className="btn" onClick={o.reload}>Retry</button>
        </Banner>
      )}
      <h1>Current Supply Needs</h1>
      <p className="lead">
        Verified by local relief teams. Quantities appear as ranges to protect household privacy. Select a need, pledge a quantity, and drop it off at a collection point.
      </p>
      {regionEntries.length > 1 && (
        <div className="chips" style={{ marginTop: 24 }}>
          <span className="chiplabel">Region</span>
          <Chips
            label="Region"
            items={[["", "All"], ...regionEntries]}
            value={reg}
            onPick={(r) => setSp(r ? { region: r } : {}, { replace: true })}
          />
        </div>
      )}
      {o.status === "loading" && <Skeleton />}
      {o.status === "ok" && (
        <div className="offers-meta">
          <span className="muted num">Updated {when(o.at)} · Showing {list.length} of {o.items.length}</span>
          <Link to={href("P04")} className="meta-link">View regional statistics &amp; charts</Link>
        </div>
      )}
      <div className="offers">
        {list.map((x) => (
          <Link key={`${x.offer_ref}-${x.collection_point_id}`} to={`/offers/${x.offer_ref}?cp=${x.collection_point_id}`} state={{ from: sp.toString() }} className="offer">
            <div style={{ flex: 1, minWidth: 0 }}>
              <div className="item">{x.item_name || `Verified Item #${String(x.item_id).slice(0, 4)}`}</div>
              <div className="need">Needed: <bdi dir="ltr" className="num">{x.quantity_band}</bdi> {x.canonical_unit}</div>
              <div className="where">
                {x.region_name || "Region"} · {x.collection_point_name || "Collection Point"} · Updated {when(x.as_of)}
              </div>
            </div>
            <Icon name="chevron_right" size="lg" />
          </Link>
        ))}
      </div>
      {o.status === "ok" && list.length === 0 && (
        <p style={{ padding: "32px 0", fontSize: 16 }} className="soft">
          No verified shortages are currently open. Thank you for your support.
        </p>
      )}
    </div>
  );
}

const TITLES = ["Shortage & Collection Point Details", "Pledge Quantity", "Pledge Confirmed"];

export function LivePledge() {
  const { ref } = useParams();
  const [sp] = useSearchParams();
  const cpParam = sp.get("cp");
  const { advance } = useApp();
  const o = useOffers();
  const offer = o.items.find((x) => x.offer_ref === ref && (!cpParam || x.collection_point_id === cpParam))
    || o.items.find((x) => x.offer_ref === ref);
  const [step, setStep] = useState(0);
  const [qty, setQty] = useState(1);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [made, setMade] = useState(null);
  const set = (v) => { setQty(Math.max(1, Math.min(100000, Number(v) || 1))); setErr(""); };

  const confirm = async () => {
    setBusy(true); setErr("");
    try {
      const r = await createPledge({ offer_ref: offer.offer_ref, collection_point_id: offer.collection_point_id, quantity: qty });
      savePledge({ id: r.pledge_id, token: r.management_token, drop_off_ref: r.drop_off_ref, at: new Date().toISOString() });
      setMade(r); setStep(2); advance(1);
    } catch (e) { setErr(errMsg(e)); } finally { setBusy(false); }
  };

  if (o.status === "loading") return <div className="narrow"><Skeleton /></div>;
  if (o.status === "error") {
    return (
      <div className="narrow">
        <Banner tone="err" icon="error">{errMsg(o.error)}</Banner>
        <Btn lg onClick={o.reload}>Retry</Btn>
      </div>
    );
  }
  if (!offer && step < 2) {
    return (
      <div className="narrow">
        <h1 className="title">Offer no longer available</h1>
        <p className="soft">Coverage may be complete or requirements changed. Select another verified shortage.</p>
        <Btn kind="primary" lg to={href("P01")}>Back to shortages</Btn>
      </div>
    );
  }

  return (
    <div className="narrow">
      <div className="stepno">Step {step + 1} of 3</div>
      <h1 className="title">{TITLES[step]}</h1>
      {offer && (
        <>
          <div className="ditem">{offer.item_name || `Verified Item #${String(offer.item_id).slice(0, 4)}`}</div>
          <div className="dneed">
            Needed: <bdi dir="ltr" className="num">{offer.quantity_band}</bdi> {offer.canonical_unit} · {offer.region_name || ""}
          </div>
        </>
      )}
      {step === 0 && offer && (
        <>
          <div className="dlist">
            <div className="row">
              <div className="k">Collection point</div>
              <div className="big">{offer.collection_point_name || "Verified Collection Point"}</div>
              {offer.public_address && <div>{offer.public_address}</div>}
            </div>
            {offer.operating_hours && (
              <div className="row split"><span className="muted">Receiving hours</span><b className="num">{offer.operating_hours}</b></div>
            )}
            <div className="row">
              {offer.handling_instructions || "A pledge records your commitment. After confirmation, you will receive a drop-off reference code to present to intake staff."}
            </div>
          </div>
          <div style={{ marginTop: 24 }}><Btn kind="primary" lg block onClick={() => setStep(1)}>Select quantity</Btn></div>
        </>
      )}
      {step === 1 && offer && (
        <>
          <label className="chiplabel" htmlFor="qty" style={{ display: "block", marginTop: 24 }}>Quantity you pledge</label>
          <div className="stepper">
            <button type="button" className="sbtn" aria-label="Decrease" onClick={() => set(qty - 10)}>
              <Icon name="remove" size="lg" />
            </button>
            <div>
              <input id="qty" inputMode="numeric" value={qty} onChange={(e) => set(e.target.value.replace(/\D/g, ""))} />
              <div className="unit">{offer.canonical_unit}</div>
            </div>
            <button type="button" className="sbtn" aria-label="Increase" onClick={() => set(qty + 10)}>
              <Icon name="add" size="lg" />
            </button>
          </div>
          {err && <div className="banner err" role="alert" style={{ marginTop: 12 }}><Icon name="error" /><span>{err}</span></div>}
          <div className="formactions" style={{ marginTop: 20 }}>
            <Btn lg onClick={() => { setStep(0); setErr(""); }}>Back</Btn>
            <Btn kind="primary" lg onClick={confirm} disabled={busy}>{busy ? "Recording pledge…" : "Confirm pledge"}</Btn>
          </div>
        </>
      )}
      {step === 2 && made && (
        <>
          <div className="banner ok" style={{ marginTop: 24 }}>
            <Icon name="check_circle" size="lg" />
            <span style={{ fontSize: 16 }}>
              Your pledge of <span className="num">{made.accepted_quantity}</span> {offer?.canonical_unit}
              {made.accepted_quantity < qty ? " (partially accepted based on available capacity)" : ""} has been recorded. Supplies count toward inventory only after physical intake is logged.
            </span>
          </div>
          <div className="dlist" style={{ marginTop: 20 }}>
            <div className="row"><div className="muted">Drop-off reference (present to collection point staff)</div><div className="dropref">{made.drop_off_ref}</div></div>
            <div className="row split"><span className="muted">Expires</span><b>{when(made.expires_at)}</b></div>
            <div className="row">Your pledge management token is saved on this device only and is never placed in URLs.</div>
          </div>
          <div className="formactions" style={{ marginTop: 20 }}>
            <Btn kind="primary" lg to={href("P03")} style={{ flex: "none" }}>View my pledge status</Btn>
            <Btn lg to={href("P01")} style={{ flex: "none" }}>Back to shortages</Btn>
          </div>
        </>
      )}
    </div>
  );
}

const ST = {
  active: ["Active", "info", "No items received yet. Deliver before the pledge expires."],
  partially_received: ["Partially received", "warn", "Part of your pledge was received on-site. Unreceived units expire at the deadline unless delivered."],
  received: ["Fully received", "ok", "Thank you. All pledged items have been logged into stock."],
  expired: ["Expired", "mute", "The deadline passed. Received units remain recorded; unreceived units expired."],
  cancelled: ["Cancelled", "mute", "Remaining unreceived units were cancelled. Units already received remain recorded."],
};

export function LiveStatus() {
  const { setDlg, tip } = useApp();
  const saved = savedPledges().filter((x) => x.id && x.token);
  const [idx, setIdx] = useState(0);
  const cur = saved[idx];
  const [s, setS] = useState({ status: cur ? "loading" : "none", data: null, error: null });
  const load = useCallback(() => {
    if (!cur) return;
    setS((x) => ({ ...x, status: "loading", error: null }));
    pledgeStatus(cur.id, cur.token)
      .then((data) => setS({ status: "ok", data, error: null }))
      .catch((error) => setS((x) => ({ ...x, status: "error", error })));
  }, [cur?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(load, [load]);

  if (!cur) {
    return (
      <div className="narrow-lg">
        <h1 className="title">My Pledges</h1>
        <div className="empty">
          <Icon name="receipt_long" size="xl" />
          <h2>No pledge saved on this device</h2>
          <p>Management tokens are stored locally on the device used to submit a pledge. Browse verified shortages to create one.</p>
          <Btn kind="primary" lg to={href("P01")}>Browse shortages</Btn>
        </div>
      </div>
    );
  }
  if (s.status === "loading") return <div className="narrow-lg"><Skeleton /></div>;
  if (s.status === "error") {
    return (
      <div className="narrow-lg">
        <h1 className="title">My Pledges</h1>
        <Banner tone={s.error?.status === 0 ? "offline" : "err"} icon="cloud_off">
          {s.error?.status === 0 ? "Unable to reach the server. Try again." : s.error?.status === 404 || s.error?.status === 403 ? "Pledge not found or management token invalid." : "Unable to load pledge status."}
        </Banner>
        <Btn lg onClick={load}>Retry</Btn>
      </div>
    );
  }

  const d = s.data;
  const m = ST[d.status] || [d.status, "mute", ""];
  const pct = Math.round((d.received_total / d.pledged_total) * 100);
  const cancellable = d.status === "active" || d.status === "partially_received";
  return (
    <div className="narrow-lg">
      <h1 className="title">My Pledges</h1>
      <div className="tag">Source: management token stored locally on this device. No account required.</div>
      {saved.length > 1 && (
        <div className="chips" style={{ marginTop: 12 }}>
          <Chips small label="My pledges" items={saved.map((p, i) => [String(i), p.drop_off_ref])} value={String(idx)} onPick={(i) => setIdx(+i)} />
        </div>
      )}
      <div className="ditem"><bdi dir="ltr" className="mono" style={{ fontSize: 18 }}>{d.drop_off_ref}</bdi></div>
      <div className="statusline"><span className={`dot lg ${m[1]}`} />{m[0]}</div>
      <div className="metrics">
        <div><div className="k">Pledged</div><div className="v">{d.pledged_total}</div></div>
        <div><div className="k">Received</div><div className="v">{d.received_total}</div></div>
        <div><div className="k">Remaining</div><div className="v">{d.outstanding_total}</div></div>
      </div>
      <div className="bar" role="progressbar" aria-valuenow={pct} aria-valuemin="0" aria-valuemax="100" aria-label="Receipt progress">
        <i style={{ width: `${pct}%` }} />
      </div>
      <p className="soft" style={{ marginTop: 16, fontSize: 14 }}>{m[2]} Expires {when(d.expires_at)}.</p>
      <div className="dlist" style={{ marginTop: 12 }}>
        <div className="row"><b>{d.collection_point_name}</b>{d.public_address ? ` · ${d.public_address}` : ""}</div>
        {d.handling_instructions && <div className="row">{d.handling_instructions}</div>}
      </div>
      {cancellable && (
        <div style={{ marginTop: 20 }}>
          <Btn
            kind="danger"
            lg
            onClick={() => setDlg({
              t: "Cancel remaining pledge?",
              b: `Only unreceived units (${d.outstanding_total}) will be cancelled. Units already received remain recorded.`,
              ok: "Cancel remaining units",
              cancel: "Keep pledge",
              danger: 1,
              run: async () => { await cancelPledge(cur.id, cur.token); tip("Remaining pledge units cancelled"); load(); },
            })}
          >
            Cancel remaining pledge
          </Btn>
        </div>
      )}
    </div>
  );
}
