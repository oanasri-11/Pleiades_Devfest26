import { api, page } from "./client.js";
import { ARL as AR, day } from "./live.js";

// Live form definitions. FormPage renders `fields` and calls submit(values) with the strings the user entered, in field order.
//   load(env)  → { fields, values?, meta? }   env = { L, user, memberships, ctx, params }
//   submit(values, meta, env) → { ok: message, to?: path }   throws ApiError on failure (the form keeps the input)
// Select options are [value, label] pairs so the API receives the enum or id, not the Arabic label.
const pairs = (obj) => Object.entries(obj).map(([k, v]) => [k, String(v).split("|")[0]]);
const num = (v) => (v === "" || v == null ? null : Number(v));
const iso = (v) => (v ? new Date(v).toISOString() : null);
const nowLocal = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };
const names = (a, f = (x) => x.name) => a.map((x) => [x.id, f(x)]);
const myMembership = (env) => env.memberships[+env.ctx] || env.memberships[0];

const CAT = pairs(AR.cat);
const PRI = pairs(AR.pri);
const COND = [["new", "جديد"], ["good", "جيد"], ["fair", "مقبول"], ["damaged", "تالف"], ["quarantined", "محجور"], ["expired", "منتهٍ"]];
const ROLES = pairs(AR.role);

export const FORMS = {
  R02: {
    load: ({ L }) => ({
      fields: [
        { l: "الحادثة", t: "select", o: names(L.raw.incidents, (i) => i.title), req: 1, h: L.raw.incidents.length ? undefined : "لا توجد حوادث ضمن نطاقك. اطلب من المنسّق منحك صلاحية على الحادثة (نطاق وصول) كي تظهر هنا." },
        { l: "المنطقة", t: "select", o: names(L.raw.regions), req: 1 },
        { l: "نوع المصدر", t: "select", o: [["community_reporter", "مراسل مجتمعي"], ["field_staff", "طاقم ميداني"], ["partner_org", "منظمة شريكة"]], req: 1 },
        { l: "فئة الاحتياج", t: "select", o: CAT, req: 1 },
        { l: "الاستعجال كما تراه", t: "select", o: PRI, req: 1 },
        { l: "الكمية (اختياري)", t: "number", h: "اتركه فارغاً إن كانت الكمية غير معروفة. لا تُملأ بصفر." },
        { l: "وصف الموقع", t: "text", h: "حتى 200 حرف. لا حاجة إلى هوية المستفيد أو هاتفه." },
        { l: "ملاحظات", t: "area" },
        { l: "وقت الملاحظة", t: "datetime", req: 1 },
      ],
      values: ["", "", "", "", "", "", "", "", nowLocal()],
    }),
    submit: async (v) => {
      await api("/reports", { method: "POST", body: { incident_id: v[0], region_id: v[1], source_type: v[2], reported_category: v[3], reported_urgency: v[4], reported_quantity: num(v[5]), location_text: v[6] || null, notes: v[7] || null, observed_at: iso(v[8]) } });
      return { ok: "تم استلام البلاغ، وهو قيد المراجعة" };
    },
  },

  R05: {
    load: ({ L }) => ({
      fields: [
        { l: "الحادثة (اختياري)", t: "select", o: names(L.raw.incidents, (i) => i.title) },
        { l: "المنطقة", t: "select", o: names(L.raw.regions), req: 1 },
        { l: "وصف مساحة التغطية", t: "text" },
        { l: "المقام السكاني", t: "number", h: "عدد السكان المشمولين بالتقييم إن عُرف. اتركه فارغاً إن لم يُعرف." },
        { l: "بداية الفترة", t: "date" }, { l: "نهاية الفترة", t: "date" },
        { l: "الملخّص", t: "area", req: 1 },
      ],
    }),
    submit: async (v, _m, env) => {
      await api("/assessments", { method: "POST", body: { incident_id: v[0] || null, region_id: v[1], coverage_area_label: v[2] || null, population_denominator: num(v[3]), period_start: iso(v[4]), period_end: iso(v[5]), observer_type: "user", observer_user_id: env.user.id, observed_at: new Date().toISOString(), summary: v[6] } });
      return { ok: "سُجّل التقييم وينتظر التوثيق" };
    },
  },

  R07: {
    load: ({ L }) => ({
      fields: [
        { l: "النوع", t: "select", o: [["individual", "فرد"], ["household", "أسرة"]], req: 1 },
        { l: "العمر التقريبي", t: "number" }, { l: "عدد أفراد الأسرة", t: "number" },
        { l: "المنطقة", t: "select", o: names(L.raw.regions) },
        { l: "وصف الموقع", t: "text" }, { l: "ملاحظات الهشاشة", t: "area" },
      ],
    }),
    submit: async (v, _m, env) => {
      await api("/beneficiaries", { method: "POST", body: { beneficiary_type: v[0], approximate_age: num(v[1]), household_size: num(v[2]), region_id: v[3] || null, organization_id: myMembership(env)?.organization_id ?? null, location_description: v[4] || null, vulnerability_notes: v[5] || null } });
      return { ok: "سُجّل المستفيد" };
    },
  },

  S25: { // need from a report
    load: async ({ L, params }) => {
      const r = await api(`/reports/${params.id}`);
      return {
        meta: r,
        fields: [
          { l: "المادة", t: "select", o: names(L.raw.items), h: "اتركها فارغة لاحتياج خدمة (مثل الإخلاء). المادة مطلوبة كي يظهر الاحتياج للمتبرعين." },
          { l: "نطاق الخدمة (لاحتياج بلا مادة)", t: "text" },
          { l: "الأولوية", t: "select", o: PRI, req: 1 },
          { l: "الكمية المطلوبة", t: "number", h: "فارغ = غير معروفة." },
        ],
        values: ["", "", r.reported_urgency, r.reported_quantity != null ? String(r.reported_quantity) : ""],
      };
    },
    submit: async (v, r) => {
      const need = await api("/needs", { method: "POST", body: { incident_id: r.incident_id, region_id: r.region_id, subject_type: "incident", source_report_id: r.id, item_id: v[0] || null, service_scope: v[0] ? null : v[1] || null, category: r.reported_category, priority: v[2], required_quantity: num(v[3]), observed_at: r.observed_at } });
      return { ok: "أُنشئ الاحتياج. يظهر للمتبرعين بعد توثيقه.", to: `/needs/${need.id}` };
    },
  },

  S07: { // need revision
    load: async ({ params }) => {
      const n = await api(`/needs/${params.id}`);
      return {
        meta: n,
        fields: [
          { l: "الكمية المستهدفة", t: "number", h: "فارغ = غير معروفة." },
          { l: "الأولوية", t: "select", o: PRI, req: 1 },
          { l: "حالة التوثيق", t: "select", o: pairs(AR.ver), req: 1 },
          { l: "المبرّر", t: "area", req: 1 },
        ],
        values: [n.required_quantity != null ? String(n.required_quantity) : "", n.priority, n.verification_status, ""],
      };
    },
    submit: async (v, n) => {
      await api(`/needs/${n.id}/revisions`, { method: "POST", body: { expected_version: n.row_version, target_quantity: num(v[0]), priority: v[1], verification_status: v[2], rationale: v[3] } });
      return { ok: "أُضيفت مراجعة", to: `/needs/${n.id}` };
    },
  },

  S12: {
    load: ({ L, ...env }) => {
      const m = myMembership(env);
      return {
        fields: [
          { l: "الاسم", t: "text", req: 1 },
          { l: "المنظمة", t: "select", o: names(L.raw.orgs), req: 1 },
          { l: "المنطقة", t: "select", o: names(L.raw.regions), req: 1 },
          { l: "العنوان العام", t: "text", h: "عنوان نقطة خدمة عامة وليس عنوان تسليم خاصاً." },
          { l: "تعليمات التسليم", t: "area" }, { l: "ساعات العمل", t: "text" }, { l: "السعة القصوى", t: "number" },
          { l: "موقع المخزون المرتبط", t: "select", o: names(L.raw.locations) },
          { l: "الحالة", t: "select", o: pairs(AR.cps) },
        ],
        values: ["", m?.organization_id || "", m?.region_id || "", "", "", "", "", "", "active"],
      };
    },
    submit: async (v) => {
      await api("/collection-points", { method: "POST", body: { name: v[0], organization_id: v[1], region_id: v[2], public_address: v[3] || null, handling_instructions: v[4] || null, operating_hours: v[5] || null, max_capacity_units: num(v[6]), stock_location_id: v[7] || null, status: v[8] || "active" } });
      return { ok: "حُفظت النقطة", to: "/collection-points" };
    },
  },

  S13: { // physical receipt
    load: async ({ L }) => {
      const cps = (await page("/collection-points", { limit: 100 })).items;
      return {
        fields: [
          { l: "نقطة الجمع", t: "select", o: names(cps), req: 1 },
          { l: "مرجع الإسقاط (من المتبرع)", t: "ltr", ph: "DO-XXXXXXXX", h: "اختياري. إن كُتب جُلب التعهد وربط الاستلام به." },
          { l: "المادة", t: "select", o: names(L.raw.items), h: "تُؤخذ تلقائياً من التعهد إن كتبت مرجع الإسقاط. وإلا فاخترها." },
          { l: "الكمية المستلمة فعلياً", t: "number", req: 1 },
          { l: "حالة المادة", t: "select", o: COND },
          { l: "رمز الدفعة", t: "ltr", ph: "BT-117", req: 1 },
          { l: "مرجع التسليم", t: "ltr", ph: "HO-0042", req: 1, h: "فريد لكل تسليم. إعادة إرساله لا تُضاعف الاستلام." },
          { l: "تاريخ الانتهاء", t: "date" },
        ],
        values: ["", "", "", "", "good", "", "", ""],
        meta: { cps },
      };
    },
    submit: async (v) => {
      let group = null;
      if (v[1].trim()) group = await api(`/collection-points/${v[0]}/drop-offs/${encodeURIComponent(v[1].trim())}`);
      if (!group && !v[2]) throw Object.assign(new Error("item"), { status: 422, code: "VALIDATION", detail: "اختر المادة أو اكتب مرجع الإسقاط" });
      const r = await api("/stock/receipts", { method: "POST", body: { collection_point_id: v[0], pledge_group_id: group?.id ?? null, handoff_reference: v[6], item_id: group?.item_id || v[2], received_quantity: num(v[3]), condition: v[4] || "good", batch_code: v[5], expiry_date: v[7] || null } });
      return { ok: `سُجّل استلام ${r.received_quantity} وحدة${group ? ` من التعهد ${group.drop_off_ref}` : ""}.`, to: "/stock" };
    },
  },

  S14: { // stock adjustment
    load: async ({ L }) => {
      const bal = (await page("/stock", { limit: 100 })).items;
      return {
        fields: [
          { l: "الدفعة والموقع", t: "select", o: bal.map((b) => [b.id, `${L.item[L.lotItem[b.lot_id]] || "—"} · ${L.lot[b.lot_id] || ""} · ${L.loc[b.location_id] || ""} (على اليد ${b.on_hand}، محجوز ${b.reserved})`]), req: 1 },
          { l: "التغيير (+/−)", t: "number", req: 1, h: "لا يمكن أن ينزل الرصيد تحت المحجوز." },
          { l: "السبب", t: "area", req: 1 },
        ],
      };
    },
    submit: async (v) => {
      const delta = num(v[1]);
      if (!delta) throw Object.assign(new Error("zero"), { status: 422, code: "VALIDATION", detail: "التغيير لا يمكن أن يكون صفراً" });
      await api("/stock/adjustments", { method: "POST", body: { lot_balance_id: v[0], quantity_delta: delta, reason: v[2] } });
      return { ok: "سُجّلت التسوية", to: "/stock" };
    },
  },

  S16: {
    load: ({ L, ...env }) => {
      const m = myMembership(env);
      return {
        fields: [
          { l: "الحادثة", t: "select", o: names(L.raw.incidents, (i) => i.title), req: 1 },
          { l: "المنظمة", t: "select", o: names(L.raw.orgs), req: 1 },
          { l: "المنطقة", t: "select", o: names(L.raw.regions), req: 1 },
          { l: "العنوان", t: "text", req: 1 },
          { l: "النوع", t: "select", o: pairs(AR.mty), req: 1 },
          { l: "نطاق الخدمة", t: "text", h: "لبعثات الخدمة فقط." },
          { l: "الموعد النهائي", t: "datetime" }, { l: "الوصف", t: "area" },
        ],
        values: ["", m?.organization_id || "", m?.region_id || "", "", "commodity", "", "", ""],
      };
    },
    submit: async (v) => {
      const mission = await api("/missions", { method: "POST", body: { incident_id: v[0], organization_id: v[1], region_id: v[2], title: v[3], mission_type: v[4], emergency_service_scope: v[5] || null, deadline_at: iso(v[6]), description: v[7] || null } });
      return { ok: "أُنشئت البعثة", to: `/missions/${mission.id}` };
    },
  },

  S24: { // allocate stock to a mission
    load: async ({ L, params }) => {
      const [m, needs, stock] = await Promise.all([api(`/missions/${params.id}`), page("/needs", { incident_id: undefined, limit: 100 }), page("/stock", { available_only: true, limit: 100 })]);
      const open = needs.items.filter((n) => n.verification_status === "verified" && ["open", "partial"].includes(n.fulfillment_status) && n.item_id);
      return {
        meta: m,
        fields: [
          { l: "الاحتياج", t: "select", o: open.map((n) => [n.id, `${L.item[n.item_id] || "—"} · المطلوب ${n.required_quantity ?? "؟"} · المؤكَّد ${n.confirmed_quantity} · المخصّص ${n.allocated_quantity}`]), req: 1, h: "احتياجات موثّقة ومفتوحة ولها مادة فقط." },
          { l: "الدفعة المتاحة", t: "select", o: stock.items.map((b) => [b.id, `${L.item[L.lotItem[b.lot_id]] || "—"} · ${L.lot[b.lot_id] || ""} · ${L.loc[b.location_id] || ""} (متاح ${b.on_hand - b.reserved})`]), req: 1 },
          { l: "الكمية", t: "number", req: 1, h: "تُرفض إن تجاوزت المتاح أو غير المغطّى من الاحتياج." },
        ],
      };
    },
    submit: async (v, m) => {
      await api(`/missions/${m.id}/allocations`, { method: "POST", body: { need_id: v[0], lot_balance_id: v[1], quantity: num(v[2]) } });
      return { ok: "حُجز المخزون للبعثة", to: `/missions/${m.id}` };
    },
  },

  S26: { // offer an assignment
    load: async ({ L, params }) => {
      const r = await api(`/missions/${params.id}/candidates`);
      const c = Array.isArray(r) ? r : r.items ?? [];
      return {
        meta: { id: params.id },
        fields: [
          { l: "المتطوع", t: "select", o: c.map((x) => [x.user_id, `${L.user[x.user_id] || String(x.user_id).slice(0, 8)} · مؤهلات موثّقة ${x.verified_qualification_count} · آخر تحديث ${day(x.refreshed_at)}`]), req: 1, h: "يُعرض المؤهلون والمتاحون فقط." },
          { l: "الدور في البعثة", t: "text" }, { l: "ملاحظات", t: "area" },
        ],
      };
    },
    submit: async (v, m) => {
      await api(`/missions/${m.id}/assignments`, { method: "POST", body: { user_id: v[0], role_in_mission: v[1] || null, notes: v[2] || null } });
      return { ok: "أُرسل العرض إلى المتطوع", to: `/missions/${m.id}` };
    },
  },

  V04: { // delivery report by the assigned volunteer
    load: async ({ L, params }) => {
      const a = await api(`/assignments/${params.id}`);
      const [mission, al] = await Promise.all([api(`/missions/${a.mission_id}`).catch(() => null), page(`/missions/${a.mission_id}/allocations`, { limit: 50 })]);
      const allocs = al.items.filter((x) => x.dispatched_quantity > 0);
      const needs = Object.fromEntries(await Promise.all([...new Set(allocs.map((x) => x.need_id))].map((nid) => api(`/needs/${nid}`).then((n) => [nid, n]).catch(() => [nid, null]))));
      const item = (x) => (needs[x.need_id]?.item_id && L.item[needs[x.need_id].item_id]) || "مادة";
      return {
        // client_observation_id is fixed for this form instance, so a retry after a network failure cannot double-report.
        meta: { assignment: a, allocs, obs: crypto.randomUUID() },
        warn: mission && mission.status !== "in_progress" ? "لم تبدأ البعثة بعد، ولا يقبل الخادم تقرير تسليم قبل ذلك. اطلب من المشغّل بدء البعثة ثم عُد." : a.status !== "accepted" ? "اقبل المهمة أولاً قبل الإبلاغ عن التسليم." : null,
        fields: [
          { l: "مرجع التسليم", t: "ltr", ph: "HO-0042", req: 1 },
          { l: "نوع الدليل", t: "select", o: [["signed_handoff_note", "مذكّرة تسليم موقّعة"], ["recipient_attestation", "شهادة مستلم"], ["receipt_number", "رقم إيصال"]], req: 1 },
          { l: "مرجع الدليل", t: "ltr" },
          { l: "وقت التسليم", t: "datetime" },
          ...allocs.map((x) => ({ l: `الكمية المسلَّمة · ${item(x)}`, t: "number", req: 1, h: `المُرسَل ${x.dispatched_quantity}. لا تتجاوز المُرسَل.` })),
        ],
        values: ["", "signed_handoff_note", "", nowLocal(), ...allocs.map(() => "")],
      };
    },
    submit: async (v, m) => {
      await api(`/missions/${m.assignment.mission_id}/deliveries`, { method: "POST", body: { assignment_id: m.assignment.id, client_observation_id: m.obs, handoff_reference: v[0], evidence_type: v[1], evidence_ref: v[2] || null, delivered_at: iso(v[3]), lines: m.allocs.map((x, i) => ({ allocation_id: x.id, reported_quantity: num(v[4 + i]) })).filter((l) => l.reported_quantity > 0) } });
      return { ok: "تم الإبلاغ عن التسليم، بانتظار التحقق", to: "/tasks/history" };
    },
  },

  C10: { // service outcome
    load: async ({ L, sp }) => {
      const sos = (await page("/offline/sos-requests", { limit: 100 })).items;
      const pre = sp.get("sos") || "";
      const missions = L.raw.missions;
      return {
        meta: { sos },
        fields: [
          { l: "النداء", t: "select", o: sos.map((x) => [x.id, `${String(x.request_id).slice(0, 10)} · ${L.region[x.region_id] || "—"}`]), req: 1 },
          { l: "البعثة المرتبطة (اختياري)", t: "select", o: names(missions, (m) => m.title) },
          { l: "نوع الدليل", t: "select", o: [["signed_field_report", "تقرير ميداني موقّع"], ["recipient_attestation", "شهادة مستلم"], ["receipt_number", "رقم إيصال"]], req: 1 },
          { l: "مرجع الدليل", t: "ltr" }, { l: "السبب", t: "area" },
        ],
        values: [pre, "", "signed_field_report", "", ""],
      };
    },
    submit: async (v, m) => {
      const sos = m.sos.find((x) => x.id === v[0]);
      if (!sos?.incident_id) throw Object.assign(new Error("inc"), { status: 422, code: "VALIDATION", detail: "هذا النداء غير مرتبط بحادثة، فلا يمكن تسجيل نتيجة له." });
      await api(`/incidents/${sos.incident_id}/outcome`, { method: "POST", body: { sos_request_id: v[0], mission_id: v[1] || null, evidence_type: v[2], evidence_ref: v[3] || null, reason: v[4] || null } });
      return { ok: "سُجّلت النتيجة وتنتظر المراجعة. يُغلق النداء بتوقيع المنصة بعد الاعتماد.", to: `/sos/${v[0]}` };
    },
  },

  S22: { // transfer proposal
    load: async ({ L }) => {
      const bal = (await page("/stock", { limit: 100 })).items;
      return {
        fields: [
          { l: "موقع الوجهة (من مواقعك)", t: "select", o: names(L.raw.locations, (x) => `${x.name} · ${L.org[x.organization_id] || ""}`) },
          { l: "أو معرّف موقع لمنظمة أخرى", t: "ltr", ph: "xxxxxxxx-xxxx-…", h: "لا تُعرض لك مواقع المنظمات الأخرى. اطلب المعرّف من المنظمة المستلمة والصقه هنا." },
          { l: "البند", t: "select", o: bal.map((b) => [b.id, `${L.item[L.lotItem[b.lot_id]] || "—"} · ${L.lot[b.lot_id] || ""} · ${L.loc[b.location_id] || ""} (متاح ${b.on_hand - b.reserved})`]), req: 1 },
          { l: "الكمية", t: "number", req: 1 }, { l: "السبب", t: "area" },
        ],
      };
    },
    submit: async (v) => {
      const dest = (v[1] || "").trim() || v[0];
      if (!dest) throw Object.assign(new Error("dest"), { status: 422, code: "VALIDATION", detail: "اختر موقع الوجهة أو الصق معرّفه" });
      const t = await api("/transfers", { method: "POST", body: { destination_location_id: dest, reason: v[4] || null, lines: [{ source_lot_balance_id: v[2], quantity: num(v[3]) }] } });
      return { ok: "أُرسل الاقتراح", to: `/transfers/${t.id}` };
    },
  },

  D16: { // scope grant
    load: ({ L }) => ({
      fields: [
        { l: "المستخدم", t: "select", o: names(L.raw.users, (u) => `${u.full_name} · ${u.email}`), req: 1 },
        { l: "نوع المورد", t: "select", o: [["incident", "حادثة"], ["region", "منطقة"], ["organization", "منظمة"], ["mission", "بعثة"]], req: 1 },
        { l: "المورد", t: "select", o: [], req: 1, h: "اختر نوع المورد أولاً." },
        { l: "الصلاحية", t: "ltr", ph: "report.create", req: 1 },
        { l: "ينتهي في", t: "date" },
      ],
      // The resource list depends on the chosen type; FormPage asks dependent(values) for it.
      resets: { 1: [2] },
      dependent: (vals) => ({ 2: { incident: names(L.raw.incidents, (i) => i.title), region: names(L.raw.regions), organization: names(L.raw.orgs), mission: names(L.raw.missions, (m) => m.title) }[vals[1]] || [] }),
    }),
    submit: async (v) => {
      await api("/scope-grants", { method: "POST", body: { subject_user_id: v[0], resource_type: v[1], resource_id: v[2], permission: v[3], expires_at: v[4] ? iso(v[4] + "T23:59") : null } });
      return { ok: "مُنح النطاق", to: "/admin/scope-grants" };
    },
  },

  D18: { // membership
    load: ({ L }) => ({
      fields: [
        { l: "المستخدم", t: "select", o: names(L.raw.users, (u) => `${u.full_name} · ${u.email}`), req: 1 },
        { l: "المنظمة", t: "select", o: names(L.raw.orgs), req: 1 }, { l: "المنطقة", t: "select", o: names(L.raw.regions), req: 1 },
        { l: "الدور", t: "select", o: ROLES, req: 1 },
      ],
      values: ["", "", "", "reporter"],
    }),
    submit: async (v) => {
      await api("/memberships", { method: "POST", body: { user_id: v[0], organization_id: v[1], region_id: v[2], org_role: v[3], status: "active" } });
      return { ok: "أُضيفت العضوية", to: "/admin/memberships" };
    },
  },

  D12: { // device credential
    load: async ({ params }) => ({
      meta: { id: params.id },
      fields: [
        { l: "معرّف المفتاح (hex، 32 خانة)", t: "ltr", ph: "a41f09…", req: 1 },
        { l: "الغرض", t: "select", o: [["signing", "توقيع"], ["encryption", "تشفير"]], req: 1 },
        { l: "الخوارزمية", t: "ltr", req: 1 },
        { l: "المفتاح العام (base64url)", t: "ltr", req: 1, h: "المفتاح العام فقط. لا تُدخل مفتاحاً خاصاً أبداً." },
        { l: "صالح من", t: "datetime", req: 1 }, { l: "صالح حتى", t: "datetime", req: 1 },
        { l: "يستطيع نقل الرسائل (ترحيل)", t: "check" }, { l: "يستطيع فك تشفير الإنقاذ", t: "check" },
      ],
      values: ["", "signing", "Ed25519", "", nowLocal(), "", "", ""],
    }),
    submit: async (v, m) => {
      await api(`/devices/${m.id}/credentials`, { method: "POST", body: { device_id: m.id, key_id: v[0].trim(), purpose: v[1], algorithm: v[2], public_key_bytes: v[3].trim(), valid_from: iso(v[4]), valid_until: iso(v[5]), can_transport_relay: v[6] === "1", can_decrypt_rescue: v[7] === "1", allowed_actions: [] } });
      return { ok: "حُفظ الاعتماد", to: `/admin/devices/${m.id}` };
    },
  },

  D04: {
    load: ({ L, ...env }) => ({
      fields: [
        { l: "البريد الإلكتروني", t: "ltr", ph: "name@example.org", req: 1 },
        { l: "المنظمة", t: "select", o: names(L.raw.orgs), req: 1 },
        { l: "المنطقة", t: "select", o: names(L.raw.regions) },
        { l: "الدور في المنظمة", t: "select", o: ROLES, req: 1 },
        { l: "تنتهي الدعوة في", t: "date", req: 1 },
      ],
      values: ["", "", "", "reporter", new Date(Date.now() + 7 * 864e5).toISOString().slice(0, 10)],
    }),
    submit: async (v) => {
      const inv = await api("/enrollment-invitations", { method: "POST", body: { email: v[0].trim(), organization_id: v[1], region_id: v[2] || null, approved_org_role: v[3], expires_at: iso(v[4] + "T23:59") } });
      return { ok: `أُنشئت الدعوة. رمز الدعوة (يظهر مرة واحدة، سلّمه للمدعو): ${inv.token}`, to: "/admin/invitations" };
    },
  },

  D07: {
    load: ({ L }) => ({
      fields: [
        { l: "الاسم", t: "text", req: 1 },
        { l: "المعرّف (slug)", t: "ltr", ph: "amal-relief", req: 1, h: "أحرف لاتينية صغيرة وأرقام وشرطات." },
        { l: "النوع", t: "select", o: pairs(AR.oty), req: 1 },
        { l: "المنطقة الأساسية", t: "select", o: names(L.raw.regions) },
        { l: "بريد التواصل", t: "ltr" }, { l: "هاتف التواصل", t: "ltr" }, { l: "الوصف", t: "area" },
      ],
      values: ["", "", "ngo", "", "", "", ""],
    }),
    submit: async (v) => {
      await api("/organizations", { method: "POST", body: { name: v[0], slug: v[1], organization_type: v[2], primary_region_id: v[3] || null, contact_email: v[4] || null, contact_phone: v[5] || null, description: v[6] || null } });
      return { ok: "أُنشئت المنظمة", to: "/admin/organizations" };
    },
  },

  V01: {
    load: async ({ L, user }) => {
      const a = await api(`/volunteers/${user.id}/availability`).catch(() => null);
      return {
        fields: [
          { l: "التوفّر", t: "select", o: pairs(AR.avl), req: 1 },
          { l: "المنطقة التقريبية", t: "select", o: names(L.raw.regions) },
          { l: "منطقة العمل", t: "text" }, { l: "لديّ وسيلة نقل", t: "check" }, { l: "قيود الوصول", t: "area" },
        ],
        values: [a?.availability_status || "available", a?.approx_region_id || "", a?.work_area_label || "", a?.has_transport ? "1" : "", a?.access_constraints || ""],
      };
    },
    submit: async (v, _m, env) => {
      await api(`/volunteers/${env.user.id}/availability`, { method: "PUT", body: { availability_status: v[0], approx_region_id: v[1] || null, work_area_label: v[2] || null, has_transport: v[3] === "1", access_constraints: v[4] || null } });
      return { ok: "حُدّث توفّرك", to: "/tasks" };
    },
  },
};

export const hasLiveForm = (id) => id in FORMS;
