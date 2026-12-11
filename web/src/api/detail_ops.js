import { api, page } from "./client.js";
import { ARL as AR, when, day } from "./live.js";

// Live detail builders for coordinator, administrator and transfer screens. Same shape and conventions as detail.js.
// Status authority: a transport receipt, a platform receipt, a local rescue claim and a signed closure are shown as
// different things. Nothing here marks a request resolved; only the platform's signed decision does.
const lab = (m, k) => (m[k] || k).split("|")[0];
const tone = (m, k) => m[k] || k;
const num = (n) => (n === null || n === undefined ? "—" : String(n));
const short = (id) => String(id).slice(0, 8);
const KV = (rows) => rows.filter(Boolean);
const items = (p) => (Array.isArray(p) ? p : p?.items ?? []);

const EVT = { SOS: "نداء استغاثة", ACK: "إقرار", STATUS: "حالة", CANCEL: "سحب", REVISION: "تعديل" };
const DISP = { accepted: "مقبول|ok", duplicate: "مكرّر|mute", conflict: "تعارض|err", rejected: "مرفوض|warn" };
const SIGN = { pending: "بانتظار التوقيع|warn", signed: "موقّع|ok", failed: "فشل التوقيع|err" };
const ASSET = { signed_field_report: "تقرير ميداني موقّع", recipient_attestation: "شهادة مستلم", receipt_number: "رقم إيصال" };
const RES_AR = { under_review: "قيد المراجعة", retained: "الاحتفاظ بالطرفين", linked: "ربط", confirmed: "تأكيد", rejected: "رفض", resolved: "حلّ" };
const RES_KEYS = Object.keys(RES_AR);
const TST = AR.tst;

const ctxDone = (c, msg) => { c.tip(msg); c.reload(); };

export const DETAIL_OPS = {
  C04: async (id, c) => {
    const { L } = c;
    const [s, ev, si, conf, evd] = await Promise.all([
      api(`/offline/sos-requests/${id}`),
      page(`/offline/sos-requests/${id}/events`, { limit: 50 }).catch(() => ({ items: [] })),
      page(`/offline/sos-requests/${id}/status-intents`, { limit: 50 }).catch(() => ({ items: [] })),
      page("/conflicts", { sos_request_id: id, limit: 20 }).catch(() => ({ items: [] })),
      page("/offline/rescue-evidence", { sos_request_id: id, limit: 20 }).catch(() => ({ items: [] })),
    ]);
    const outcomes = s.incident_id ? await page(`/incidents/${s.incident_id}/outcomes`, { limit: 20 }).catch(() => ({ items: [] })) : { items: [] };
    const mine = outcomes.items.filter((o) => o.sos_request_id === id);
    return {
      title: `تفاصيل النداء · ${String(s.request_id).slice(0, 10)}`,
      kv: KV([["المعرّف", `${String(s.request_id).slice(0, 12)}|ltr`], ["الدورة", tone(AR.sos, s.lifecycle_status)], ["المنطقة", L.region[s.region_id] || "—"], ["الحادثة", L.incident[s.incident_id] || "—"], ["أول إصدار", when(s.first_originated_at)], ["آخر حدث", when(s.last_event_at)], ["آخر مراجعة مطبّقة", String(s.latest_applied_revision)], s.closure_watermark != null && ["علامة الإغلاق الموقّع", String(s.closure_watermark)]]),
      secs: [
        { type: "table", t: "الأحداث المستلمة بمصدرها", cols: ["النوع", "المراجعة", "صدر", "استلمته المنصة", "المعالجة"], rows: ev.items.length ? ev.items.map((e) => [EVT[e.kind] || e.kind, String(e.revision), when(e.issued_at), when(e.received_at), tone(DISP, e.disposition)]) : [["—", "—", "—", "—", "لا أحداث"]] },
        { type: "table", t: "الحالات الصادرة من المنصة", cols: ["الموضع", "رمز الحالة", "التوقيع"], rows: si.items.length ? si.items.map((i) => [String(i.stream_position), String(i.status_code), tone(SIGN, i.signing_status)]) : [["—", "لا حالات صادرة بعد", "—"]] },
        { type: "table", t: "التعارضات", cols: ["النوع", "الحالة", "اكتُشف"], rows: conf.items.length ? conf.items.map((x) => [lab(AR.cft, x.conflict_type), tone(AR.crs, x.resolution_status), when(x.detected_at)]) : [["—", "لا تعارضات", "—"]] },
        { type: "table", t: "أدلة الإنقاذ المحلية (مؤقتة)", cols: ["النوع", "الملاحظة", "الحالة"], rows: evd.items.length ? evd.items.map((x) => [x.evidence_type, x.evidence_note || "—", tone(AR.evr, x.review_status)]) : [["—", "لا أدلة", "—"]] },
        { type: "table", t: "نتائج الخدمة", cols: ["الدليل", "المراجعة", "الوقت"], rows: mine.length ? mine.map((o) => [ASSET[o.evidence_type] || o.evidence_type, tone(AR.evr, o.review_status), when(o.confirmed_at)]) : [["—", "لا نتائج بعد", "—"]] },
        { type: "text", t: "سلطة الحالة", b: "إيصال النقل أو ادعاء فريق إنقاذ محلي دليلان فقط. الإغلاق يتم بقرار موقّع من المنصة بعد مراجعة مخوّلة." },
      ],
      acts: [
        { l: "مراجعة الأدلة", k: "p", roles: ["crd", "aso"], path: "/rescue-evidence" },
        { l: "تأكيد نتيجة الخدمة", k: "s", roles: ["crd", "aso"], path: `/outcomes/new?sos=${id}` },
        ...mine.filter((o) => o.review_status === "reported").map((o) => ({
          l: `مراجعة نتيجة ${ASSET[o.evidence_type] || ""}`, k: "s", roles: ["crd"], dlg: {
            t: "مراجعة نتيجة الخدمة", b: "لا يراجع النتيجةَ من سجّلها. الاعتماد هو ما يُغلق الطلب بتوقيع المنصة.", ok: "حفظ", opts: ["اعتماد", "رفض"], reason: 1,
            run: async ({ optionIndex, reason }) => { await api(`/service-outcomes/${o.id}/review`, { method: "POST", body: { review_status: optionIndex === 0 ? "verified" : "rejected", reason: reason || null } }); ctxDone(c, "سُجّلت المراجعة"); },
          },
        })),
      ],
    };
  },

  C06: async (id) => {
    const b = await api(`/offline/sync-batches/${id}`);
    return {
      title: `تفاصيل دفعة · ${String(b.batch_id).slice(0, 10)}`,
      kv: KV([["الدفعة", `${String(b.batch_id).slice(0, 12)}|ltr`], ["البوابة", `${short(b.gateway_device_id)}|ltr`], ["رُفعت", when(b.uploaded_at)], ["العناصر", String(b.item_count)], ["مقبول", String(b.accepted_count)], ["مكرر", String(b.duplicate_count)], ["تعارض", String(b.conflict_count)], ["مرفوض", String(b.rejected_count)]]),
      secs: [{ type: "table", t: "نتائج العناصر", cols: ["#", "المعرّف", "المعالجة", "رمز الرفض"], rows: (b.items || []).length ? b.items.map((i) => [String(i.item_index), i.message_event_id ? `${String(i.message_event_id).slice(0, 8)}|ltr` : "—", tone(DISP, i.disposition), i.rejection_code ? `${i.rejection_code}|ltr` : "—"]) : [["—", "—", "لا عناصر", "—"]] }],
    };
  },

  C09: async (id, c) => {
    const x = await api(`/conflicts/${id}`);
    const open = ["open", "under_review"].includes(x.resolution_status);
    return {
      title: `قرار تعارض · ${lab(AR.cft, x.conflict_type)}`,
      kv: KV([["النوع", lab(AR.cft, x.conflict_type)], ["الحالة", tone(AR.crs, x.resolution_status)], ["النداء", `${String(x.sos_request_id).slice(0, 12)}|ltr`], ["اكتُشف", when(x.detected_at)], x.resolved_at && ["حُسم", when(x.resolved_at)], x.resolution_notes && ["ملاحظات القرار", x.resolution_notes]]),
      secs: [{ type: "text", t: "لا يُحذف أي طرف", b: "يبقى كل ادعاء كدليل. المسؤولية تُسنَد بقرار المراجع فقط، وتبقى الأحداث الأصلية بمصدرها وتوقيتها." }],
      acts: open ? [{ l: "تسجيل القرار", k: "p", roles: ["crd", "aso"], dlg: {
        t: "قرار التعارض", b: "اختر القرار واكتب ملاحظاته. الملاحظات مطلوبة.", ok: "حفظ القرار", opts: RES_KEYS.map((k) => RES_AR[k]), reason: 1, reasonRequired: 1, reasonLabel: "ملاحظات القرار",
        run: async ({ optionIndex, reason }) => { await api(`/conflicts/${id}/decisions`, { method: "POST", body: { resolution_status: RES_KEYS[optionIndex], resolution_notes: reason } }); ctxDone(c, "سُجّل القرار"); },
      } }] : [],
    };
  },

  // The API has no GET for one evidence record, so it is found in the list (filtered, small pages).
  C12: async (id, c) => {
    let found = null, cursor;
    for (let n = 0; n < 5 && !found; n++) { const p = await page("/offline/rescue-evidence", { limit: 100, cursor }); found = p.items.find((e) => e.id === id); cursor = p.next_cursor; if (!cursor) break; }
    if (!found) throw Object.assign(new Error("nf"), { status: 404 });
    const e = found;
    return {
      title: "دليل إنقاذ محلي",
      kv: KV([["النداء", `${String(e.sos_request_id).slice(0, 12)}|ltr`], ["النوع", e.evidence_type], ["الملاحظة", e.evidence_note || "—"], ["الجهاز", `${short(e.rescue_device_id)}|ltr`], ["الحالة", tone(AR.evr, e.review_status)], ["سُجّل", when(e.created_at)], e.reviewed_at && ["روجع", when(e.reviewed_at)]]),
      secs: [{ type: "text", t: "دليل مؤقت", b: "الدليل المحلي لا يغلق النداء ولا يغيّر المخزون. التوثيق يعني أن المراجع قبله كدليل فقط." }],
      acts: e.review_status === "reported" ? [{ l: "مراجعة الدليل", k: "p", roles: ["crd", "aso"], dlg: {
        t: "مراجعة دليل الإنقاذ", b: "الدليل المحلي مؤقت. التوثيق لا يُغلق النداء ولا يغيّر المخزون.", ok: "حفظ", opts: ["توثيق", "رفض"],
        run: async ({ optionIndex }) => { await api(`/offline/rescue-evidence/${id}/review`, { method: "POST", body: { review_status: optionIndex === 0 ? "verified" : "rejected" } }); ctxDone(c, "سُجّلت المراجعة"); },
      } }] : [],
    };
  },

  D02: async (id, c) => {
    const { L } = c;
    const [u, ms, roles] = await Promise.all([api(`/users/${id}`), page("/memberships", { user_id: id, limit: 50 }).catch(() => ({ items: [] })), api(`/users/${id}/roles`).catch(() => [])]);
    return {
      title: u.full_name,
      kv: KV([["الاسم", u.full_name], ["البريد", `${u.email}|ltr`], ["الحالة", u.is_active ? "نشط|ok" : "موقوف|warn"], ["التوثيق", u.is_verified ? "موثّق|ok" : "غير موثّق|info"], ["آخر دخول", when(u.last_login_at)], ["أدوار عامة", items(roles).map((r) => r.role?.name).filter(Boolean).join("، ") || "—"]]),
      secs: [{ type: "table", t: "العضويات", cols: ["المنظمة", "المنطقة", "الدور", "الحالة"], rows: ms.items.length ? ms.items.map((m) => [L.org[m.organization_id] || "—", L.region[m.region_id] || "—", lab(AR.role, m.org_role), tone(AR.mem, m.status)]) : [["—", "—", "لا عضويات", "—"]] }],
      acts: [{ l: u.is_active ? "إيقاف الحساب" : "تفعيل الحساب", k: u.is_active ? "d" : "p", roles: ["adm"], dlg: {
        t: u.is_active ? "إيقاف الحساب؟" : "تفعيل الحساب؟", b: u.is_active ? "يُنهي الخادم جلسات المستخدم الحالية. يمكن إعادة التفعيل لاحقاً." : "يستطيع المستخدم الدخول مجدداً.", ok: u.is_active ? "إيقاف" : "تفعيل", danger: u.is_active ? 1 : 0, cancel: u.is_active ? "إبقاء" : "إلغاء",
        run: async () => { await api(`/users/${id}`, { method: "PATCH", body: { expected_version: u.row_version, is_active: !u.is_active } }); ctxDone(c, "حُدّث الحساب"); },
      } }],
    };
  },

  D11: async (id, c) => {
    const { L } = c;
    const [d, cr] = await Promise.all([api(`/devices/${id}`), page(`/devices/${id}/credentials`, { limit: 20 }).catch(() => ({ items: [] }))]);
    return {
      title: `الجهاز ${d.device_identifier}`,
      kv: KV([["المعرّف", `${d.device_identifier}|ltr`], ["الدور", lab(AR.dvr, d.device_role)], ["المنظمة", L.org[d.organization_id] || "—"], ["المنطقة", L.region[d.region_id] || "—"], ["الحالة", d.is_active ? "فعّال|ok" : "غير فعّال|mute"], ["آخر ظهور", when(d.last_seen_at)]]),
      secs: [{ type: "table", t: "الاعتمادات (المفاتيح العامة فقط)", cols: ["الغرض", "الخوارزمية", "صالح من", "صالح حتى", "الحالة"], rows: cr.items.length ? cr.items.map((k) => [k.purpose === "signing" ? "توقيع" : "تشفير", k.algorithm, day(k.valid_from), day(k.valid_until), k.is_revoked ? "مسحوب|err" : "فعّال|ok"]) : [["—", "—", "—", "—", "لا اعتمادات"]] }],
      acts: [
        { l: "اعتماد جديد", k: "p", roles: ["adm"], path: `/admin/devices/${id}/credentials/new` },
        ...cr.items.filter((k) => !k.is_revoked).map((k) => ({ l: `سحب اعتماد ${k.purpose === "signing" ? "التوقيع" : "التشفير"}`, k: "d", roles: ["adm"], dlg: {
          t: "سحب الاعتماد؟", b: "لن تُقبل الرسائل الموقّعة بهذا المفتاح بعد السحب. لا يمكن التراجع.", ok: "سحب", danger: 1, reason: 1, reasonRequired: 1,
          run: async ({ reason }) => { await api(`/device-credentials/${k.id}/revoke`, { method: "POST", body: { is_revoked: true, revocation_reason: reason } }); ctxDone(c, "سُحب الاعتماد"); },
        } })),
      ],
    };
  },

  D17: async (id, c) => {
    const { L } = c;
    const g = await api(`/scope-grants/${id}`);
    return {
      title: "نطاق وصول",
      kv: KV([["المستخدم", L.user[g.subject_user_id] || `${short(g.subject_user_id)}|ltr`], ["المورد", `${g.resource_type}|ltr`], ["المعرّف", `${short(g.resource_id)}|ltr`], ["الصلاحية", `${g.permission}|ltr`], ["ينتهي", g.expires_at ? when(g.expires_at) : "لا ينتهي"], ["الحالة", g.revoked_at ? "مسحوب|mute" : "فعّال|ok"], g.revoked_at && ["سُحب", when(g.revoked_at)]]),
      secs: [{ type: "text", t: "ماذا يعني", b: "يمنح هذا النطاق المستخدم وصولاً محدوداً إلى مورد واحد. السحب فوري ويبقى سجله في التدقيق." }],
      acts: g.revoked_at ? [] : [{ l: "سحب النطاق", k: "d", roles: ["adm"], dlg: { t: "سحب نطاق الوصول؟", b: "يفقد المستخدم هذا الوصول فوراً.", ok: "سحب", danger: 1, run: async () => { await api(`/scope-grants/${id}/revoke`, { method: "POST" }); ctxDone(c, "سُحب النطاق"); } } }],
    };
  },

  D19: async (id, c) => {
    const { L } = c;
    const m = await api(`/memberships/${id}`);
    const ROLE_K = Object.keys(AR.role); const ST_K = ["active", "suspended", "revoked"];
    return {
      title: "عضوية",
      kv: KV([["المستخدم", L.user[m.user_id] || `${short(m.user_id)}|ltr`], ["المنظمة", L.org[m.organization_id] || "—"], ["المنطقة", L.region[m.region_id] || "—"], ["الدور", lab(AR.role, m.org_role)], ["الحالة", tone(AR.mem, m.status)], ["انضمّ", when(m.joined_at)]]),
      secs: [{ type: "text", t: "ملاحظة", b: "تغيير الدور أو الحالة يسري في الطلب التالي للمستخدم. الإيقاف والسحب مسجّلان في التدقيق." }],
      acts: [
        { l: "تغيير الحالة", k: "p", roles: ["adm", "aso"], dlg: { t: "تغيير حالة العضوية", b: "اختر الحالة الجديدة.", ok: "حفظ", opts: ["نشطة", "موقوفة", "ملغاة"], run: async ({ optionIndex }) => { await api(`/memberships/${id}`, { method: "PATCH", body: { status: ST_K[optionIndex] } }); ctxDone(c, "حُدّثت العضوية"); } } },
        { l: "تغيير الدور", k: "s", roles: ["adm", "aso"], dlg: { t: "تغيير الدور", b: "اختر الدور الجديد في المنظمة.", ok: "حفظ", opts: ROLE_K.map((k) => AR.role[k]), run: async ({ optionIndex }) => { await api(`/memberships/${id}`, { method: "PATCH", body: { org_role: ROLE_K[optionIndex] } }); ctxDone(c, "حُدّثت العضوية"); } } },
      ],
    };
  },

  D20: async (id, c) => {
    const { L } = c;
    const o = await api(`/organizations/${id}`);
    const V_K = ["verified", "suspended", "rejected", "pending"];
    return {
      title: o.name,
      kv: KV([["الاسم", o.name], ["المعرّف", `${o.slug}|ltr`], ["النوع", lab(AR.oty, o.organization_type)], ["التوثيق", tone(AR.over, o.verification_status)], ["نشطة", o.is_active ? "نعم" : "لا"], ["المنطقة الأساسية", L.region[o.primary_region_id] || "—"], o.contact_email && ["البريد", `${o.contact_email}|ltr`], o.verified_at && ["وُثّقت", when(o.verified_at)]]),
      secs: [{ type: "text", t: "أثر التوثيق", b: "المنظمة غير الموثّقة لا تظهر نقاط جمعها للجمهور. الإيقاف لا يحذف سجلاتها." }],
      acts: [
        { l: "تغيير حالة التوثيق", k: "p", roles: ["adm"], dlg: { t: "حالة توثيق المنظمة", b: "اختر الحالة. يُسجَّل القرار باسمك.", ok: "حفظ", opts: ["موثّقة", "موقوفة", "مرفوضة", "قيد المراجعة"], run: async ({ optionIndex }) => { await api(`/organizations/${id}`, { method: "PATCH", body: { expected_version: o.row_version, verification_status: V_K[optionIndex] } }); ctxDone(c, "حُدّثت المنظمة"); } } },
        { l: o.is_active ? "إيقاف النشاط" : "تفعيل", k: o.is_active ? "d" : "s", roles: ["adm"], dlg: { t: o.is_active ? "إيقاف المنظمة؟" : "تفعيل المنظمة؟", b: "يؤثر على عضوياتها ونقاط جمعها.", ok: "تأكيد", danger: o.is_active ? 1 : 0, run: async () => { await api(`/organizations/${id}`, { method: "PATCH", body: { expected_version: o.row_version, is_active: !o.is_active } }); ctxDone(c, "حُدّثت المنظمة"); } } },
      ],
    };
  },

  D21: async (id, c) => {
    const { L } = c;
    const q = await api(`/qualifications/${id}`);
    const K = ["verified", "rejected", "revoked"];
    return {
      title: q.credential_title || "مؤهل",
      kv: KV([["المتطوع", L.user[q.user_id] || `متطوع ${String(q.user_id).slice(0, 4)}|ltr`], ["المؤهل", q.credential_title || "—"], ["الجهة", q.issuing_authority || "—"], ["الحالة", tone(AR.qvs, q.verification_status)], ["صالح من", q.valid_from ? day(q.valid_from) : "—"], ["صالح حتى", q.valid_until ? day(q.valid_until) : "—"], q.verified_at && ["وُثّق", when(q.verified_at)]]),
      secs: [{ type: "text", t: "من يوثّق", b: "لا يوثّق المتطوع مؤهلاته بنفسه. التوثيق لمخوّل، وهو شرط لظهوره في قائمة المرشّحين." }],
      acts: [{ l: "تغيير حالة التوثيق", k: "p", roles: ["adm", "aso", "crd"], dlg: { t: "توثيق المؤهل", b: "اختر القرار.", ok: "حفظ", opts: ["توثيق", "رفض", "سحب"], run: async ({ optionIndex }) => { await api(`/qualifications/${id}`, { method: "PATCH", body: { verification_status: K[optionIndex] } }); ctxDone(c, "حُدّث المؤهل"); } } }],
    };
  },

  S23: async (id, c) => {
    const { L } = c;
    const t = await api(`/transfers/${id}`);
    const pend = ["proposed", "accepted", "reserved", "dispatched"].includes(t.status);
    const act = (action, side) => async ({ reason, lines }) => { await api(`/transfers/${id}/actions`, { method: "POST", body: { action, expected_version: t.row_version, side, reason: reason || null, ...(lines && Object.keys(lines).length ? { lines: t.lines.map((l) => ({ line_id: l.id, quantity: lines[l.id] ?? 0 })) } : {}) } }); ctxDone(c, "تم تنفيذ الإجراء"); };
    const NEXT = { accepted: ["حجز", "reserve"], reserved: ["إرسال", "dispatch"], dispatched: ["تسجيل الاستلام", "receive"] };
    const acc = (side, label) => ({ l: `قبول ${label}`, k: "p", roles: ["aso", "crd"], dlg: { t: `قبول ${label}`, b: "كل طرف يقبل بنفسه. لا يتقدّم التحويل إلى الحجز قبل قبول الطرفين.", ok: "قبول", run: act("accept", side) } });
    return {
      title: `تحويل · ${short(t.id)}`,
      kv: KV([["الحالة", tone(TST, t.status)], ["من", `${L.org[t.origin_organization_id] || "—"} · ${L.loc[t.origin_location_id] || "—"}`], ["إلى", `${L.org[t.destination_organization_id] || "—"} · ${L.loc[t.destination_location_id] || "—"}`], ["قبول المصدر", t.origin_accepted_at ? `${when(t.origin_accepted_at)}|ok` : "لم يقبل بعد|warn"], ["قبول الوجهة", t.destination_accepted_at ? `${when(t.destination_accepted_at)}|ok` : "لم تقبل بعد|warn"], t.reason && ["السبب", t.reason], t.dispatched_at && ["أُرسل", when(t.dispatched_at)], t.received_at && ["استُلم", when(t.received_at)]]),
      secs: [{ type: "table", t: "البنود", cols: ["الدفعة", "المطلوب", "المحجوز", "المُرسَل", "المستلم", "الفرق"], rows: t.lines.map((l) => [`${L.lot[l.lot_id] || short(l.lot_id)}|ltr`, String(l.requested_quantity), String(l.reserved_quantity), String(l.dispatched_quantity), String(l.received_quantity), l.discrepancy_reason || "—"]) }],
      note: "المصدر يحجز ويرسل، والوجهة تقبل وتستلم. أي فرق بعد الاستلام يوضع بعهدة معلّقة حتى تسويته.",
      acts: [
        ...(t.status === "proposed" || t.status === "accepted" ? [
          ...(t.origin_accepted_at ? [] : [acc("origin", "من جهة المصدر")]),
          ...(t.destination_accepted_at ? [] : [acc("destination", "من جهة الوجهة")]),
        ] : []),
        ...(NEXT[t.status] ? [{ l: NEXT[t.status][0], k: "p", roles: ["aso", "crd"], dlg: NEXT[t.status][1] === "receive"
          ? { t: "استلام التحويل", b: "أدخل الكمية المستلمة فعلاً لكل بند. أي فرق يوضع بعهدة مُعلَّقة حتى تسويته.", ok: "تأكيد الاستلام", lines: t.lines.map((l) => ({ id: l.id, label: `${L.lot[l.lot_id] || short(l.lot_id)}`, max: l.dispatched_quantity, value: l.dispatched_quantity })), reason: 1, reasonLabel: "سبب الفرق (مطلوب عند النقص)", run: act("receive", "destination") }
          : { t: `${NEXT[t.status][0]} التحويل`, b: "يُسجَّل الإجراء باسمك.", ok: "تأكيد", run: act(NEXT[t.status][1], "origin") } }] : []),
        ...(t.status === "discrepancy" ? [{ l: "تسوية الفرق", k: "p", roles: ["aso", "crd"], dlg: {
          t: "تسوية الفرق", b: "اختر مصير الكمية الناقصة وأدخل ما يخصّ كل بند. المُعادة تعود إلى مخزون المصدر، والمفقودة تُشطب بسبب مكتوب.", ok: "تسوية", opts: ["أُعيدت إلى المصدر", "فُقدت"], reason: 1, reasonRequired: 1, reasonLabel: "سبب التسوية",
          lines: t.lines.map((l) => ({ id: l.id, label: `${L.lot[l.lot_id] || short(l.lot_id)}`, max: Math.max(0, l.dispatched_quantity - l.received_quantity - l.disposition_quantity), value: Math.max(0, l.dispatched_quantity - l.received_quantity - l.disposition_quantity) })).filter((l) => l.max > 0),
          run: async ({ optionIndex, reason, lines }) => {
            const body = t.lines.map((l) => ({ line_id: l.id, quantity: lines[l.id] || 0, disposition_type: optionIndex === 0 ? "returned" : "lost" })).filter((l) => l.quantity > 0);
            await api(`/transfers/${id}/actions`, { method: "POST", body: { action: "reconcile", expected_version: t.row_version, reason, lines: body } }); ctxDone(c, "سُوّي الفرق");
          },
        } }] : []),
        ...(pend && t.status !== "dispatched" ? [{ l: "إلغاء", k: "d", roles: ["aso", "crd"], dlg: { t: "إلغاء التحويل؟", b: "يمكن الإلغاء قبل الإرسال فقط.", ok: "إلغاء التحويل", danger: 1, run: act("cancel", "origin") } }] : []),
      ],
    };
  },

  R08: async (id, c) => {
    const { L } = c;
    const [b, cand] = await Promise.all([api(`/beneficiaries/${id}`), api(`/beneficiaries/${id}/duplicate-candidates`).catch(() => [])]);
    const list = items(cand);
    return {
      title: "مراجعة التكرار والربط",
      kv: KV([["النوع", b.beneficiary_type === "household" ? "أسرة" : "فرد"], ["المنطقة", L.region[b.region_id] || "—"], ["الحالة", b.is_active ? "نشط|ok" : "غير نشط|mute"], ["حجم الأسرة", num(b.household_size)]]),
      secs: [{ type: "table", t: "مرشّحو التطابق (فئات فقط)", cols: ["السجل", "أسباب التطابق"], rows: list.length ? list.map((x) => [`${short(x.beneficiary_id)}|ltr`, (x.match_reasons || []).join("، ") || "—"]) : [["لا مرشّحين", "—"]] }],
      note: "لا أسماء ولا هواتف تُعرض هنا. القرار قابل للعكس وسجلّه ثابت.",
      acts: list.map((x) => ({ l: `قرار الربط · ${short(x.beneficiary_id)}`, k: "p", roles: ["rep", "aso"], dlg: {
        t: "تسجيل قرار الربط", b: "اختر نوع القرار واكتب السبب. القرار قابل للعكس وسجّله ثابت.", ok: "حفظ القرار", opts: ["مرشّح فقط", "ربط", "دمج"], reason: 1, reasonRequired: 1,
        run: async ({ optionIndex, reason }) => { await api("/identity-links", { method: "POST", body: { source_beneficiary_id: id, target_beneficiary_id: x.beneficiary_id, link_type: ["candidate", "link", "merge"][optionIndex], reason } }); ctxDone(c, "سُجّل القرار"); },
      } })),
    };
  },
};

