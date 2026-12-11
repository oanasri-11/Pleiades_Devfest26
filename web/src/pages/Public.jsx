import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useApp } from "../state/store.jsx";
import { OFFERS, REGIONS, SAMPLE_PLEDGES, makeDropRef } from "../data/fixtures.js";
import { savedPledges, savePledge } from "../lib/pledges.js";
import { href } from "../lib/links.js";
import { Banner, Btn, Chips, Icon } from "../components/ui.jsx";

export function PublicHome() {
  const [sp, setSp] = useSearchParams();
  const reg = sp.get("region") || "All";
  const list = OFFERS.filter((o) => reg === "All" || o.reg === reg);
  return (
    <div className="pubhome">
      <h1>Current Supply Needs</h1>
      <p className="lead">
        Verified by local relief teams across Algeria. Quantities appear as ranges to protect household privacy. Select any need to pledge supplies to a collection point.
      </p>
      <div className="chips" style={{ marginTop: 24 }}>
        <span className="chiplabel" id="reg-l">Region</span>
        <Chips
          label="Region"
          items={REGIONS.map((r) => [r, r])}
          value={reg}
          onPick={(r) => setSp(r === "All" ? {} : { region: r }, { replace: true })}
        />
      </div>
      <div className="offers-meta">
        <span className="muted num">Showing {list.length} of {OFFERS.length} verified shortages</span>
        <Link to={href("P04")} className="meta-link">View regional statistics &amp; charts</Link>
      </div>
      <div className="offers">
        {list.map((o) => (
          <Link key={o.ref} to={`/offers/${o.ref}`} state={{ from: sp.toString() }} className="offer">
            <div style={{ flex: 1, minWidth: 0 }}>
              <div className="item">{o.item}</div>
              <div className="need">Needed: {o.band} {o.unit}</div>
              <div className="where">{o.reg} · {o.pt}</div>
            </div>
            <Icon name="chevron_right" size="lg" />
          </Link>
        ))}
      </div>
      {list.length === 0 && (
        <p style={{ padding: "32px 0", fontSize: 16 }} className="soft">
          No verified shortages are currently open in this region. Thank you for your support.
        </p>
      )}
    </div>
  );
}

const TITLES = ["Shortage & Collection Point Details", "Pledge Quantity", "Pledge Confirmed"];

export function Pledge() {
  const { ref } = useParams();
  const { advance } = useApp();
  const o = OFFERS.find((x) => x.ref === ref) || OFFERS[0];
  const [step, setStep] = useState(0);
  const [qty, setQty] = useState(Math.min(60, o.cap));
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [dropRef, setDropRef] = useState("");
  const set = (v) => { setQty(Math.max(1, Math.min(100000, Number(v) || 1))); setErr(""); };

  const confirm = () => {
    if (qty > o.cap) {
      return setErr(
        `Capacity exceeded (409): This collection point can currently accept up to ${o.cap} ${o.unit}. Enter a smaller quantity or select another collection point.`,
      );
    }
    setBusy(true);
    setTimeout(() => {
      const code = makeDropRef(o.ref);
      const createdId = `fx-${o.ref}-${Date.now()}`;
      savePledge({
        id: createdId,
        token: `tok-${createdId}`,
        drop_off_ref: code,
        item: o.item,
        unit: o.unit,
        reg: o.reg,
        pt: o.pt,
        addr: o.addr,
        hours: o.hours,
        status: "active",
        pledged_total: qty,
        received_total: 0,
        expires_at: "14 Dec 2026 · 14:20 UTC",
        at: new Date().toISOString(),
      });
      setDropRef(code);
      setBusy(false);
      setStep(2);
      if (o.ref === "bt-alg") advance(1);
    }, 250);
  };

  return (
    <div className="narrow">
      <div className="stepno">Step {step + 1} of 3</div>
      <h1 className="title">{TITLES[step]}</h1>
      <div className="ditem">{o.item}</div>
      <div className="dneed">Needed: {o.band} {o.unit} · {o.reg}</div>

      {step === 0 && (
        <>
          <div className="dlist">
            <div className="row"><div className="k">Collection point</div><div className="big">{o.pt}</div><div>{o.addr}</div></div>
            <div className="row split"><span className="muted">Receiving hours</span><b className="num">{o.hours}</b></div>
            <div className="row">{o.ins}</div>
          </div>
          <div style={{ marginTop: 24 }}>
            <Btn kind="primary" lg block onClick={() => setStep(1)}>Select quantity</Btn>
          </div>
        </>
      )}
      {step === 1 && (
        <>
          <label className="chiplabel" htmlFor="qty" style={{ display: "block", marginTop: 24 }}>Quantity you pledge</label>
          <div className="stepper">
            <button type="button" className="sbtn" aria-label="Decrease" onClick={() => set(qty - 10)}>
              <Icon name="remove" size="lg" />
            </button>
            <div>
              <input id="qty" inputMode="numeric" value={qty} onChange={(e) => set(e.target.value.replace(/\D/g, ""))} aria-describedby="qty-h" />
              <div className="unit">{o.unit}</div>
            </div>
            <button type="button" className="sbtn" aria-label="Increase" onClick={() => set(qty + 10)}>
              <Icon name="add" size="lg" />
            </button>
          </div>
          <div className="dlist" style={{ marginTop: 20 }}>
            <div className="row split"><span className="muted">Deliver to</span><b>{o.pt}</b></div>
            <div className="row split"><span className="muted">Collection point capacity</span><b className="num">{o.cap} {o.unit}</b></div>
            <div className="row split"><span className="muted">Pledge expires</span><b>After 72 hours</b></div>
          </div>
          {err && <div className="banner err" role="alert" style={{ marginTop: 12 }}><Icon name="error" /><span>{err}</span></div>}
          <div className="formactions" style={{ marginTop: 20 }}>
            <Btn lg onClick={() => { setStep(0); setErr(""); }}>Back</Btn>
            <Btn kind="primary" lg onClick={confirm} aria-disabled={busy}>{busy ? "Recording pledge…" : "Confirm pledge"}</Btn>
          </div>
          <div className="hint" id="qty-h" style={{ marginTop: 8 }}>Quantities exceeding remaining collection point capacity are rejected.</div>
        </>
      )}
      {step === 2 && (
        <>
          <div className="banner ok" style={{ marginTop: 24 }}>
            <Icon name="check_circle" size="lg" />
            <span style={{ fontSize: 16 }}>
              Your pledge of <span className="num">{qty}</span> {o.unit} has been recorded. A pledge is an intention; supplies count toward inventory only after physical intake at the collection point.
            </span>
          </div>
          <div className="dlist" style={{ marginTop: 20 }}>
            <div className="row"><div className="muted">Drop-off reference (present to collection point staff)</div><div className="dropref">{dropRef}</div></div>
            <div className="row split"><span className="muted">Collection point</span><b>{o.pt}</b></div>
            <div className="row split"><span className="muted">Expires</span><b>14 Dec 2026 · 14:20 UTC</b></div>
            <div className="row">Your pledge management token has been saved on this device. Do not share it publicly.</div>
          </div>
          <div className="formactions" style={{ marginTop: 20 }}>
            <Btn kind="primary" lg to={href("P03")} style={{ flex: "none" }}>View my pledge status</Btn>
            <Btn lg to={href("P01")} style={{ flex: "none" }}>Back to verified shortages</Btn>
          </div>
        </>
      )}
    </div>
  );
}

const ST = {
  active: { l: "Active", d: "info", n: "No items received yet. Deliver before the pledge expires." },
  partially_received: { l: "Partially received", d: "warn", n: "Part of your pledge was received on-site. Remaining units expire after the deadline unless delivered." },
  received: { l: "Fully received", d: "ok", n: "Thank you. All pledged items have been logged into stock." },
  expired: { l: "Expired", d: "mute", n: "The deadline passed. Received units remain recorded; the unreceived remainder expired." },
  cancelled: { l: "Cancelled", d: "mute", n: "The unreceived remainder was cancelled. Units already received remain recorded." },
};

export function PledgeStatus() {
  const { setDlg, tip } = useApp();
  const [cancelledIds, setCancelledIds] = useState({});
  const allPledges = [
    ...savedPledges().filter((x) => x.drop_off_ref && x.pledged_total),
    ...SAMPLE_PLEDGES.filter((sp) => !savedPledges().some((sv) => sv.drop_off_ref === sp.drop_off_ref)),
  ];
  const [idx, setIdx] = useState(0);
  const current = allPledges[idx] || SAMPLE_PLEDGES[0];
  const statusKey = cancelledIds[current.id] ? "cancelled" : current.status;
  const m = ST[statusKey] || ST.active;
  const out = statusKey === "cancelled" || statusKey === "expired" ? 0 : Math.max(0, current.pledged_total - current.received_total);
  const pct = current.pledged_total > 0 ? Math.round((current.received_total / current.pledged_total) * 100) : 0;
  const cancellable = statusKey === "active" || statusKey === "partially_received";

  return (
    <div className="narrow-lg">
      <h1 className="title">My Pledges</h1>
      <div className="tag">Source: management token stored locally on this device. No account required.</div>
      {allPledges.length > 1 && (
        <div className="chips" style={{ marginTop: 16 }}>
          <span className="chiplabel">Select pledge:</span>
          <Chips
            small
            label="My pledges"
            items={allPledges.map((p, i) => [String(i), `${p.drop_off_ref} · ${p.reg}`])}
            value={String(idx)}
            onPick={(v) => setIdx(+v)}
          />
        </div>
      )}
      <div className="ditem">{current.item} · <bdi dir="ltr" className="mono" style={{ fontSize: 18 }}>{current.drop_off_ref}</bdi></div>
      <div className="statusline"><span className={`dot lg ${m.d}`} />{m.l}</div>
      <div className="metrics">
        <div><div className="k">Pledged</div><div className="v">{current.pledged_total}</div></div>
        <div><div className="k">Received</div><div className="v">{current.received_total}</div></div>
        <div><div className="k">Remaining</div><div className="v">{out}</div></div>
      </div>
      <div className="bar" role="progressbar" aria-valuenow={pct} aria-valuemin="0" aria-valuemax="100" aria-label="Receipt progress">
        <i style={{ width: `${pct}%` }} />
      </div>
      <p className="soft" style={{ marginTop: 16, fontSize: 14 }}>{m.n} Deadline: {current.expires_at}.</p>
      <div className="dlist" style={{ marginTop: 12 }}>
        <div className="row">{current.pt} · {current.addr} · {current.hours}</div>
      </div>
      {cancellable && (
        <div style={{ marginTop: 20 }}>
          <Btn
            kind="danger"
            lg
            onClick={() => setDlg({
              t: "Cancel remaining pledge?",
              b: `Only unreceived units (${out} ${current.unit}) will be cancelled. Any units already received remain recorded.`,
              ok: "Cancel remaining units",
              cancel: "Keep pledge",
              msg: "Remaining pledge units cancelled",
              danger: 1,
              run: async () => {
                setCancelledIds((prev) => ({ ...prev, [current.id]: true }));
                tip("Remaining pledge units cancelled");
              },
            })}
          >
            Cancel remaining pledge
          </Btn>
        </div>
      )}
    </div>
  );
}
