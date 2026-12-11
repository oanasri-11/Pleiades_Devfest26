import { api, page } from "./client.js";
import { ARL as AR, day } from "./live.js";

// Live form definitions mapping form fields to backend POST/PUT/PATCH payloads.
const pairs = (obj) => Object.entries(obj).map(([k, v]) => [k, String(v).split("|")[0]]);
const num = (v) => (v === "" || v == null ? null : Number(v));
const iso = (v) => (v ? new Date(v).toISOString() : null);
const nowLocal = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16); };
const names = (a, f = (x) => x.name) => a.map((x) => [x.id, f(x)]);
const myMembership = (env) => env.memberships[+env.ctx] || env.memberships[0];

const CAT = pairs(AR.cat);
const PRI = pairs(AR.pri);
const COND = [["new", "New"], ["good", "Good"], ["fair", "Fair"], ["damaged", "Damaged"], ["quarantined", "Quarantined"], ["expired", "Expired"]];
const ROLES = pairs(AR.role);

export const FORMS = {
  R02: {
    load: ({ L }) => ({
      fields: [
        { l: "Incident", t: "select", o: names(L.raw.incidents, (i) => i.title), req: 1, h: L.raw.incidents.length ? undefined : "No active incidents found in your authorized scope." },
        { l: "Region", t: "select", o: names(L.raw.regions), req: 1 },
        { l: "Source type", t: "select", o: [["community_reporter", "Community Reporter"], ["field_staff", "Field Staff"], ["partner_org", "Partner Organization"]], req: 1 },
        { l: "Need category", t: "select", o: CAT, req: 1 },
        { l: "Observed urgency", t: "select", o: PRI, req: 1 },
        { l: "Estimated quantity (optional)", t: "number", h: "Leave blank if unknown. Never enter zero when unknown." },
        { l: "Location description", t: "text", h: "Up to 200 characters. Do not enter beneficiary names or phone numbers." },
        { l: "Field notes", t: "area" },
        { l: "Observed at", t: "datetime", req: 1 },
      ],
      values: ["", "", "", "", "", "", "", "", nowLocal()],
    }),
    submit: async (v) => {
      await api("/reports", {
        method: "POST",
        body: { incident_id: v[0], region_id: v[1], source_type: v[2], reported_category: v[3], reported_urgency: v[4], reported_quantity: num(v[5]), location_text: v[6] || null, notes: v[7] || null, observed_at: iso(v[8]) },
      });
      return { ok: "Report submitted and awaiting independent verification" };
    },
  },

  R05: {
    load: ({ L }) => ({
      fields: [
        { l: "Incident (optional)", t: "select", o: names(L.raw.incidents, (i) => i.title) },
        { l: "Region", t: "select", o: names(L.raw.regions), req: 1 },
        { l: "Coverage area label", t: "text" },
        { l: "Population denominator", t: "number", h: "Covered population count if known. Leave blank if unknown." },
        { l: "Period start", t: "date" },
        { l: "Period end", t: "date" },
        { l: "Assessment summary", t: "area", req: 1 },
      ],
    }),
    submit: async (v, _m, env) => {
      await api("/assessments", {
        method: "POST",
        body: { incident_id: v[0] || null, region_id: v[1], coverage_area_label: v[2] || null, population_denominator: num(v[3]), period_start: iso(v[4]), period_end: iso(v[5]), observer_type: "user", observer_user_id: env.user.id, observed_at: new Date().toISOString(), summary: v[6] },
      });
      return { ok: "Assessment saved and pending verification" };
    },
  },

  R07: {
    load: ({ L }) => ({
      fields: [
        { l: "Beneficiary type", t: "select", o: [["individual", "Individual"], ["household", "Household"]], req: 1 },
        { l: "Approximate age", t: "number" },
        { l: "Household size", t: "number" },
        { l: "Region", t: "select", o: names(L.raw.regions) },
        { l: "Location description", t: "text" },
        { l: "Vulnerability notes", t: "area" },
      ],
    }),
    submit: async (v, _m, env) => {
      await api("/beneficiaries", {
        method: "POST",
        body: { beneficiary_type: v[0], approximate_age: num(v[1]), household_size: num(v[2]), region_id: v[3] || null, organization_id: myMembership(env)?.organization_id ?? null, location_description: v[4] || null, vulnerability_notes: v[5] || null },
      });
      return { ok: "Beneficiary record created" };
    },
  },

  S25: {
    load: async ({ L, params }) => {
      const r = await api(`/reports/${params.id}`);
      return {
        meta: r,
        fields: [
          { l: "Catalog item", t: "select", o: names(L.raw.items), h: "Leave empty for a non-commodity service need. Item selection is required to publish on the public donor portal." },
          { l: "Service scope (if no item)", t: "text" },
          { l: "Priority", t: "select", o: PRI, req: 1 },
          { l: "Required quantity", t: "number", h: "Leave blank if unknown." },
        ],
        values: ["", "", r.reported_urgency, r.reported_quantity != null ? String(r.reported_quantity) : ""],
      };
    },
    submit: async (v, r) => {
      const need = await api("/needs", {
        method: "POST",
        body: { incident_id: r.incident_id, region_id: r.region_id, subject_type: "incident", source_report_id: r.id, item_id: v[0] || null, service_scope: v[0] ? null : v[1] || null, category: r.reported_category, priority: v[2], required_quantity: num(v[3]), observed_at: r.observed_at },
      });
      return { ok: "Need created. Once verified, it becomes eligible for allocations and public pledges.", to: `/needs/${need.id}` };
    },
  },

  S07: {
    load: async ({ params }) => {
      const n = await api(`/needs/${params.id}`);
      return {
        meta: n,
        fields: [
          { l: "Target quantity", t: "number", h: "Leave blank if unknown." },
          { l: "Priority", t: "select", o: PRI, req: 1 },
          { l: "Verification status", t: "select", o: pairs(AR.ver), req: 1 },
          { l: "Revision rationale", t: "area", req: 1 },
        ],
        values: [n.required_quantity != null ? String(n.required_quantity) : "", n.priority, n.verification_status, ""],
      };
    },
    submit: async (v, n) => {
      await api(`/needs/${n.id}/revisions`, {
        method: "POST",
        body: { expected_version: n.row_version, target_quantity: num(v[0]), priority: v[1], verification_status: v[2], rationale: v[3] },
      });
      return { ok: "Need revision saved", to: `/needs/${n.id}` };
    },
  },

  S12: {
    load: ({ L, ...env }) => {
      const m = myMembership(env);
      return {
        fields: [
          { l: "Name", t: "text", req: 1 },
          { l: "Organization", t: "select", o: names(L.raw.orgs), req: 1 },
          { l: "Region", t: "select", o: names(L.raw.regions), req: 1 },
          { l: "Public address", t: "text", h: "Public service point address (never private residences)." },
          { l: "Handling instructions", t: "area" },
          { l: "Operating hours", t: "text" },
          { l: "Maximum capacity (units)", t: "number" },
          { l: "Linked stock location", t: "select", o: names(L.raw.locations) },
          { l: "Status", t: "select", o: pairs(AR.cps) },
        ],
        values: ["", m?.organization_id || "", m?.region_id || "", "", "", "", "", "", "active"],
      };
    },
    submit: async (v) => {
      await api("/collection-points", {
        method: "POST",
        body: { name: v[0], organization_id: v[1], region_id: v[2], public_address: v[3] || null, handling_instructions: v[4] || null, operating_hours: v[5] || null, max_capacity_units: num(v[6]), stock_location_id: v[7] || null, status: v[8] || "active" },
      });
      return { ok: "Collection point saved", to: "/collection-points" };
    },
  },

  S13: {
    load: async ({ L }) => {
      const cps = (await page("/collection-points", { limit: 100 })).items;
      return {
        fields: [
          { l: "Collection point", t: "select", o: names(cps), req: 1 },
          { l: "Drop-off reference (from donor)", t: "ltr", ph: "DO-XXXXXXXX", h: "Optional. Links receipt to an active donor pledge." },
          { l: "Catalog item", t: "select", o: names(L.raw.items), h: "Auto-filled from pledge when drop-off reference is supplied; otherwise select an item." },
          { l: "Received quantity", t: "number", req: 1 },
          { l: "Item condition", t: "select", o: COND },
          { l: "Batch code", t: "ltr", ph: "BT-117", req: 1 },
          { l: "Handoff reference", t: "ltr", ph: "HO-0042", req: 1, h: "Unique handoff reference prevents duplicate stock intake." },
          { l: "Expiry date (optional)", t: "date" },
        ],
        values: ["", "", "", "", "good", "", "", ""],
        meta: { cps },
      };
    },
    submit: async (v) => {
      let group = null;
      if (v[1].trim()) group = await api(`/collection-points/${v[0]}/drop-offs/${encodeURIComponent(v[1].trim())}`);
      if (!group && !v[2]) throw Object.assign(new Error("item"), { status: 422, code: "VALIDATION", detail: "Select a catalog item or enter a drop-off reference" });
      const r = await api("/stock/receipts", {
        method: "POST",
        body: { collection_point_id: v[0], pledge_group_id: group?.id ?? null, handoff_reference: v[6], item_id: group?.item_id || v[2], received_quantity: num(v[3]), condition: v[4] || "good", batch_code: v[5], expiry_date: v[7] || null },
      });
      return { ok: `Logged receipt of ${r.received_quantity} units${group ? ` for pledge ${group.drop_off_ref}` : ""}.`, to: "/stock" };
    },
  },

  S14: {
    load: async ({ L }) => {
      const bal = (await page("/stock", { limit: 100 })).items;
      return {
        fields: [
          { l: "Lot balance & location", t: "select", o: bal.map((b) => [b.id, `${L.item[L.lotItem[b.lot_id]] || "—"} · ${L.lot[b.lot_id] || ""} · ${L.loc[b.location_id] || ""} (On hand ${b.on_hand}, Reserved ${b.reserved})`]), req: 1 },
          { l: "Quantity delta (+ / -)", t: "number", req: 1, h: "Balance cannot drop below reserved quantity." },
          { l: "Reason", t: "area", req: 1 },
        ],
      };
    },
    submit: async (v) => {
      const delta = num(v[1]);
      if (!delta) throw Object.assign(new Error("zero"), { status: 422, code: "VALIDATION", detail: "Quantity delta cannot be zero" });
      await api("/stock/adjustments", { method: "POST", body: { lot_balance_id: v[0], quantity_delta: delta, reason: v[2] } });
      return { ok: "Stock adjustment saved", to: "/stock" };
    },
  },

  S28: {
    load: ({ L, ...env }) => {
      const m = myMembership(env);
      return {
        fields: [
          { l: "Location name", t: "text", req: 1 },
          { l: "Organization", t: "select", o: names(L.raw.orgs), req: 1 },
          { l: "Region", t: "select", o: names(L.raw.regions), req: 1 },
          { l: "Location type", t: "select", o: [["warehouse", "Warehouse"], ["hub", "Hub"], ["collection_point", "Collection Point"], ["clinic", "Clinic"], ["shelter_store", "Shelter Store"]], req: 1 },
          { l: "Address", t: "text" },
        ],
        values: ["", m?.organization_id || "", m?.region_id || "", "warehouse", ""],
      };
    },
    submit: async (v) => {
      await api("/stock-locations", { method: "POST", body: { name: v[0], organization_id: v[1], region_id: v[2], location_type: v[3], address: v[4] || null } });
      return { ok: "Stock location created", to: "/stock" };
    },
  },

  S16: {
    load: ({ L, ...env }) => {
      const m = myMembership(env);
      return {
        fields: [
          { l: "Incident", t: "select", o: names(L.raw.incidents, (i) => i.title), req: 1 },
          { l: "Organization", t: "select", o: names(L.raw.orgs), req: 1 },
          { l: "Region", t: "select", o: names(L.raw.regions), req: 1 },
          { l: "Title", t: "text", req: 1 },
          { l: "Mission type", t: "select", o: pairs(AR.mty), req: 1 },
          { l: "Emergency service scope", t: "text", h: "Required for service missions." },
          { l: "Deadline", t: "datetime" },
          { l: "Description", t: "area" },
        ],
        values: ["", m?.organization_id || "", m?.region_id || "", "", "commodity", "", "", ""],
      };
    },
    submit: async (v) => {
      const mission = await api("/missions", {
        method: "POST",
        body: { incident_id: v[0], organization_id: v[1], region_id: v[2], title: v[3], mission_type: v[4], emergency_service_scope: v[5] || null, deadline_at: iso(v[6]), description: v[7] || null },
      });
      return { ok: "Mission created", to: `/missions/${mission.id}` };
    },
  },

  S24: {
    load: async ({ L, params }) => {
      const [m, needs, stock] = await Promise.all([api(`/missions/${params.id}`), page("/needs", { limit: 100 }), page("/stock", { available_only: true, limit: 100 })]);
      const open = needs.items.filter((n) => n.verification_status === "verified" && ["open", "partial"].includes(n.fulfillment_status) && n.item_id);
      return {
        meta: m,
        fields: [
          { l: "Target need", t: "select", o: open.map((n) => [n.id, `${L.item[n.item_id] || "—"} · Req ${n.required_quantity ?? "?"} · Conf ${n.confirmed_quantity} · Alloc ${n.allocated_quantity}`]), req: 1, h: "Only verified, open/partial commodity needs are shown." },
          { l: "Eligible lot balance", t: "select", o: stock.items.map((b) => [b.id, `${L.item[L.lotItem[b.lot_id]] || "—"} · ${L.lot[b.lot_id] || ""} · ${L.loc[b.location_id] || ""} (Avail ${b.on_hand - b.reserved})`]), req: 1 },
          { l: "Quantity to reserve", t: "number", req: 1, h: "Rejected if greater than available lot balance or uncovered need." },
        ],
      };
    },
    submit: async (v, m) => {
      await api(`/missions/${m.id}/allocations`, { method: "POST", body: { need_id: v[0], lot_balance_id: v[1], quantity: num(v[2]) } });
      return { ok: "Stock reserved for mission", to: `/missions/${m.id}` };
    },
  },

  S26: {
    load: async ({ L, params }) => {
      const r = await api(`/missions/${params.id}/candidates`);
      const c = Array.isArray(r) ? r : r.items ?? [];
      return {
        meta: { id: params.id },
        fields: [
          { l: "Eligible volunteer", t: "select", o: c.map((x) => [x.user_id, `${L.user[x.user_id] || String(x.user_id).slice(0, 8)} · Verified quals: ${x.verified_qualification_count} · Refreshed ${day(x.refreshed_at)}`]), req: 1, h: "Filtered to active users with verified credentials and availability." },
          { l: "Role in mission", t: "text" },
          { l: "Notes", t: "area" },
        ],
      };
    },
    submit: async (v, m) => {
      await api(`/missions/${m.id}/assignments`, { method: "POST", body: { user_id: v[0], role_in_mission: v[1] || null, notes: v[2] || null } });
      return { ok: "Assignment offer sent to volunteer", to: `/missions/${m.id}` };
    },
  },

  V04: {
    load: async ({ L, params }) => {
      const a = await api(`/assignments/${params.id}`);
      const [mission, al] = await Promise.all([api(`/missions/${a.mission_id}`).catch(() => null), page(`/missions/${a.mission_id}/allocations`, { limit: 50 })]);
      const allocs = al.items.filter((x) => x.dispatched_quantity > 0);
      const needs = Object.fromEntries(await Promise.all([...new Set(allocs.map((x) => x.need_id))].map((nid) => api(`/needs/${nid}`).then((n) => [nid, n]).catch(() => [nid, null]))));
      const item = (x) => (needs[x.need_id]?.item_id && L.item[needs[x.need_id].item_id]) || "Item";
      return {
        meta: { assignment: a, allocs, obs: crypto.randomUUID() },
        warn: mission && mission.status !== "in_progress"
          ? "Mission is not in_progress yet. Ask an operator to start the mission before submitting delivery observations."
          : a.status !== "accepted"
            ? "Accept this assignment first before submitting a delivery report."
            : null,
        fields: [
          { l: "Handoff reference", t: "ltr", ph: "HO-0042", req: 1 },
          { l: "Evidence type", t: "select", o: [["signed_handoff_note", "Signed Handoff Note"], ["recipient_attestation", "Recipient Attestation"], ["receipt_number", "Receipt Number"]], req: 1 },
          { l: "Evidence reference", t: "ltr" },
          { l: "Delivered at", t: "datetime" },
          ...allocs.map((x) => ({ l: `Delivered qty · ${item(x)}`, t: "number", req: 1, h: `Dispatched ${x.dispatched_quantity}. Do not exceed dispatched units.` })),
        ],
        values: ["", "signed_handoff_note", "", nowLocal(), ...allocs.map(() => "")],
      };
    },
    submit: async (v, m) => {
      await api(`/missions/${m.assignment.mission_id}/deliveries`, {
        method: "POST",
        body: {
          assignment_id: m.assignment.id,
          client_observation_id: m.obs,
          handoff_reference: v[0],
          evidence_type: v[1],
          evidence_ref: v[2] || null,
          delivered_at: iso(v[3]),
          lines: m.allocs.map((x, i) => ({ allocation_id: x.id, reported_quantity: num(v[4 + i]) })).filter((l) => l.reported_quantity > 0),
        },
      });
      return { ok: "Delivery report submitted and awaiting verification", to: "/tasks/history" };
    },
  },

  C10: {
    load: async ({ L, sp }) => {
      const sos = (await page("/offline/sos-requests", { limit: 100 })).items;
      const pre = sp.get("sos") || "";
      const missions = L.raw.missions;
      return {
        meta: { sos },
        fields: [
          { l: "SOS request", t: "select", o: sos.map((x) => [x.id, `${String(x.request_id).slice(0, 10)} · ${L.region[x.region_id] || "—"}`]), req: 1 },
          { l: "Linked mission (optional)", t: "select", o: names(missions, (m) => m.title) },
          { l: "Evidence type", t: "select", o: [["signed_field_report", "Signed Field Report"], ["recipient_attestation", "Recipient Attestation"], ["receipt_number", "Receipt Number"]], req: 1 },
          { l: "Evidence reference", t: "ltr" },
          { l: "Closure rationale", t: "area" },
        ],
        values: [pre, "", "signed_field_report", "", ""],
      };
    },
    submit: async (v, m) => {
      const sos = m.sos.find((x) => x.id === v[0]);
      if (!sos?.incident_id) throw Object.assign(new Error("inc"), { status: 422, code: "VALIDATION", detail: "Selected SOS request has no linked incident." });
      await api(`/incidents/${sos.incident_id}/outcome`, {
        method: "POST",
        body: { sos_request_id: v[0], mission_id: v[1] || null, evidence_type: v[2], evidence_ref: v[3] || null, reason: v[4] || null },
      });
      return { ok: "Service outcome submitted and pending independent review.", to: `/sos/${v[0]}` };
    },
  },

  C13: {
    load: ({ L }) => ({
      fields: [
        { l: "Incident title", t: "text", req: 1 },
        { l: "Hazard type", t: "text", ph: "Flooding / Displacement / Medical Emergency" },
        { l: "Severity", t: "select", o: pairs(AR.sev), req: 1 },
        { l: "Region", t: "select", o: names(L.raw.regions), req: 1 },
        { l: "Started at", t: "datetime", req: 1 },
        { l: "Description", t: "area" },
      ],
      values: ["", "", "high", "", nowLocal(), ""],
    }),
    submit: async (v) => {
      const inc = await api("/incidents", {
        method: "POST",
        body: { title: v[0], hazard_type: v[1] || null, severity: v[2], region_id: v[3], started_at: iso(v[4]), description: v[5] || null },
      });
      return { ok: "Incident created", to: `/incidents/${inc.id}` };
    },
  },

  S22: {
    load: async ({ L }) => {
      const bal = (await page("/stock", { limit: 100 })).items;
      return {
        fields: [
          { l: "Destination location (own org)", t: "select", o: names(L.raw.locations, (x) => `${x.name} · ${L.org[x.organization_id] || ""}`) },
          { l: "Or cross-org destination location UUID", t: "ltr", ph: "xxxxxxxx-xxxx-…", h: "External org locations are tenant-isolated; paste a shared destination UUID here if transferring across organizations." },
          { l: "Source lot balance", t: "select", o: bal.map((b) => [b.id, `${L.item[L.lotItem[b.lot_id]] || "—"} · ${L.lot[b.lot_id] || ""} · ${L.loc[b.location_id] || ""} (Avail ${b.on_hand - b.reserved})`]), req: 1 },
          { l: "Quantity", t: "number", req: 1 },
          { l: "Reason", t: "area" },
        ],
      };
    },
    submit: async (v) => {
      const dest = (v[1] || "").trim() || v[0];
      if (!dest) throw Object.assign(new Error("dest"), { status: 422, code: "VALIDATION", detail: "Select a destination location or paste a destination UUID" });
      const t = await api("/transfers", { method: "POST", body: { destination_location_id: dest, reason: v[4] || null, lines: [{ source_lot_balance_id: v[2], quantity: num(v[3]) }] } });
      return { ok: "Transfer proposal created", to: `/transfers/${t.id}` };
    },
  },

  D16: {
    load: ({ L }) => ({
      fields: [
        { l: "Subject user", t: "select", o: names(L.raw.users, (u) => `${u.full_name} · ${u.email}`), req: 1 },
        { l: "Resource type", t: "select", o: [["incident", "Incident"], ["region", "Region"], ["organization", "Organization"], ["mission", "Mission"]], req: 1 },
        { l: "Resource", t: "select", o: [], req: 1, h: "Select a resource type first." },
        { l: "Permission", t: "ltr", ph: "read_restricted", req: 1 },
        { l: "Expires on", t: "date" },
      ],
      resets: { 1: [2] },
      dependent: (vals) => ({
        2: { incident: names(L.raw.incidents, (i) => i.title), region: names(L.raw.regions), organization: names(L.raw.orgs), mission: names(L.raw.missions, (m) => m.title) }[vals[1]] || [],
      }),
    }),
    submit: async (v) => {
      await api("/scope-grants", {
        method: "POST",
        body: { subject_user_id: v[0], resource_type: v[1], resource_id: v[2], permission: v[3], expires_at: v[4] ? iso(v[4] + "T23:59") : null },
      });
      return { ok: "Scope grant issued", to: "/admin/scope-grants" };
    },
  },

  D18: {
    load: ({ L }) => ({
      fields: [
        { l: "User", t: "select", o: names(L.raw.users, (u) => `${u.full_name} · ${u.email}`), req: 1 },
        { l: "Organization", t: "select", o: names(L.raw.orgs), req: 1 },
        { l: "Region", t: "select", o: names(L.raw.regions), req: 1 },
        { l: "Role", t: "select", o: ROLES, req: 1 },
      ],
      values: ["", "", "", "reporter"],
    }),
    submit: async (v) => {
      await api("/memberships", { method: "POST", body: { user_id: v[0], organization_id: v[1], region_id: v[2], org_role: v[3], status: "active" } });
      return { ok: "Membership added", to: "/admin/memberships" };
    },
  },

  D22: {
    load: () => ({
      fields: [
        { l: "Email address", t: "ltr", ph: "user@organization.org", req: 1 },
        { l: "Full name", t: "text", req: 1 },
        { l: "Phone number (optional)", t: "ltr" },
        { l: "Initial password", t: "pass", req: 1, h: "8 to 72 UTF-8 bytes." },
      ],
      values: ["", "", "", ""],
    }),
    submit: async (v) => {
      const u = await api("/users", { method: "POST", body: { email: v[0].trim(), full_name: v[1].trim(), phone: v[2].trim() || null, password: v[3] } });
      return { ok: `User ${u.full_name} created`, to: `/admin/users/${u.id}` };
    },
  },

  D23: {
    load: () => ({
      fields: [
        { l: "Role name", t: "ltr", ph: "auditor", req: 1 },
        { l: "Description", t: "area" },
      ],
    }),
    submit: async (v) => {
      await api("/roles", { method: "POST", body: { name: v[0].trim(), description: v[1].trim() || null } });
      return { ok: "Global role created", to: "/admin/roles" };
    },
  },

  D24: {
    load: ({ L }) => ({
      fields: [
        { l: "Device identifier", t: "ltr", ph: "gateway-gz-2", req: 1 },
        { l: "Device role", t: "select", o: pairs(AR.dvr), req: 1 },
        { l: "Organization", t: "select", o: names(L.raw.orgs) },
        { l: "Region", t: "select", o: names(L.raw.regions) },
        { l: "Active", t: "check" },
      ],
      values: ["", "gateway", "", "", "1"],
    }),
    submit: async (v) => {
      const dev = await api("/devices", {
        method: "POST",
        body: { device_identifier: v[0].trim(), device_role: v[1], organization_id: v[2] || null, region_id: v[3] || null, is_active: v[4] === "1" },
      });
      return { ok: "Device registered", to: `/admin/devices/${dev.id}` };
    },
  },

  D12: {
    load: async ({ params }) => ({
      meta: { id: params.id },
      fields: [
        { l: "Key ID (32-char hex)", t: "ltr", ph: "a41f09…", req: 1 },
        { l: "Purpose", t: "select", o: [["signing", "Signing"], ["encryption", "Encryption"]], req: 1 },
        { l: "Algorithm", t: "ltr", req: 1 },
        { l: "Public key (base64url)", t: "ltr", req: 1, h: "Public key material only. Never enter a private key." },
        { l: "Valid from", t: "datetime", req: 1 },
        { l: "Valid until", t: "datetime", req: 1 },
        { l: "Can transport relay", t: "check" },
        { l: "Can decrypt rescue", t: "check" },
      ],
      values: ["", "signing", "Ed25519", "", nowLocal(), "", "", ""],
    }),
    submit: async (v, m) => {
      await api(`/devices/${m.id}/credentials`, {
        method: "POST",
        body: { device_id: m.id, key_id: v[0].trim(), purpose: v[1], algorithm: v[2], public_key_bytes: v[3].trim(), valid_from: iso(v[4]), valid_until: iso(v[5]), can_transport_relay: v[6] === "1", can_decrypt_rescue: v[7] === "1", allowed_actions: [] },
      });
      return { ok: "Device credential registered", to: `/admin/devices/${m.id}` };
    },
  },

  D04: {
    load: ({ L }) => ({
      fields: [
        { l: "Email address", t: "ltr", ph: "invitee@organization.org", req: 1 },
        { l: "Organization", t: "select", o: names(L.raw.orgs), req: 1 },
        { l: "Region (optional)", t: "select", o: names(L.raw.regions) },
        { l: "Approved organization role", t: "select", o: ROLES, req: 1 },
        { l: "Expires on", t: "date", req: 1 },
      ],
      values: ["", "", "", "reporter", new Date(Date.now() + 7 * 864e5).toISOString().slice(0, 10)],
    }),
    submit: async (v) => {
      const inv = await api("/enrollment-invitations", {
        method: "POST",
        body: { email: v[0].trim(), organization_id: v[1], region_id: v[2] || null, approved_org_role: v[3], expires_at: iso(v[4] + "T23:59") },
      });
      return { ok: `Invitation created. Single-use token (share securely once): ${inv.token}`, to: "/admin/invitations" };
    },
  },

  D07: {
    load: ({ L }) => ({
      fields: [
        { l: "Organization name", t: "text", req: 1 },
        { l: "Slug", t: "ltr", ph: "al-amal-algiers", req: 1, h: "Lowercase ASCII letters, digits, and hyphens." },
        { l: "Organization type", t: "select", o: pairs(AR.oty), req: 1 },
        { l: "Primary region", t: "select", o: names(L.raw.regions) },
        { l: "Contact email", t: "ltr" },
        { l: "Contact phone", t: "ltr" },
        { l: "Description", t: "area" },
      ],
      values: ["", "", "ngo", "", "", "", ""],
    }),
    submit: async (v) => {
      await api("/organizations", {
        method: "POST",
        body: { name: v[0], slug: v[1], organization_type: v[2], primary_region_id: v[3] || null, contact_email: v[4] || null, contact_phone: v[5] || null, description: v[6] || null },
      });
      return { ok: "Organization registered", to: "/admin/organizations" };
    },
  },

  V01: {
    load: async ({ L, user }) => {
      const [a, quals, skills] = await Promise.all([
        api(`/volunteers/${user.id}/availability`).catch(() => null),
        page("/qualifications", { user_id: user.id, limit: 50 }),
        page("/skills", { limit: 100 }).catch(() => ({ items: [] })),
      ]);
      const skillNames = Object.fromEntries(skills.items.map((s) => [s.id, s.name]));
      const QVS = { pending: "Pending|info", verified: "Verified|ok", rejected: "Rejected|err", expired: "Expired|mute", revoked: "Revoked|mute" };
      return {
        fields: [
          { l: "Availability status", t: "select", o: pairs(AR.avl), req: 1 },
          { l: "Approximate region", t: "select", o: names(L.raw.regions) },
          { l: "Work area label", t: "text" },
          { l: "Has transport", t: "check" },
          { l: "Access constraints", t: "area" },
        ],
        values: [a?.availability_status || "available", a?.approx_region_id || "", a?.work_area_label || "", a?.has_transport ? "1" : "", a?.access_constraints || ""],
        secs: [
          {
            type: "table",
            t: "My Qualifications",
            cols: ["Skill / Credential", "Issuing Authority", "Valid Until", "Verification"],
            rows: quals.items.length
              ? quals.items.map((q) => [skillNames[q.skill_id] || q.credential_title, q.issuing_authority, q.valid_until ? day(q.valid_until) : "—", QVS[q.verification_status] || q.verification_status])
              : [["No qualifications recorded", "—", "—", "—"]],
          },
        ],
      };
    },
    submit: async (v, _m, env) => {
      await api("/volunteers/me", {
        method: "POST",
        body: { availability_status: v[0], approx_region_id: v[1] || null, work_area_label: v[2] || null, has_transport: v[3] === "1", access_constraints: v[4] || null },
      });
      return { ok: "Availability updated", to: "/tasks" };
    },
  },
};

export const hasLiveForm = (id) => id in FORMS;
