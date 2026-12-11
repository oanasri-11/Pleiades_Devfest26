import { useCallback, useEffect, useRef, useState } from "react";
import { api, page, ApiError, getSession, subscribe } from "./client.js";

// Live data for the inventory's table screens. Each entry maps a screen id to its list endpoint and turns one API item
// into a row of "text|tone" cells (see lib/links.js). Quantities stay in the API's canonical units.
const T = (m, k) => m[k] || k;
const AR = {
  cat: { rescue: "إنقاذ", medical: "طبي", water: "مياه", blankets_supplies: "بطانيات ومستلزمات", food: "غذاء", shelter: "مأوى", hygiene: "نظافة", other: "أخرى" },
  pri: { routine: "عادي", urgent: "عاجل", critical: "حرج" },
  src: { offline_sos: "نداء استغاثة", field_staff: "طاقم ميداني", community_reporter: "مراسل مجتمعي", partner_org: "منظمة شريكة" },
  ver: { reported: "مُبلَّغ عنه|info", verified: "موثّق|ok", rejected: "مرفوض|err" },
  ful: { open: "مفتوح|info", partial: "جزئي|warn", fulfilled: "مُلبّى|ok", cancelled: "ملغى|mute" },
  mst: { open: "مفتوحة|info", reserved: "محجوزة|info", assigned: "مُسندة|info", in_progress: "قيد التنفيذ|ok", completed: "مكتملة|mute", failed: "فشلت|err", cancelled: "ملغاة|mute" },
  mty: { commodity: "سلع", rescue: "إنقاذ", medical: "طبي", assessment: "تقييم", service: "خدمة" },
  sev: { low: "منخفضة|mute", moderate: "متوسطة|info", high: "عالية|warn", critical: "حرجة|err" },
  ist: { active: "نشطة|ok", monitoring: "قيد المتابعة|info", contained: "محتواة|info", resolved: "منتهية|mute", archived: "مؤرشفة|mute" },
  oty: { ngo: "منظمة غير حكومية", government: "جهة حكومية", community_group: "مجموعة مجتمعية", medical: "جهة طبية", logistics: "لوجستيات", international_agency: "وكالة دولية", other: "أخرى" },
  over: { pending: "قيد المراجعة|info", verified: "موثّقة|ok", suspended: "موقوفة|warn", rejected: "مرفوضة|err" },
  mem: { invited: "مدعو|info", active: "نشط|ok", suspended: "موقوف|warn", revoked: "ملغى|mute" },
  evr: { reported: "مُبلَّغ|warn", verified: "موثّق|ok", rejected: "مرفوض|err" },
  sos: { open: "مفتوح|info", claimed: "تم تولّيه|info", in_progress: "قيد التنفيذ|warn", resolved: "منتهٍ|ok", closed_cancelled: "أُغلق|mute" },
  cft: { revision_collision: "تصادم مراجعات", issuer_sequence_collision: "تصادم تسلسل", post_closure_revision: "مراجعة بعد الإغلاق", competing_local_claim: "ادعاءان محليان", revoked_or_expired_key: "مفتاح منتهٍ أو مسحوب", unauthorized_action: "إجراء غير مخوّل" },
  crs: { open: "مفتوح|warn", under_review: "قيد المراجعة|info", retained: "محتفَظ|info", linked: "مربوط|info", confirmed: "مؤكَّد|ok", rejected: "مرفوض|err", resolved: "محلول|ok" },
  tst: { proposed: "مقترح|mute", accepted: "مقبول|info", reserved: "محجوز|info", dispatched: "مُرسَل|info", received: "مُستلَم|ok", discrepancy: "فرق|warn", cancelled: "ملغى|mute" },
  mov: { receipt: "استلام", reserve: "حجز", release: "إفراج", dispatch: "صرف", adjustment: "تسوية", return: "إرجاع", transfer_out: "تحويل صادر", transfer_in: "تحويل وارد", loss: "فقد" },
  asg: { offered: "معروض|warn", accepted: "مقبول|ok", declined: "مرفوض|mute", revoked: "مسحوب|mute", completed: "مكتمل|ok" },
  dly: { reported: "مُبلَّغ|warn", verified: "مؤكَّد|ok", rejected: "مرفوض|err" },
  avl: { available: "متاح|ok", deployed: "منتشر|mute", unavailable: "غير متاح|mute" },
  cps: { active: "نشطة|ok", temporarily_closed: "مغلقة مؤقتاً|warn", closed: "مغلقة|mute" },
  dvr: { origin: "مصدر", relay: "ترحيل", gateway: "بوابة", rescue: "إنقاذ", gateway_and_rescue: "بوابة وإنقاذ" },
  qvs: { pending: "قيد التحقق|info", verified: "موثّقة|ok", rejected: "مرفوضة|err", expired: "منتهية|mute", revoked: "مسحوبة|mute" },
  role: { owner: "مالك", admin: "مدير", coordinator: "منسّق", operator: "مشغّل", assessor: "مقيّم", reporter: "مراسل", volunteer: "متطوع", responder: "مستجيب", member: "عضو", viewer: "مُطّلع" },
};
const FMT = new Intl.DateTimeFormat("ar-DZ-u-nu-latn", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const DAY = new Intl.DateTimeFormat("ar-DZ-u-nu-latn", { day: "numeric", month: "long", year: "numeric" });
export const when = (iso) => (iso ? FMT.format(new Date(iso)) : "—");
export const day = (iso) => (iso ? DAY.format(new Date(iso)) : "—");
const num = (n) => (n === null || n === undefined ? "—" : String(n));
export const ARL = AR;
const ref = (id) => `${String(id).slice(0, 8)}|ltr`;
const yn = (b) => (b ? "نعم" : "لا");

// Lookup tables (id → label) fetched once per session for the names the lists only reference by ID.
let cache = null;
export const resetLookups = () => { cache = null; };
// Names resolved under one account must never be shown to the next: drop them whenever the session changes.
let lastToken = getSession()?.token;
subscribe(() => { const t = getSession()?.token; if (t !== lastToken) { lastToken = t; cache = null; } });
export async function lookups() {
  if (cache) return cache;
  const get = (p) => page(p, { limit: 100 }).then((r) => r.items).catch(() => []);
  const [regions, items, orgs, users, locations, lots, incidents, missions] = await Promise.all([get("/regions"), get("/items"), get("/organizations"), get("/users"), get("/stock-locations"), get("/lots"), get("/incidents"), get("/missions")]);
  const by = (a, f = (x) => x.name) => Object.fromEntries(a.map((x) => [x.id, f(x)]));
  cache = {
    region: by(regions), item: by(items), org: by(orgs), user: by(users, (u) => u.full_name), loc: by(locations),
    incident: by(incidents, (i) => i.title), mission: by(missions, (m) => m.title),
    lot: by(lots, (l) => l.batch_code), lotItem: by(lots, (l) => l.item_id), lotExp: by(lots, (l) => l.expiry_date),
    raw: { regions, items, orgs, users, locations, lots, incidents, missions },
  };
  return cache;
}
export const who = (L, id) => (id && L.user[id]) || (id ? `متطوع ${String(id).slice(0, 4)}|ltr` : "—");
export const nameOf = (L, kind, id) => (id && L[kind][id]) || "—";

// path: list endpoint (string, or fn of the route params). row(item, L, i): cells in the screen's column order.
// to: the detail screen a row opens (live detail exists for it). id(item): the route parameter for that screen.
export const LIVE_TABLES = {
  R01: { path: "/reports", to: "R03", row: (r) => [ref(r.id), T(AR.cat, r.reported_category), T(AR.pri, r.reported_urgency), T(AR.src, r.source_type), T(AR.ver, r.verification_status), when(r.observed_at)] },
  S02: { path: "/reports", to: "R03", row: (r) => [ref(r.id), T(AR.cat, r.reported_category), T(AR.pri, r.reported_urgency), T(AR.src, r.source_type), T(AR.ver, r.verification_status), when(r.recorded_at)] },
  S05: { path: "/needs", to: "S06", row: (n, L) => [(n.item_id && L.item[n.item_id]) || n.service_scope || T(AR.cat, n.category), T(AR.pri, n.priority), num(n.required_quantity), num(n.confirmed_quantity), num(n.allocated_quantity), T(AR.ful, n.fulfillment_status)] },
  S08: { path: "/stock", to: "S09", id: (b) => b.lot_id, row: (b, L) => [L.item[L.lotItem[b.lot_id]] || "—", `${L.lot[b.lot_id] || String(b.lot_id).slice(0, 8)}|ltr`, L.loc[b.location_id] || "—", num(b.on_hand), num(b.reserved), num(b.on_hand - b.reserved), L.lotExp[b.lot_id] ? day(L.lotExp[b.lot_id]) : "—"] },
  S10: { path: "/stock/movements", row: (m, L) => [T(AR.mov, m.movement_type), `${m.quantity > 0 ? "+" : ""}${m.quantity}`, `${L.lot[m.lot_id] || String(m.lot_id).slice(0, 8)}|ltr`, L.loc[m.location_id] || "—", m.reason, when(m.occurred_at)] },
  S11: { path: "/collection-points", row: (c, L) => [c.name, L.region[c.region_id] || "—", c.operating_hours || "—", num(c.max_capacity_units), T(AR.cps, c.status), c.is_verified ? "موثّقة|ok" : "غير موثّقة|mute"] },
  S15: { path: "/missions", to: "S17", row: (m, L) => [m.title, T(AR.mty, m.mission_type), T(AR.mst, m.status), when(m.deadline_at), "—"] },
  S18: { path: (p) => `/missions/${p.id}/candidates`, row: (c, L) => [who(L, c.user_id), T(AR.avl, c.availability_status), L.region[c.approx_region_id] || "—", num(c.verified_qualification_count), when(c.refreshed_at)] },
  S19: { path: "/deliveries", to: "S20", row: (d, L) => [L.mission[d.mission_id] || "—", `${d.handoff_reference}|ltr`, num(d.lines.reduce((n, l) => n + l.reported_quantity, 0)), who(L, d.reported_by_id), T(AR.dly, d.review_status)] },
  S21: { path: "/transfers", to: "S23", row: (t, L) => [`${L.org[t.origin_organization_id] || "—"} · ${L.loc[t.origin_location_id] || "—"}`, `${L.org[t.destination_organization_id] || "—"} · ${L.loc[t.destination_location_id] || "—"}`, num(t.lines?.length), T(AR.tst, t.status), when(t.updated_at)] },
  R04: { path: "/assessments", row: (a, L) => [L.region[a.region_id] || "—", a.coverage_area_label || "غير معروف", a.population_denominator != null ? `${a.population_denominator} فرد` : "غير معروف", a.period_start ? `${day(a.period_start)}` : "—", T(AR.ver, a.verification_status)] },
  R06: { path: "/beneficiaries", to: "R08", row: (b, L) => [b.beneficiary_type === "household" ? "أسرة" : "فرد", num(b.approximate_age), num(b.household_size), L.region[b.region_id] || "—", b.is_active ? "نشط|ok" : "غير نشط|mute"] },
  C02: { path: "/incidents", to: "S04", row: (i, L) => [i.title, L.region[i.region_id] || "—", T(AR.sev, i.severity), T(AR.ist, i.status), day(i.started_at)] },
  C03: { path: "/offline/sos-requests", to: "C04", row: (r, L) => [`${String(r.request_id).slice(0, 10)}|ltr`, L.region[r.region_id] || "—", T(AR.sos, r.lifecycle_status), when(r.last_event_at), "—"] },
  C05: { path: "/offline/sync-batches", to: "C06", row: (b) => [`${String(b.batch_id).slice(0, 10)}|ltr`, `${String(b.gateway_device_id).slice(0, 8)}|ltr`, num(b.item_count), num(b.accepted_count), num(b.duplicate_count), num(b.conflict_count), when(b.uploaded_at)] },
  C07: { path: "/offline/rescue-evidence", to: "C12", row: (e) => [`${String(e.sos_request_id).slice(0, 10)}|ltr`, e.evidence_type, e.evidence_note || "—", `${String(e.rescue_device_id).slice(0, 8)}|ltr`, T(AR.evr, e.review_status)] },
  C08: { path: "/conflicts", to: "C09", row: (c) => [T(AR.cft, c.conflict_type), `${String(c.sos_request_id).slice(0, 10)}|ltr`, T(AR.crs, c.resolution_status), when(c.detected_at)] },
  V02: { path: "/assignments", query: () => ({ user_id: getSession()?.user?.id }), to: "V03", row: (a, L) => [L.mission[a.mission_id] || `بعثة ${String(a.mission_id).slice(0, 8)}|ltr`, a.role_in_mission || "—", "—", T(AR.asg, a.status)] },
  V05: { path: "/deliveries", row: (d, L) => [L.mission[d.mission_id] || `بعثة ${String(d.mission_id).slice(0, 8)}|ltr`, `${d.handoff_reference}|ltr`, num(d.lines.reduce((n, l) => n + l.reported_quantity, 0)), d.review_status === "verified" ? num(d.lines.reduce((n, l) => n + (l.confirmed_quantity || 0), 0)) : "—", T(AR.dly, d.review_status)] },
  C11: { path: "/feedback", row: (f, L) => [L.incident[f.incident_id] || "—", L.mission[f.mission_id] || "—", f.delivery_id ? `${String(f.delivery_id).slice(0, 8)}|ltr` : "—", when(f.created_at)] },
  D01: { path: "/users", to: "D02", row: (u) => [u.full_name, `${u.email}|ltr`, u.is_active ? "نشط|ok" : "موقوف|warn", u.is_verified ? "موثّق|ok" : "غير موثّق|info", when(u.last_login_at)] },
  D03: { path: "/enrollment-invitations", row: (i, L) => [`${i.email}|ltr`, T(AR.role, i.approved_org_role), L.org[i.organization_id] || "—", when(i.expires_at), i.consumed_at ? "مستهلكة|mute" : new Date(i.expires_at) < new Date() ? "منتهية|err" : "صالحة|ok"] },
  D05: { path: "/roles", row: (r) => [r.name, r.description || "—", "—"] },
  D06: { path: "/organizations", to: "D20", row: (o) => [o.name, T(AR.oty, o.organization_type), T(AR.over, o.verification_status), yn(o.is_active)] },
  D08: { path: "/memberships", to: "D19", row: (m, L) => [L.user[m.user_id] || "—", L.org[m.organization_id] || "—", L.region[m.region_id] || "—", T(AR.role, m.org_role), T(AR.mem, m.status)] },
  D09: { path: "/scope-grants", to: "D17", row: (g, L) => [L.user[g.subject_user_id] || "—", `${g.resource_type}|ltr`, `${g.permission}|ltr`, when(g.expires_at), g.revoked_at ? "مسحوب|mute" : "فعّال|ok"] },
  D10: { path: "/devices", to: "D11", row: (d, L) => [`${d.device_identifier}|ltr`, T(AR.dvr, d.device_role), L.org[d.organization_id] || "—", when(d.last_seen_at), d.is_active ? "فعّال|ok" : "غير فعّال|mute"] },
  D14: { path: "/audit-events", row: (e, L) => [`${e.action}|ltr`, `${e.entity_domain}|ltr`, L.user[e.actor_user_id] || (e.actor_device_id ? "جهاز" : "—"), when(e.occurred_at)] },
  D15: { path: "/qualifications", to: "D21", row: (q, L) => [L.user[q.user_id] || "—", q.credential_title || "—", q.issuing_authority || "—", T(AR.qvs, q.verification_status)] },
};
// Public aggregate: anonymous, a plain array (not a page). null counts are suppressed small values and show as "—".
LIVE_TABLES.P04 = { path: "/public/statistics", pub: true, row: (r, L, i) => [`منطقة ${i + 1}`, num(r.verified_open), num(r.verified_partial), num(r.verified_fulfilled)] };
export const isLive = (id) => id in LIVE_TABLES;
export const isPublicTable = (id) => !!LIVE_TABLES[id]?.pub;

// Loads one screen's rows, then more on demand. status: loading | ok | more | error. error carries the ApiError.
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

// Dashboards have no backend counters (no /operations route), so each block is the first few records of a short list.
// Row: [label, value, dot tone, fallback screen, real path]. Denominators and time ranges are stated in the page note.
const first = (path, q) => async () => (await page(path, { ...q, limit: 4 })).items;
export const LIVE_DASH = {
  S01: [
    { t: "بلاغات تنتظر المراجعة", to: "S02", load: first("/reports", { verification_status: "reported" }), row: (r) => [`${T(AR.cat, r.reported_category)} · ${T(AR.pri, r.reported_urgency)}`, when(r.recorded_at), "info", "R03", `/reports/${r.id}`] },
    { t: "تسليم ينتظر التأكيد", to: "S19", load: first("/deliveries", { review_status: "reported" }), row: (d, L) => [`${L.mission[d.mission_id] || "بعثة"} · ${d.lines.reduce((n, l) => n + l.reported_quantity, 0)} وحدة`, when(d.created_at), "warn", "S20", `/deliveries/${d.id}`] },
    { t: "احتياجات مفتوحة", to: "S05", load: first("/needs", { fulfillment_status: "open", verification_status: "verified" }), row: (n, L) => [`${(n.item_id && L.item[n.item_id]) || n.service_scope || T(AR.cat, n.category)} · المتبقي ${n.required_quantity == null ? "؟" : Math.max(0, n.required_quantity - n.confirmed_quantity)}`, "مفتوح", "info", "S06", `/needs/${n.id}`] },
    { t: "بعثات جارية", to: "S15", load: first("/missions", { mission_status: "in_progress" }), row: (m) => [m.title, "قيد التنفيذ", "ok", "S17", `/missions/${m.id}`] },
  ],
  C01: [
    { t: "نداءات مفتوحة", to: "C03", load: first("/offline/sos-requests", { lifecycle_status: "open" }), row: (r, L) => [`نداء ${String(r.request_id).slice(0, 8)} · ${L.region[r.region_id] || "—"}`, when(r.last_event_at), "info", "C04", `/sos/${r.id}`] },
    { t: "تعارضات", to: "C08", load: first("/conflicts", { resolution_status: "open" }), row: (c) => [T(AR.cft, c.conflict_type), when(c.detected_at), "err", "C09", `/conflicts/${c.id}`] },
    { t: "احتياجات غير موثّقة", to: "S05", load: first("/needs", { verification_status: "reported" }), row: (n, L) => [`${(n.item_id && L.item[n.item_id]) || n.service_scope || T(AR.cat, n.category)} · ${L.region[n.region_id] || "—"}`, "—", "info", "S06", `/needs/${n.id}`] },
    { t: "مناطق دون تقييم", to: "R04", load: async () => { const [r, a] = await Promise.all([page("/regions", { limit: 100 }), page("/assessments", { limit: 100 })]); const seen = new Set(a.items.map((x) => x.region_id)); return r.items.filter((x) => !seen.has(x.id)).slice(0, 4); }, row: (r) => [`${r.name} · غير معروف`, "—", "mute", "R04", "/assessments"] },
  ],
};

export function useLiveDash(id, enabled) {
  const defs = LIVE_DASH[id];
  const [st, setSt] = useState({ status: "loading", blocks: [], at: null, error: null });
  const run = useCallback(async () => {
    setSt((s) => ({ ...s, status: s.blocks.length ? "ok" : "loading" }));
    try {
      const L = await lookups();
      // One failing block (for example a list this role may not read) must not blank the others.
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
