import { useCallback, useEffect, useRef, useState } from "react";
import { api, page, ApiError } from "./client.js";
import { ARL as AR, lookups, resetLookups, when, day, who } from "./live.js";
import { DETAIL_OPS } from "./detail_ops.js";

// Live detail pages. Each builder fetches a record (and the lists that belong on its page) and returns the same
// {title, kv, secs, acts, note} shape the fixture pages use, so DetailPage renders either one.
// Acts: {l, k, roles?, path?} navigate; {l, k, dlg:{..., run}} open the confirmation dialog, whose run() calls the API.
// c: {L: lookups, reload, tip, nav}
const lab = (m, k) => (m[k] || k).split("|")[0];
const tone = (m, k) => m[k] || k;
const num = (n) => (n === null || n === undefined ? "—" : String(n));
const short = (id) => String(id).slice(0, 8);
const EVID = { signed_handoff_note: "مذكّرة تسليم موقّعة", recipient_attestation: "شهادة مستلم", receipt_number: "رقم إيصال" };
const KV = (rows) => rows.filter(Boolean);

export const DETAIL = {
  R03: async (id, c) => {
    const [r, links, restricted] = await Promise.all([
      api(`/reports/${id}`),
      page(`/reports/${id}/incident-links`, { limit: 20 }).catch(() => ({ items: [] })),
      api(`/reports/${id}/restricted`).catch(() => null),
    ]);
    const { L } = c;
    return {
      title: `تفاصيل البلاغ · ${short(r.id)}`,
      kv: KV([
        ["المرجع", `${short(r.id)}|ltr`], ["الحالة", tone(AR.ver, r.verification_status)], ["الفئة", lab(AR.cat, r.reported_category)],
        ["الاستعجال (كما أُبلِغ)", lab(AR.pri, r.reported_urgency)], ["الكمية المُبلَّغ بها", r.reported_quantity == null ? "غير معروفة" : String(r.reported_quantity)],
        ["المصدر", lab(AR.src, r.source_type)], ["الحادثة", L.incident[r.incident_id] || "—"], ["المنطقة", L.region[r.region_id] || "—"],
        ["وقت الملاحظة", when(r.observed_at)], ["وقت التسجيل", when(r.recorded_at)],
        r.review_reason && ["سبب القرار", r.review_reason],
      ]),
      secs: [
        { type: "table", t: "سجل الربط بالحوادث", cols: ["من", "إلى", "السبب", "الوقت"], rows: links.items.length ? links.items.map((l) => [L.incident[l.previous_incident_id] || "—", L.incident[l.new_incident_id] || "—", l.reason || "—", when(l.linked_at)]) : [["—", "—", "لا روابط", "—"]] },
        restricted
          ? { type: "table", t: "الموقع الدقيق والملاحظات (نموذج مقيّد)", cols: ["الموقع", "الملاحظات"], rows: [[restricted.location_text || "—", restricted.notes || "—"]] }
          : { type: "text", t: "الموقع الدقيق والملاحظات", b: "لا يتضمن دورك أو نطاقك الاطلاع على الحقول المقيّدة لهذا البلاغ." },
      ],
      acts: r.verification_status === "reported" ? [
        { l: "مراجعة البلاغ", k: "p", roles: ["aso", "crd"], dlg: {
          t: "قرار مراجعة البلاغ", b: "اختر القرار واكتب السبب. يُسجَّل القرار باسمك ولا يمكن لمُرسِل البلاغ مراجعته.", ok: "حفظ القرار", opts: ["توثيق", "رفض"], reason: 1, reasonRequired: 1,
          run: async ({ option, reason }) => { await api(`/reports/${id}/review`, { method: "POST", body: { expected_version: r.row_version, verification_status: option === "توثيق" ? "verified" : "rejected", review_reason: reason } }); c.tip("تم حفظ القرار"); c.reload(); },
        } },
        { l: "إنشاء احتياج", k: "s", roles: ["aso"], path: `/reports/${id}/need` },
      ] : [{ l: "إنشاء احتياج", k: "s", roles: ["aso"], path: `/reports/${id}/need` }],
    };
  },

  S04: async (id, c) => {
    const { L } = c;
    const [i, reports, needs, missions] = await Promise.all([
      api(`/incidents/${id}`),
      page("/reports", { incident_id: id, limit: 10 }).catch(() => ({ items: [] })),
      page("/needs", { incident_id: id, limit: 10 }).catch(() => ({ items: [] })),
      page("/missions", { incident_id: id, limit: 10 }).catch(() => ({ items: [] })),
    ]);
    return {
      title: i.title,
      kv: KV([["الحادثة", i.title], ["الشدّة", tone(AR.sev, i.severity)], ["الحالة", tone(AR.ist, i.status)], ["نوع الخطر", i.hazard_type || "—"], ["المنطقة", L.region[i.region_id] || "—"], ["بدأت", day(i.started_at)], i.resolved_at && ["انتهت", day(i.resolved_at)]]),
      secs: [
        { type: "table", t: "البلاغات المرتبطة", cols: ["المرجع", "الفئة", "الحالة"], rows: reports.items.length ? reports.items.map((r) => [`${short(r.id)}|ltr`, lab(AR.cat, r.reported_category), tone(AR.ver, r.verification_status)]) : [["—", "لا بلاغات", "—"]] },
        { type: "table", t: "الاحتياجات", cols: ["المادة", "المطلوب", "المؤكَّد", "الحالة"], rows: needs.items.length ? needs.items.map((n) => [(n.item_id && L.item[n.item_id]) || n.service_scope || lab(AR.cat, n.category), num(n.required_quantity), num(n.confirmed_quantity), tone(AR.ful, n.fulfillment_status)]) : [["—", "—", "—", "لا احتياجات"]] },
        { type: "table", t: "البعثات", cols: ["البعثة", "النوع", "الحالة"], rows: missions.items.length ? missions.items.map((m) => [m.title, lab(AR.mty, m.mission_type), tone(AR.mst, m.status)]) : [["—", "—", "لا بعثات"]] },
      ],
    };
  },

  S06: async (id, c) => {
    const { L } = c;
    const [n, revs] = await Promise.all([api(`/needs/${id}`), page(`/needs/${id}/revisions`, { limit: 20 }).catch(() => ({ items: [] }))]);
    const req = n.required_quantity;
    const remaining = req == null ? null : Math.max(0, req - n.confirmed_quantity);
    // Same formula the backend uses for public offers: remaining minus what is already allocated or pledged.
    const uncovered = remaining == null ? null : Math.max(0, remaining - n.allocated_quantity - n.pledged_quantity);
    const name = (n.item_id && L.item[n.item_id]) || n.service_scope || lab(AR.cat, n.category);
    return {
      title: `تفاصيل الاحتياج · ${name}`,
      kv: KV([["المادة / الخدمة", name], ["الأولوية", lab(AR.pri, n.priority)], ["التوثيق", tone(AR.ver, n.verification_status)], ["التلبية", tone(AR.ful, n.fulfillment_status)], ["الحادثة", L.incident[n.incident_id] || "—"], ["المنطقة", L.region[n.region_id] || "—"], n.reconciliation_hold && ["حجز مصالحة", "نشط|warn"]]),
      secs: [
        { type: "table", t: "الكميات (منفصلة، لا تُدمج)", cols: ["البند", "الكمية"], rows: [["المطلوب", num(req)], ["المؤكَّد بتسليم موثّق", num(n.confirmed_quantity)], ["المخصّص غير المُسلَّم", num(n.allocated_quantity)], ["التعهد المعلّق (غير المستلم)", num(n.pledged_quantity)], ["المتبقي فعلياً", num(remaining)], ["غير المغطّى (محسوب)", num(uncovered)]] },
        { type: "table", t: "سجل المراجعات", cols: ["#", "الكمية", "الأولوية", "المبرّر"], rows: revs.items.length ? revs.items.map((r) => [String(r.revision_number), num(r.target_quantity), lab(AR.pri, r.priority), r.rationale]) : [["—", "—", "—", "لا مراجعات"]] },
      ],
      note: "الاستلام لا يسدّ الاحتياج، والتسليم المؤكَّد وحده يسدّه. غير المغطّى يُحسب هنا بنفس معادلة الخلفية.",
      acts: [{ l: "إضافة مراجعة", k: "p", roles: ["aso", "crd"], path: `/needs/${id}/revise` }, { l: "بعثة جديدة", k: "s", roles: ["aso", "crd"], path: "/missions/new" }],
    };
  },

  S09: async (id, c) => {
    const { L } = c;
    const [l, mv] = await Promise.all([api(`/lots/${id}`), page("/stock/movements", { lot_id: id, limit: 10 }).catch(() => ({ items: [] }))]);
    const COND = { new: "جديد", good: "جيد", fair: "مقبول", damaged: "تالف", quarantined: "محجور", expired: "منتهٍ" };
    const ELIG = { eligible: "صالحة|ok", quarantined: "محجورة|warn", expired: "منتهية|err", depleted: "مستنفدة|mute" };
    return {
      title: `تفاصيل الدفعة · ${l.batch_code}`,
      kv: KV([["المادة", L.item[l.item_id] || "—"], ["الدفعة", `${l.batch_code}|ltr`], ["الحالة", COND[l.condition] || l.condition], ["الأهلية", tone(ELIG, l.eligibility_status)], ["الانتهاء", l.expiry_date ? day(l.expiry_date) : "—"], ["استُلمت", when(l.received_at)]]),
      secs: [{ type: "table", t: "آخر الحركات", cols: ["النوع", "الكمية", "السبب", "الوقت"], rows: mv.items.length ? mv.items.map((m) => [lab(AR.mov, m.movement_type), `${m.quantity > 0 ? "+" : ""}${m.quantity}`, m.reason, when(m.occurred_at)]) : [["—", "—", "لا حركات", "—"]] }],
      acts: [{ l: "تغيير الأهلية", k: "s", roles: ["aso"], dlg: {
        t: "تغيير أهلية الدفعة", b: "التحويل إلى محجور أو منتهٍ يستبعد الدفعة من أي حجز جديد.", ok: "تأكيد", opts: ["صالحة", "محجورة", "منتهية"],
        run: async ({ optionIndex }) => { await api(`/lots/${id}`, { method: "PATCH", body: { eligibility_status: ["eligible", "quarantined", "expired"][optionIndex] } }); c.tip("حُدّثت الدفعة"); c.reload(); },
      } }],
    };
  },

  S17: async (id, c) => {
    const { L } = c;
    const [m, allocs, asg] = await Promise.all([api(`/missions/${id}`), page(`/missions/${id}/allocations`, { limit: 50 }).catch(() => ({ items: [] })), page(`/missions/${id}/assignments`, { limit: 50 }).catch(() => ({ items: [] }))]);
    const needs = Object.fromEntries(await Promise.all([...new Set(allocs.items.map((a) => a.need_id))].map((nid) => api(`/needs/${nid}`).then((n) => [nid, n]).catch(() => [nid, null]))));
    const itemOf = (a) => { const n = needs[a.need_id]; return (n?.item_id && L.item[n.item_id]) || n?.service_scope || "—"; };
    const ALST = { reserved: "محجوز|warn", dispatched: "مُرسَل|info", partially_confirmed: "مؤكَّد جزئياً|info", confirmed: "مؤكَّد|ok", released: "مُفرَج|mute", cancelled: "ملغى|mute" };
    const open = !["completed", "failed", "cancelled"].includes(m.status);
    return {
      title: m.title,
      kv: KV([["النوع", lab(AR.mty, m.mission_type)], ["الحالة", tone(AR.mst, m.status)], ["الموعد النهائي", when(m.deadline_at)], ["الحادثة", L.incident[m.incident_id] || "—"], ["المنظمة", L.org[m.organization_id] || "—"], ["المنطقة", L.region[m.region_id] || "—"], m.emergency_service_scope && ["نطاق الخدمة", m.emergency_service_scope]]),
      secs: [
        { type: "table", t: "التخصيصات", cols: ["المادة", "محجوز", "مُرسَل", "مؤكَّد", "الحالة"], rows: allocs.items.length ? allocs.items.map((a) => [itemOf(a), String(a.reserved_quantity), String(a.dispatched_quantity), String(a.confirmed_quantity), tone(ALST, a.status)]) : [["لا تخصيصات بعد", "—", "—", "—", "—"]] },
        { type: "table", t: "الفريق", cols: ["المتطوع", "الدور", "الحالة"], rows: asg.items.length ? asg.items.map((a) => [who(L, a.user_id).split("|")[0], a.role_in_mission || "—", tone(AR.asg, a.status)]) : [["لا إسنادات بعد", "—", "—"]] },
        { type: "text", t: "المرشّحون", b: "المتطوعون المؤهلون والمتاحون يُعرضون بحداثة بياناتهم.", a: ["عرض المرشّحين", null, `/missions/${id}/candidates`] },
      ],
      acts: open ? [
        { l: "تخصيص مخزون", k: "p", roles: ["aso", "crd"], path: `/missions/${id}/allocate` },
        ...allocs.items.filter((a) => a.reserved_quantity > a.dispatched_quantity && ["reserved", "dispatched", "partially_confirmed"].includes(a.status)).map((a) => ({
          l: `إرسال · ${itemOf(a)}`, k: "s", roles: ["aso", "crd"], dlg: {
            t: "إرسال تخصيص", b: `الكمية المحجوزة غير المرسَلة ${a.reserved_quantity - a.dispatched_quantity}. تنتقل العهدة من المستودع إلى البعثة.`, ok: "تأكيد الإرسال", qty: 1, qtyDefault: a.reserved_quantity - a.dispatched_quantity, reason: 1, reasonRequired: 1,
            run: async ({ quantity, reason }) => { await api(`/allocations/${a.id}/dispatch`, { method: "POST", body: { expected_version: a.row_version, quantity, reason } }); c.tip("سُجّل الإرسال"); c.reload(); },
          },
        })),
        { l: "إجراء على البعثة", k: "s", roles: ["aso", "crd"], dlg: {
          t: "إجراء على البعثة", b: "اختر الإجراء واكتب السبب.", ok: "تأكيد", opts: ["بدء", "إكمال", "فشل", "إلغاء"], reason: 1,
          run: async ({ optionIndex, reason }) => { await api(`/missions/${id}/actions`, { method: "POST", body: { action: ["start", "complete", "fail", "cancel"][optionIndex], expected_version: m.row_version, reason: reason || null } }); c.tip("تم تحديث البعثة"); c.reload(); },
        } },
      ] : [],
    };
  },

  V03: async (id, c) => {
    const { L } = c;
    const a = await api(`/assignments/${id}`);
    const m = await api(`/missions/${a.mission_id}`).catch(() => null);
    const allocs = await page(`/missions/${a.mission_id}/allocations`, { limit: 50 }).catch(() => ({ items: [] }));
    const needs = Object.fromEntries(await Promise.all([...new Set(allocs.items.map((x) => x.need_id))].map((nid) => api(`/needs/${nid}`).then((n) => [nid, n]).catch(() => [nid, null]))));
    const itemOf = (x) => { const n = needs[x.need_id]; return (n?.item_id && L.item[n.item_id]) || n?.service_scope || "—"; };
    return {
      title: m?.title || `مهمة ${short(a.mission_id)}`,
      kv: KV([["البعثة", m?.title || "—"], ["الدور", a.role_in_mission || "—"], ["الموعد النهائي", m ? when(m.deadline_at) : "—"], ["الحالة", tone(AR.asg, a.status)], ["عُرضت", when(a.offered_at)], a.responded_at && ["ردّك", when(a.responded_at)]]),
      secs: [
        { type: "table", t: "الكميات المخصّصة للبعثة", cols: ["المادة", "مُرسَل", "مؤكَّد"], rows: allocs.items.length ? allocs.items.map((x) => [itemOf(x), String(x.dispatched_quantity), String(x.confirmed_quantity)]) : [["لا تخصيصات ظاهرة لك", "—", "—"]] },
        { type: "text", t: "متطلبات الإكمال", b: "تسليم الكمية عند نقطة التوزيع وتسجيل مرجع التسليم. الدليل البديل مقبول: مذكّرة تسليم موقّعة، دون صورة." },
      ],
      acts: a.status === "offered" ? [
        { l: "قبول المهمة", k: "p", dlg: { t: "قبول المهمة؟", b: "سيعيد الخادم التحقق من مؤهلاتك وتوفّرك عند القبول.", ok: "قبول", run: async () => { await api(`/assignments/${id}/respond`, { method: "POST", body: { expected_version: a.row_version, status: "accepted" } }); c.tip("تم قبول المهمة"); c.reload(); } } },
        { l: "رفض", k: "s", dlg: { t: "رفض المهمة", b: "يمكنك إضافة ملاحظة.", ok: "رفض", reason: 1, reasonLabel: "ملاحظة", run: async ({ reason }) => { await api(`/assignments/${id}/respond`, { method: "POST", body: { expected_version: a.row_version, status: "declined", notes: reason || null } }); c.tip("سُجّل رفضك"); c.reload(); } } },
      ] : a.status === "accepted" ? [{ l: "تقرير التسليم", k: "p", path: `/tasks/${id}/delivery` }] : [],
    };
  },

  S20: async (id, c) => {
    const { L } = c;
    const d = await api(`/deliveries/${id}`);
    const allocs = Object.fromEntries(await Promise.all(d.lines.map((l) => api(`/allocations/${l.allocation_id}`).then((a) => [l.allocation_id, a]).catch(() => [l.allocation_id, null]))));
    const needs = Object.fromEntries(await Promise.all([...new Set(Object.values(allocs).filter(Boolean).map((a) => a.need_id))].map((nid) => api(`/needs/${nid}`).then((n) => [nid, n]).catch(() => [nid, null]))));
    const itemOf = (aid) => { const n = needs[allocs[aid]?.need_id]; return (n?.item_id && L.item[n.item_id]) || n?.service_scope || `تخصيص ${short(aid)}`; };
    const pending = d.review_status === "reported";
    return {
      title: `مراجعة تسليم · ${d.handoff_reference}`,
      kv: KV([["البعثة", L.mission[d.mission_id] || "—"], ["المرجع", `${d.handoff_reference}|ltr`], ["المُبلِّغ", who(L, d.reported_by_id)], ["الحالة", tone(AR.dly, d.review_status)], ["الدليل", EVID[d.evidence_type] || d.evidence_type], d.evidence_ref && ["مرجع الدليل", `${d.evidence_ref}|ltr`], d.delivered_at && ["وقت التسليم", when(d.delivered_at)], d.review_reason && ["سبب القرار", d.review_reason]]),
      secs: [
        { type: "table", t: "السطور", cols: ["التخصيص", "مُرسَل", "مُبلَّغ", "مؤكَّد"], rows: d.lines.map((l) => [itemOf(l.allocation_id), num(allocs[l.allocation_id]?.dispatched_quantity), String(l.reported_quantity), l.confirmed_quantity == null ? "—" : String(l.confirmed_quantity)]) },
        { type: "text", t: d.review_status === "verified" ? "تم التأكيد" : d.review_status === "rejected" ? "رُفض التقرير" : "بانتظار تحقق مخوّل", b: d.review_status === "verified" ? "حُدّث الاحتياج والمخزون بالكمية المؤكَّدة فقط." : d.review_status === "rejected" ? "لم يتغيّر الاحتياج. التقرير يبقى مسجلاً." : "تم الإبلاغ عن التسليم، بانتظار التحقق. لا يتغيّر الاحتياج حتى يُؤكَّد." },
      ],
      acts: pending ? [
        { l: "تأكيد التسليم", k: "p", roles: ["aso", "crd"], dlg: {
          t: "تأكيد التسليم", b: "أدخل الكمية المؤكَّدة لكل سطر. لا تتجاوز المُبلَّغ ولا المُرسَل. لا يؤكّد التسليمَ من أبلغ عنه.", ok: "تأكيد", reason: 1, reasonRequired: 1,
          lines: d.lines.map((l) => ({ id: l.allocation_id, label: itemOf(l.allocation_id), max: Math.min(l.reported_quantity, allocs[l.allocation_id]?.dispatched_quantity ?? l.reported_quantity), value: l.reported_quantity })),
          run: async ({ lines, reason }) => { await api(`/deliveries/${id}/review`, { method: "POST", body: { expected_version: d.row_version, review_status: "verified", reason, lines: d.lines.map((l) => ({ allocation_id: l.allocation_id, quantity: lines[l.allocation_id] ?? 0 })) } }); c.tip("أُكِّد التسليم وحُدّث الاحتياج"); c.reload(); },
        } },
        { l: "رفض التقرير", k: "d", roles: ["aso", "crd"], dlg: {
          t: "رفض التقرير", b: "اكتب السبب. يبقى التقرير مسجلاً ولا يتغيّر الاحتياج.", ok: "رفض", danger: 1, reason: 1, reasonRequired: 1,
          run: async ({ reason }) => { await api(`/deliveries/${id}/review`, { method: "POST", body: { expected_version: d.row_version, review_status: "rejected", reason, lines: [] } }); c.tip("رُفض التقرير"); c.reload(); },
        } },
      ] : [],
    };
  },
};

Object.assign(DETAIL, DETAIL_OPS);
export const hasLiveDetail = (id) => id in DETAIL;

// status: loading | ok | error. Reload re-fetches the record and the lookups.
export function useLiveDetail(screenId, recordId, enabled, ctx) {
  const [st, setSt] = useState({ status: "loading", d: null, error: null });
  const gen = useRef(0);
  const ctxRef = useRef(ctx);
  ctxRef.current = ctx;
  const run = useCallback(async () => {
    const g = ++gen.current;
    setSt((s) => ({ ...s, status: s.d ? "ok" : "loading", error: null }));
    try {
      const L = await lookups();
      const d = await DETAIL[screenId](recordId, { ...ctxRef.current, L, reload: () => { resetLookups(); run(); } });
      if (g === gen.current) setSt({ status: "ok", d, error: null });
    } catch (e) {
      if (g === gen.current) setSt((s) => ({ ...s, status: "error", error: e instanceof ApiError ? e : new ApiError(0, "ERROR", String(e)) }));
    }
  }, [screenId, recordId]);
  useEffect(() => { if (enabled && DETAIL[screenId]) run(); return () => { gen.current++; }; }, [enabled, screenId, run]);
  return { ...st, reload: run };
}
