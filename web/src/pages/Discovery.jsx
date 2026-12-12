import { useCallback, useEffect, useRef, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { api, page } from "../api/client.js";
import { useApp } from "../state/store.jsx";
import { useAuth } from "../state/auth.jsx";
import { Banner, Btn, Icon, Skeleton } from "../components/ui.jsx";
import { PageHead } from "./Generic.jsx";

// Basemap tiles: OpenStreetMap by default; set VITE_TILE_URL to a self-hosted/offline tile server for field deployments.
const TILE_URL = import.meta.env.VITE_TILE_URL || "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const TILE_ATTRIBUTION = import.meta.env.VITE_TILE_URL ? "Map tiles" : "&copy; OpenStreetMap contributors";

// Humanitarian Discovery Map: information coverage per zone, blind spots, discovery missions.
// Coverage status is information-only: it never means "safe" and never means "needs resolved".
const STATUS = {
  UNKNOWN: { label: "Unknown", color: "#9aa39e", note: "No reliable information" },
  REPORTED: { label: "Reported", color: "#5aa2bb", note: "Reports received, no field assessment" },
  VISITED: { label: "Visited", color: "#e5b64a", note: "Team presence recorded, not assessed" },
  ASSESSED: { label: "Assessed", color: "#3fa383", note: "Recent authorized field assessment" },
  STALE: { label: "Stale", color: "#d86b4d", note: "Information is outdated" },
};
const MANAGE = ["owner", "admin", "coordinator", "operator"];
const MISSION_NEXT = { pending: ["assign", "cancel"], assigned: ["start", "cancel", "inaccessible"], in_progress: ["complete", "cancel", "inaccessible"] };
const ACTION_LABEL = { assign: "Assign team", start: "Start", complete: "Complete", cancel: "Cancel", inaccessible: "Mark inaccessible" };

const ago = (iso) => {
  if (!iso) return "never";
  const h = (Date.now() - new Date(iso).getTime()) / 3600000;
  if (h < 1) return `${Math.max(1, Math.round(h * 60))} min ago`;
  return h < 48 ? `${Math.round(h)} h ago` : `${Math.round(h / 24)} d ago`;
};
const errText = (e) => (typeof e?.detail === "string" ? e.detail : e?.message || "Request failed");

const centroid = (z) => [z.polygon.reduce((a, p) => a + p[0], 0) / z.polygon.length, z.polygon.reduce((a, p) => a + p[1], 0) / z.polygon.length];

function ZoneMap({ zones, layers, selected, onSelect }) {
  const host = useRef(null), map = useRef(null), group = useRef(null), fitted = useRef("");
  const pick = useRef(onSelect);
  pick.current = onSelect;

  useEffect(() => {
    fitted.current = ""; // a fresh map (e.g. StrictMode remount) always needs its initial view
    const m = L.map(host.current, { zoomControl: true, attributionControl: true });
    m.setView([28, 3], 5);
    L.tileLayer(TILE_URL, { maxZoom: 18, attribution: TILE_ATTRIBUTION }).addTo(m);
    group.current = L.layerGroup().addTo(m);
    const labels = () => host.current && host.current.classList.toggle("disc-nolabel", m.getZoom() < 9); // avoid label clutter when zoomed out
    m.on("zoomend", labels); labels();
    map.current = m;
    const ro = new ResizeObserver(() => m.invalidateSize());
    ro.observe(host.current);
    return () => { ro.disconnect(); m.remove(); map.current = null; };
  }, []);

  useEffect(() => {
    const m = map.current, grp = group.current;
    if (!m || !grp) return;
    grp.clearLayers();
    const key = zones.map((z) => z.id).join();
    if (zones.length && fitted.current !== key) {
      const bounds = L.latLngBounds(zones.flatMap((z) => z.polygon));
      const fit = () => { if (map.current === m) { m.invalidateSize(); m.fitBounds(bounds, { padding: [24, 24], animate: false }); } };
      fit(); setTimeout(fit, 300); // refit once layout has settled
      fitted.current = key;
    }
    for (const z of zones) {
      const B = z.layers.B, sel = selected === z.id;
      const rect = L.polygon(z.polygon, {
        lineJoin: "round",
        color: sel ? "#132a24" : layers.B && B.assessed ? "#1a4338" : layers.B && B.visited ? "#3fa383" : "#566b64",
        weight: sel ? 5 : layers.B && B.assessed ? 4 : 2,
        dashArray: layers.B && B.active_missions ? "8 6" : null,
        fillColor: STATUS[z.status].color, fillOpacity: 0.38,
      }).addTo(grp);
      const extra = [layers.A && z.layers.A.requests_received ? `${z.layers.A.requests_received} req` : "",
        layers.C ? `${z.layers.C.reported_requests}R·${z.layers.C.verified_needs}V${z.layers.C.pending_interventions ? `·${z.layers.C.pending_interventions}M` : ""}` : ""].filter(Boolean).join(" ");
      rect.bindTooltip(`<b>${z.name.replace(/^.* Sector /, "Sector ")}</b><br>${STATUS[z.status].label}${extra ? `<br>${extra}` : ""}`, { permanent: true, direction: "center", className: "disc-label" });
      rect.on("click", () => pick.current(z.id));
      if (layers.B && B.inaccessible) L.marker(centroid(z), { icon: L.divIcon({ className: "disc-x", html: "✕", iconSize: [28, 28] }), interactive: false }).addTo(grp);
      if (layers.A) {
        z.layers.A.origin_points.forEach((p) => L.circleMarker([p.lat, p.lon], { radius: 7, color: "#fff", weight: 2, fillColor: "#d86b4d", fillOpacity: 1 }).bindTooltip("Request origin (approximate)").on("click", () => pick.current(z.id)).addTo(grp));
        z.layers.A.collection_points.forEach((p) => L.marker([p.lat, p.lon], { icon: L.divIcon({ className: "disc-col", iconSize: [14, 14] }) }).bindTooltip(`Offline collection ${p.at ? new Date(p.at).toLocaleString() : ""}`).on("click", () => pick.current(z.id)).addTo(grp));
      }
    }
  }, [zones, layers, selected]);

  return <div ref={host} className="leaflet-host" role="application" aria-label="Zone coverage map" />;
}

function Legend({ layers }) {
  return (
    <div className="disc-legend" aria-label="Legend">
      {Object.entries(STATUS).map(([k, v]) => <span key={k}><i style={{ background: v.color }} />{v.label}: {v.note}</span>)}
      {layers.A && <span><b style={{ color: "#d86b4d" }}>●</b> request origin · <b>■</b> offline collection point · "n req" = requests received</span>}
      {layers.B && <span>thick dark border = assessed · green border = visited · dashed = active mission · ✕ = inaccessible</span>}
      {layers.C && <span>nR · nV · nM = reported requests · verified needs · active missions</span>}
    </div>
  );
}

function MissionRow({ m, canManage, canField, busy, teams, onAction, onSubmit }) {
  const [user, setUser] = useState("");
  const actions = (MISSION_NEXT[m.status] || []).filter((a) => canManage || (canField && ["start", "complete", "inaccessible"].includes(a)));
  return (
    <li style={{ padding: "8px 0", borderBottom: "1px solid var(--line-soft)" }}>
      <div><b>{m.status.replace("_", " ")}</b> · {m.assigned_to || "unassigned"}</div>
      <div className="tag">{m.objective}</div>
      <div className="chips" style={{ marginTop: 6 }}>
        {actions.map((a) => a === "assign" ? (
          <span key={a} className="chips">
            <select className="select" aria-label="Team" value={user} onChange={(e) => setUser(e.target.value)} style={{ minHeight: 36 }}>
              <option value="">Select team…</option>{teams.map((t) => <option key={t.user_id} value={t.user_id}>{t.full_name}</option>)}
            </select>
            <Btn disabled={busy || !user} onClick={() => onAction(m.id, "assign", user)}>{ACTION_LABEL[a]}</Btn>
          </span>
        ) : <Btn key={a} disabled={busy} kind={a === "cancel" || a === "inaccessible" ? "danger" : ""} onClick={() => onAction(m.id, a)}>{ACTION_LABEL[a]}</Btn>)}
      </div>
      {m.status === "in_progress" && canField && <FieldForm mission={m} busy={busy} onSubmit={onSubmit} />}
    </li>
  );
}

// Web fallback for field data normally synchronized from the WASL mobile app.
function FieldForm({ mission, busy, onSubmit }) {
  const [kind, setKind] = useState("visit");
  const [count, setCount] = useState(0);
  const [outcome, setOutcome] = useState("needs_confirmed");
  return (
    <details style={{ marginTop: 8 }}>
      <summary>Submit field data (web fallback for mobile sync)</summary>
      <div className="field"><label>Type</label>
        <select className="select" value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="visit">Field visit</option><option value="collection">Offline messages collected</option>
          <option value="request_origin">Emergency request origin</option><option value="assessment">Field assessment (assessors)</option>
        </select></div>
      {(kind === "collection" || kind === "request_origin") && <div className="field"><label>Requests</label><input className="input latin" type="number" min="0" max="1000" value={count} onChange={(e) => setCount(+e.target.value)} /></div>}
      {kind === "assessment" && <div className="field"><label>Outcome</label>
        <select className="select" value={outcome} onChange={(e) => setOutcome(e.target.value)}>
          <option value="needs_confirmed">Needs confirmed</option><option value="no_urgent_needs_found">No urgent needs found</option>
          <option value="partial">Partial assessment</option><option value="inaccessible">Area inaccessible</option>
        </select></div>}
      <Btn kind="primary" disabled={busy} onClick={() => onSubmit(mission, { kind, request_count: count, outcome: kind === "assessment" ? outcome : undefined })}>Submit</Btn>
    </details>
  );
}

function ZonePanel({ z, missions, canManage, canField, busy, teams, onCreate, onAction, onSubmit }) {
  const [objective, setObjective] = useState("Explore the zone, collect pending offline requests and complete a field assessment.");
  const [team, setTeam] = useState("");
  const [dup, setDup] = useState(false);
  const p = z.priority;
  return (
    <div className="disc-panel">
      <h2>{z.name}</h2>
      <div className="tag num" dir="ltr">{z.code}</div>
      <p style={{ margin: "8px 0" }}><b>{STATUS[z.status].label}</b>: {STATUS[z.status].note}.{z.blind_spot && <> <span className="disc-pill High">Information blind spot</span></>}</p>
      <p style={{ margin: "4px 0" }}>Exploration priority <span className={`disc-pill ${p.level}`}>{p.level} · {p.score}</span></p>
      <p className="tag">{p.explanation} {p.note}</p>
      <dl>
        <dt>Last emergency report</dt><dd>{ago(z.last_report_at)}</dd>
        <dt>Last offline collection</dt><dd>{ago(z.last_collection_at)}</dd>
        <dt>Last field visit</dt><dd>{ago(z.last_visit_at)}</dd>
        <dt>Last field assessment</dt><dd>{ago(z.last_assessment_at)}{z.layers.B.last_assessment_outcome ? ` (${z.layers.B.last_assessment_outcome.replace(/_/g, " ")})` : ""}</dd>
        <dt>Last synchronization</dt><dd>{ago(z.last_sync_at)}</dd>
        <dt>Pending requests</dt><dd>{z.pending_requests}</dd>
        <dt>Accessibility</dt><dd>{z.accessibility}</dd>
        <dt>Population / exposure</dt><dd>{z.population_estimate ?? "unknown"} / {z.exposure ?? "unknown"}</dd>
      </dl>
      <div className="disc-sub">Evidence</div>
      {z.evidence.length === 0 ? <p className="tag">No evidence recorded. Silence is not proof of a blackout or of safety.</p> : (
        <ul className="disc-rank">{z.evidence.map((e, i) => <li key={i} style={{ padding: "4px 0", fontSize: 13 }}>{e.kind.replace(/_/g, " ")}{e.request_count ? ` ×${e.request_count}` : ""} · {ago(e.observed_at)} · <span style={{ color: e.fresh ? "var(--ok)" : "var(--err-ink)" }}>{e.fresh ? "fresh" : "outdated"}</span> · {e.source}</li>)}</ul>
      )}
      <div className="disc-sub">Discovery missions</div>
      {missions.length === 0 ? <p className="tag">No exploration missions for this zone.</p> : (
        <ul className="disc-rank">{missions.map((m) => <MissionRow key={m.id} m={m} canManage={canManage} canField={canField} busy={busy} teams={teams} onAction={onAction} onSubmit={onSubmit} />)}</ul>
      )}
      {canManage ? (
        <>
          <div className="disc-sub">Create Discovery Mission</div>
          <div className="field"><label htmlFor="obj">Objective</label><textarea id="obj" className="textarea" rows={3} value={objective} onChange={(e) => setObjective(e.target.value)} /></div>
          <div className="field"><label htmlFor="team">Assign available team (optional)</label>
            <select id="team" className="select" value={team} onChange={(e) => setTeam(e.target.value)}><option value="">Assign later</option>{teams.map((t) => <option key={t.user_id} value={t.user_id}>{t.full_name}</option>)}</select></div>
          {z.layers.B.active_missions > 0 && <label style={{ display: "flex", gap: 6, marginBottom: 8 }}><input type="checkbox" checked={dup} onChange={(e) => setDup(e.target.checked)} />Authorize duplicate active mission (org admin only)</label>}
          <Btn kind="primary" block disabled={busy || objective.trim().length < 3} onClick={() => onCreate(z.id, objective, team, dup)}>Create Discovery Mission</Btn>
        </>
      ) : <p className="tag" style={{ marginTop: 12 }}>Creating missions needs a coordinator or operator membership covering this incident's region. Switch workspace (sidebar) or ask your administrator.</p>}
    </div>
  );
}

export default function DiscoveryPage() {
  const { ctx, tip } = useApp();
  const auth = useAuth();
  const ws = auth.workspaces[+ctx] || auth.workspaces[0];
  const canField = !!ws && !ws.readOnly;
  const [incidents, setIncidents] = useState(null);
  const [incident, setIncident] = useState("");
  const [data, setData] = useState(null);
  const [teams, setTeams] = useState([]);
  const [layers, setLayers] = useState({ A: true, B: true, C: true });
  const [sel, setSel] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  // Missions are created on behalf of the membership that covers the incident's region (not necessarily the active workspace).
  const mgr = data && auth.workspaces.find((w) => MANAGE.includes(w.org_role) && !w.readOnly && w.region_id === data.incident.region_id);
  const canManage = !!mgr;

  useEffect(() => {
    page("/incidents", { limit: 100 }).then((p) => { setIncidents(p.items); setIncident((i) => i || p.items[0]?.id || ""); }).catch((e) => { setErr(errText(e)); setIncidents([]); });
  }, []);

  const load = useCallback(async () => {
    if (!incident) return;
    try {
      setData(await api("/discovery/map", { query: { incident_id: incident } }));
      setErr("");
    } catch (e) { setErr(errText(e)); setData(null); }
    api("/discovery/teams", { query: { incident_id: incident }, quiet: true }).then(setTeams).catch(() => setTeams([]));
  }, [incident]);
  useEffect(() => { setData(null); setSel(null); load(); }, [load]);

  const act = async (fn, okMsg) => {
    setBusy(true); setErr("");
    try { const r = await fn(); await load(); tip(r?.notice || okMsg); } catch (e) { setErr(errText(e)); } finally { setBusy(false); }
  };
  const create = (zone_id, objective, team, dup) => act(() => api("/discovery/missions", { method: "POST", body: { zone_id, objective, assigned_user_id: team || null, organization_id: mgr?.org_id || null, allow_duplicate: dup } }), "Discovery mission created");
  const transition = (id, action, assigned_user_id) => act(() => api(`/discovery/missions/${id}/transition`, { method: "POST", body: { action, assigned_user_id: assigned_user_id || null } }), `Mission ${action} done`);
  const submit = (m, o) => {
    const z = data.zones.find((x) => x.id === m.zone_id);
    const body = { kind: o.kind, observed_at: new Date().toISOString(), request_count: o.request_count || 0, outcome: o.outcome };
    if (o.kind === "collection" || o.kind === "request_origin") { [body.lat, body.lon] = centroid(z); }
    return act(() => api(`/discovery/missions/${m.id}/observations`, { method: "POST", body: { observations: [body] } }), "Field data synchronized");
  };

  const zone = data?.zones.find((z) => z.id === sel);
  const ranked = data ? data.ranking.map((id) => data.zones.find((z) => z.id === id)) : [];
  const s = data?.stats;
  return (
    <>
      <PageHead title="Humanitarian Discovery Map" tag="Information coverage, blind spots and exploration missions" act={<Btn onClick={load} disabled={busy}><Icon name="refresh" /> Refresh</Btn>} />
      <p className="tag" style={{ margin: "0 0 10px" }}><Icon name="info" /> Coverage shows what we <b>know</b>, not what is safe: no reports ≠ no needs, and a visit is not an assessment. Positions are shown at ~1 km precision.</p>
      {err && <Banner tone="err" icon="error">{err}</Banner>}
      {incidents === null ? <Skeleton /> : incidents.length === 0 ? <p className="tag">No incidents are available in your scope.</p> : (
        <>
          <div className="disc-bar">
            <label>Disaster scope
              <select className="select" value={incident} onChange={(e) => setIncident(e.target.value)} style={{ minHeight: 36 }}>{incidents.map((i) => <option key={i.id} value={i.id}>{i.title}</option>)}</select></label>
            {[["A", "A · Communication coverage"], ["B", "B · Field exploration"], ["C", "C · Humanitarian needs"]].map(([k, l]) => (
              <label key={k}><input type="checkbox" checked={layers[k]} onChange={(e) => setLayers({ ...layers, [k]: e.target.checked })} />{l}</label>
            ))}
            {data && <span className="tag">Updated {ago(data.generated_at)}; evidence older than {data.config.stale_hours} h counts as outdated.</span>}
          </div>
          {!data ? (!err && <Skeleton />) : (
            <>
              <div className="disc-stats">
                {[["Monitored zones", s.total_zones], ["Assessed", s.assessed_zones], ["Unknown", s.unknown_zones], ["Outdated (stale)", s.stale_zones], ["High-priority", s.high_priority_zones], ["Active missions", s.active_missions], ["Information coverage", `${s.coverage_pct}%`]].map(([l, v]) => <div className="disc-stat" key={l} title={l === "Information coverage" ? s.coverage_definition : undefined}><b>{v}</b><span>{l}</span></div>)}
              </div>
              <div className="disc-main">
                <div>
                  <div className="disc-map">{data.zones.length ? <ZoneMap zones={data.zones} layers={layers} selected={sel} onSelect={setSel} /> : <p className="tag" style={{ padding: 16 }}>No monitored zones are defined for this incident yet.</p>}</div>
                  <Legend layers={layers} />
                  <div className="disc-sub">Unexplored zones ranked by exploration priority</div>
                  <ul className="disc-rank">{ranked.map((z) => (
                    <li key={z.id}><button type="button" aria-current={sel === z.id} onClick={() => setSel(z.id)}>
                      <span className={`disc-pill ${z.priority.level}`}>{z.priority.level} {z.priority.score}</span> <b>{z.name}</b> · {STATUS[z.status].label} · {z.pending_requests} pending
                      <div className="tag">{z.priority.explanation}</div></button></li>
                  ))}</ul>
                </div>
                <aside aria-live="polite">
                  {zone ? <ZonePanel key={zone.id} z={zone} missions={zone.missions} canManage={canManage} canField={canField} busy={busy} teams={teams} onCreate={create} onAction={transition} onSubmit={submit} />
                    : <div className="disc-panel"><h2>Zone details</h2><p className="tag">Select a zone on the map or in the ranked list.</p>
                      <div className="disc-sub">Discovery missions</div>
                      {data.missions.length === 0 ? <p className="tag">None yet.</p> : <ul className="disc-rank">{data.missions.map((m) => <li key={m.id} style={{ padding: "6px 0", fontSize: 13 }}><b>{m.status.replace("_", " ")}</b> · {m.zone_name} · {m.assigned_to || "unassigned"}</li>)}</ul>}</div>}
                </aside>
              </div>
            </>
          )}
        </>
      )}
    </>
  );
}
