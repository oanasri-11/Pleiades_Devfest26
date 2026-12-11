import { useCallback, useEffect, useRef, useState } from "react";
import { api, page, ApiError, getSession, subscribe } from "./client.js";

// Live data for inventory table and dashboard screens.
const T = (m, k) => m[k] || k;
const AR = {
  cat: { rescue: "Rescue", medical: "Medical", water: "Water", blankets_supplies: "Blankets & Supplies", food: "Food", shelter: "Shelter", hygiene: "Hygiene", other: "Other" },
  pri: { routine: "Routine", urgent: "Urgent", critical: "Critical" },
  src: { offline_sos: "Offline SOS", field_staff: "Field Staff", community_reporter: "Community Reporter", partner_org: "Partner Organization" },
  ver: { reported: "Reported|info", verified: "Verified|ok", rejected: "Rejected|err" },
  ful: { open: "Open|info", partial: "Partial|warn", fulfilled: "Fulfilled|ok", cancelled: "Cancelled|mute" },
  mst: { open: "Open|info", reserved: "Reserved|info", assigned: "Assigned|info", in_progress: "In Progress|ok", completed: "Completed|mute", failed: "Failed|err", cancelled: "Cancelled|mute" },
  mty: { commodity: "Commodity", rescue: "Rescue", medical: "Medical", assessment: "Assessment", service: "Service" },
  sev: { low: "Low|mute", moderate: "Moderate|info", high: "High|warn", critical: "Critical|err" },
  ist: { active: "Active|ok", monitoring: "Monitoring|info", contained: "Contained|info", resolved: "Resolved|mute", archived: "Archived|mute" },
  oty: { ngo: "NGO", government: "Government Agency", community_group: "Community Group", medical: "Medical Facility", logistics: "Logistics Partner", international_agency: "International Agency", other: "Other" },
  over: { pending: "Pending|info", verified: "Verified|ok", suspended: "Suspended|warn", rejected: "Rejected|err" },
  mem: { invited: "Invited|info", active: "Active|ok", suspended: "Suspended|warn", revoked: "Revoked|mute" },
  evr: { reported: "Reported|warn", verified: "Verified|ok", rejected: "Rejected|err" },
  sos: { open: "Open|info", claimed: "Claimed|info", in_progress: "In Progress|warn", resolved: "Resolved|ok", closed_cancelled: "Closed|mute" },
  cft: { revision_collision: "Revision collision", issuer_sequence_collision: "Issuer sequence collision", post_closure_revision: "Post-closure revision", competing_local_claim: "Competing local claims", revoked_or_expired_key: "Revoked or expired key", unauthorized_action: "Unauthorized action" },
  crs: { open: "Open|warn", under_review: "Under review|info", retained: "Retained|info", linked: "Linked|info", confirmed: "Confirmed|ok", rejected: "Rejected|err", resolved: "Resolved|ok" },
  tst: { proposed: "Proposed|mute", accepted: "Accepted|info", reserved: "Reserved|info", dispatched: "Dispatched|info", received: "Received|ok", discrepancy: "Discrepancy|warn", cancelled: "Cancelled|mute" },
  mov: { receipt: "Receipt", reserve: "Reserve", release: "Release", dispatch: "Dispatch", issue: "Issue", confirm_delivery: "Confirm Delivery", adjustment: "Adjustment", return: "Return", transfer_out: "Transfer Out", transfer_in: "Transfer In", loss: "Loss" },
  asg: { offered: "Offered|warn", accepted: "Accepted|ok", declined: "Declined|mute", revoked: "Revoked|mute", completed: "Completed|ok" },
  dly: { reported: "Reported|warn", verified: "Verified|ok", rejected: "Rejected|err" },
  avl: { available: "Available|ok", deployed: "Deployed|mute", unavailable: "Unavailable|mute" },
  cps: { active: "Active|ok", temporarily_closed: "Temporarily Closed|warn", closed: "Closed|mute" },
  dvr: { origin: "Origin", relay: "Relay", gateway: "Gateway", rescue: "Rescue", gateway_and_rescue: "Gateway & Rescue" },
  qvs: { pending: "Pending|info", verified: "Verified|ok", rejected: "Rejected|err", expired: "Expired|mute", revoked: "Revoked|mute" },
  role: { owner: "Owner", admin: "Org Admin", coordinator: "Coordinator", operator: "Operator", assessor: "Field Assessor", reporter: "Field Reporter", volunteer: "Volunteer", responder: "Responder", member: "Member", viewer: "Read-Only Viewer" },
};
const FMT = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });
export const when = (iso) => (iso ? FMT.format(new Date(iso)) : "—");
export const day = (iso) => (iso ? DAY.format(new Date(iso)) : "—");
const num = (n) => (n === null || n === undefined ? "—" : String(n));
export const ARL = AR;
const ref = (id) => `${String(id).slice(0, 8)}|ltr`;
const yn = (b) => (b ? "Yes" : "No");

// Lookup tables (id -> label) cached per session.
let cache = null;
export const resetLookups = () => { cache = null; };
let lastToken = getSession()?.token;
subscribe(() => { const t = getSession()?.token; if (t !== lastToken) { lastToken = t; cache = null; } });
export async function lookups() {
  if (cache) return cache;
  const get = (p) => page(p, { limit: 100, quiet: true }).then((r) => r.items).catch(() => []);
  const [regions, items, orgs, users, locations, lots, incidents, missions] = await Promise.all([
    get("/regions"), get("/items"), get("/organizations"), get("/users"),
    get("/stock-locations"), get("/lots"), get("/incidents"), get("/missions"),
  ]);
  const by = (a, f = (x) => x.name) => Object.fromEntries(a.map((x) => [x.id, f(x)]));
  cache = {
    region: by(regions), item: by(items), org: by(orgs), user: by(users, (u) => u.full_name), loc: by(locations),
    incident: by(incidents, (i) => i.title), mission: by(missions, (m) => m.title),
    lot: by(lots, (l) => l.batch_code), lotItem: by(lots, (l) => l.item_id), lotExp: by(lots, (l) => l.expiry_date),
    raw: { regions, items, orgs, users, locations, lots, incidents, missions },
  };
  return cache;
}
export const who = (L, id) => (id && L.user[id]) || (id ? `Staff ${String(id).slice(0, 4)}|ltr` : "—");
export const nameOf = (L, kind, id) => (id && L[kind][id]) || "—";

export const LIVE_TABLES = {
  R01: { path: "/reports", to: "R03", row: (r) => [ref(r.id), T(AR.cat, r.reported_category), T(AR.pri, r.reported_urgency), T(AR.src, r.source_type), T(AR.ver, r.verification_status), when(r.observed_at)] },
  S02: { path: "/reports", to: "R03", row: (r) => [ref(r.id), T(AR.cat, r.reported_category), T(AR.pri, r.reported_urgency), T(AR.src, r.source_type), T(AR.ver, r.verification_status), when(r.recorded_at)] },
  S05: { path: "/needs", to: "S06", row: (n, L) => [(n.item_id && L.item[n.item_id]) || n.service_scope || T(AR.cat, n.category), T(AR.pri, n.priority), num(n.required_quantity), num(n.confirmed_quantity), num(n.allocated_quantity), T(AR.ful, n.fulfillment_status)] },
  S08: { path: "/stock", to: "S09", id: (b) => b.lot_id, row: (b, L) => [L.item[L.lotItem[b.lot_id]] || "—", `${L.lot[b.lot_id] || String(b.lot_id).slice(0, 8)}|ltr`, L.loc[b.location_id] || "—", num(b.on_hand), num(b.reserved), num(b.on_hand - b.reserved), L.lotExp[b.lot_id] ? day(L.lotExp[b.lot_id]) : "—"] },
  S10: { path: "/stock/movements", row: (m, L) => [T(AR.mov, m.movement_type), `${m.quantity > 0 ? "+" : ""}${m.quantity}`, `${L.lot[m.lot_id] || String(m.lot_id).slice(0, 8)}|ltr`, L.loc[m.location_id] || "—", m.reason, when(m.occurred_at)] },
  S11: { path: "/collection-points", to: "S27", row: (c, L) => [c.name, L.region[c.region_id] || "—", c.operating_hours || "—", num(c.max_capacity_units), T(AR.cps, c.status), c.is_verified ? "Verified|ok" : "Pending verification|mute"] },
  S15: { path: "/missions", to: "S17", row: (m) => [m.title, T(AR.mty, m.mission_type), T(AR.mst, m.status), when(m.deadline_at), "—"] },
  S18: { path: (p) => `/missions/${p.id}/candidates`, row: (c, L) => [who(L, c.user_id), T(AR.avl, c.availability_status), L.region[c.approx_region_id] || "—", num(c.verified_qualification_count), when(c.refreshed_at)] },
  S19: { path: "/deliveries", to: "S20", row: (d, L) => [L.mission[d.mission_id] || "—", `${d.handoff_reference}|ltr`, num(d.lines.reduce((n, l) => n + l.reported_quantity, 0)), who(L, d.reported_by_id), T(AR.dly, d.review_status)] },
  S21: { path: "/transfers", to: "S23", row: (t, L) => [`${L.org[t.origin_organization_id] || "—"} · ${L.loc[t.origin_location_id] || "—"}`, `${L.org[t.destination_organization_id] || "—"} · ${L.loc[t.destination_location_id] || "—"}`, num(t.lines?.length), T(AR.tst, t.status), when(t.updated_at)] },
  R04: { path: "/assessments", row: (a, L) => [L.region[a.region_id] || "—", a.coverage_area_label || "Unknown", a.population_denominator != null ? `${a.population_denominator} people` : "Unknown", a.period_start ? `${day(a.period_start)}` : "—", T(AR.ver, a.verification_status)] },
  R06: { path: "/beneficiaries", to: "R08", row: (b, L) => [b.beneficiary_type === "household" ? "Household" : "Individual", num(b.approximate_age), num(b.household_size), L.region[b.region_id] || "—", b.is_active ? "Active|ok" : "Inactive|mute"] },
  C02: { path: "/incidents", to: "S04", row: (i, L) => [i.title, L.region[i.region_id] || "—", T(AR.sev, i.severity), T(AR.ist, i.status), day(i.started_at)] },
  C03: { path: "/offline/sos-requests", to: "C04", row: (r, L) => [`${String(r.request_id).slice(0, 10)}|ltr`, L.region[r.region_id] || "—", T(AR.sos, r.lifecycle_status), when(r.last_event_at), "—"] },
  C05: { path: "/offline/sync-batches", to: "C06", row: (b) => [`${String(b.batch_id).slice(0, 10)}|ltr`, `${String(b.gateway_device_id).slice(0, 8)}|ltr`, num(b.item_count), num(b.accepted_count), num(b.duplicate_count), num(b.conflict_count), when(b.uploaded_at)] },
  C07: { path: "/offline/rescue-evidence", to: "C12", row: (e) => [`${String(e.sos_request_id).slice(0, 10)}|ltr`, e.evidence_type, e.evidence_note || "—", `${String(e.rescue_device_id).slice(0, 8)}|ltr`, T(AR.evr, e.review_status)] },
  C08: { path: "/conflicts", to: "C09", row: (c) => [T(AR.cft, c.conflict_type), `${String(c.sos_request_id).slice(0, 10)}|ltr`, T(AR.crs, c.resolution_status), when(c.detected_at)] },
  V02: { path: "/assignments", query: () => ({ user_id: getSession()?.user?.id }), to: "V03", row: (a, L) => [L.mission[a.mission_id] || `Mission ${String(a.mission_id).slice(0, 8)}|ltr`, a.role_in_mission || "—", "—", T(AR.asg, a.status)] },
  V05: { path: "/deliveries", row: (d, L) => [L.mission[d.mission_id] || `Mission ${String(d.mission_id).slice(0, 8)}|ltr`, `${d.handoff_reference}|ltr`, num(d.lines.reduce((n, l) => n + l.reported_quantity, 0)), d.review_status === "verified" ? num(d.lines.reduce((n, l) => n + (l.confirmed_quantity || 0), 0)) : "—", T(AR.dly, d.review_status)] },
  C11: { path: "/feedback", row: (f, L) => [L.incident[f.incident_id] || "—", L.mission[f.mission_id] || "—", f.delivery_id ? `${String(f.delivery_id).slice(0, 8)}|ltr` : "—", when(f.created_at)] },
  D01: { path: "/users", to: "D02", row: (u) => [u.full_name, `${u.email}|ltr`, u.is_active ? "Active|ok" : "Suspended|warn", u.is_verified ? "Verified|ok" : "Unverified|info", when(u.last_login_at)] },
  D03: { path: "/enrollment-invitations", row: (i, L) => [`${i.email}|ltr`, T(AR.role, i.approved_org_role), L.org[i.organization_id] || "—", when(i.expires_at), i.consumed_at ? "Consumed|mute" : new Date(i.expires_at) < new Date() ? "Expired|err" : "Active|ok"] },
  D05: { path: "/roles", row: (r) => [r.name, r.description || "—", "—"] },
  D06: { path: "/organizations", to: "D20", row: (o) => [o.name, T(AR.oty, o.organization_type), T(AR.over, o.verification_status), yn(o.is_active)] },
  D08: { path: "/memberships", to: "D19", row: (m, L) => [L.user[m.user_id] || "—", L.org[m.organization_id] || "—", L.region[m.region_id] || "—", T(AR.role, m.org_role), T(AR.mem, m.status)] },
  D09: { path: "/scope-grants", to: "D17", row: (g, L) => [L.user[g.subject_user_id] || "—", `${g.resource_type}|ltr`, `${g.permission}|ltr`, when(g.expires_at), g.revoked_at ? "Revoked|mute" : "Active|ok"] },
  D10: { path: "/devices", to: "D11", row: (d, L) => [`${d.device_identifier}|ltr`, T(AR.dvr, d.device_role), L.org[d.organization_id] || "—", when(d.last_seen_at), d.is_active ? "Active|ok" : "Inactive|mute"] },
  D14: { path: "/audit-events", row: (e, L) => [`${e.action}|ltr`, `${e.entity_domain}|ltr`, L.user[e.actor_user_id] || (e.actor_device_id ? "Device" : "—"), when(e.occurred_at)] },
  D15: { path: "/qualifications", to: "D21", row: (q, L) => [L.user[q.user_id] || "—", q.credential_title || "—", q.issuing_authority || "—", T(AR.qvs, q.verification_status)] },
};
LIVE_TABLES.P04 = {
  path: "/public/statistics",
  pub: true,
  row: (r, _L, i) => [r.region_name || `Region ${i + 1}`, num(r.verified_open), num(r.verified_partial), num(r.verified_fulfilled)],
};
export const isLive = (id) => id in LIVE_TABLES;
export const isPublicTable = (id) => !!LIVE_TABLES[id]?.pub;

export function useLiveRows(id, enabled, params = {}) {
  const def = LIVE_TABLES[id];
  const [st, setSt] = useState({ status: "loading", rows: [], ids: [], next: null, error: null, at: null });
  const gen = useRef(0);
  const key = JSON.stringify(params);
  const run = useCallback(async (cursor) => {
    const g = ++gen.current;
    setSt((s) => ({ ...s, status: cursor ? "more" : "loading", error: null }));
    try {
      const path = typeof def.path === "function" ? def.path(params) : def.path;
      const [L, p] = def.pub
        ? [null, { items: await api(path, { auth: false }), next_cursor: null }]
        : await Promise.all([lookups(), page(path, { cursor, ...(def.query ? def.query() : {}) })]);
      if (g !== gen.current) return;
      const items = Array.isArray(p) ? p : p.items;
      const rows = items.map((it, i) => def.row(it, L, i));
      const ids = items.map((it) => (def.id ? def.id(it) : it.id));
      setSt((s) => ({ status: "ok", rows: cursor ? [...s.rows, ...rows] : rows, ids: cursor ? [...s.ids, ...ids] : ids, next: p.next_cursor ?? null, error: null, at: new Date() }));
    } catch (e) {
      if (g !== gen.current) return;
      setSt((s) => ({ ...s, status: "error", error: e instanceof ApiError ? e : new ApiError(0, "ERROR", String(e)) }));
    }
  }, [def, key]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (enabled && def) run(); return () => { gen.current++; }; }, [enabled, def, run]);
  return { ...st, to: def?.to, reload: () => { resetLookups(); run(); }, more: () => st.next && run(st.next) };
}

const first = (path, q) => async () => (await page(path, { ...q, limit: 4 })).items;
export const LIVE_DASH = {
  S01: [
    { t: "Reports Awaiting Review", to: "S02", load: first("/reports", { verification_status: "reported" }), row: (r) => [`${T(AR.cat, r.reported_category)} · ${T(AR.pri, r.reported_urgency)}`, when(r.recorded_at), "info", "R03", `/reports/${r.id}`] },
    { t: "Deliveries Pending Confirmation", to: "S19", load: first("/deliveries", { review_status: "reported" }), row: (d, L) => [`${L.mission[d.mission_id] || "Mission"} · ${d.lines.reduce((n, l) => n + l.reported_quantity, 0)} units`, when(d.created_at), "warn", "S20", `/deliveries/${d.id}`] },
    { t: "Open Verified Needs", to: "S05", load: first("/needs", { fulfillment_status: "open", verification_status: "verified" }), row: (n, L) => [`${(n.item_id && L.item[n.item_id]) || n.service_scope || T(AR.cat, n.category)} · Remaining ${n.required_quantity == null ? "Unknown" : Math.max(0, n.required_quantity - n.confirmed_quantity)}`, "Open", "info", "S06", `/needs/${n.id}`] },
    { t: "Active Missions", to: "S15", load: first("/missions", { mission_status: "in_progress" }), row: (m) => [m.title, "In Progress", "ok", "S17", `/missions/${m.id}`] },
  ],
  C01: [
    { t: "Open SOS Requests", to: "C03", load: first("/offline/sos-requests", { lifecycle_status: "open" }), row: (r, L) => [`SOS ${String(r.request_id).slice(0, 8)} · ${L.region[r.region_id] || "—"}`, when(r.last_event_at), "info", "C04", `/sos/${r.id}`] },
    { t: "Open Conflicts", to: "C08", load: first("/conflicts", { resolution_status: "open" }), row: (c) => [T(AR.cft, c.conflict_type), when(c.detected_at), "err", "C09", `/conflicts/${c.id}`] },
    { t: "Unverified Needs", to: "S05", load: first("/needs", { verification_status: "reported" }), row: (n, L) => [`${(n.item_id && L.item[n.item_id]) || n.service_scope || T(AR.cat, n.category)} · ${L.region[n.region_id] || "—"}`, "—", "info", "S06", `/needs/${n.id}`] },
    { t: "Regions Without Assessments", to: "R04", load: async () => { const [r, a] = await Promise.all([page("/regions", { limit: 100 }), page("/assessments", { limit: 100 })]); const seen = new Set(a.items.map((x) => x.region_id)); return r.items.filter((x) => !seen.has(x.id)).slice(0, 4); }, row: (r) => [`${r.name} · Unknown`, "—", "mute", "R04", "/assessments"] },
  ],
};

export function useLiveDash(id, enabled) {
  const defs = LIVE_DASH[id];
  const [st, setSt] = useState({ status: "loading", blocks: [], at: null, error: null });
  const run = useCallback(async () => {
    setSt((s) => ({ ...s, status: s.blocks.length ? "ok" : "loading" }));
    try {
      const L = await lookups();
      const blocks = await Promise.all(defs.map(async (d) => {
        try { return { t: d.t, to: d.to, rows: (await d.load()).map((x) => d.row(x, L)) }; }
        catch (e) { return { t: d.t, to: d.to, rows: [], denied: e?.status === 403 || e?.status === 404, failed: true }; }
      }));
      setSt({ status: "ok", blocks, at: new Date(), error: null });
    } catch (error) { setSt((s) => ({ ...s, status: "error", error })); }
  }, [defs]);
  useEffect(() => { if (enabled && defs) run(); }, [enabled, defs, run]);
  return { ...st, reload: () => { resetLookups(); run(); } };
}
export const hasLiveDash = (id) => id in LIVE_DASH;

export { api };
