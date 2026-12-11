import { useCallback, useEffect, useRef, useState } from "react";
import { api, page, ApiError } from "./client.js";
import { ARL as AR, lookups, resetLookups, when, day, who } from "./live.js";
import { DETAIL_OPS } from "./detail_ops.js";

// Live detail builders fetching real API records and nested operational lists.
const lab = (m, k) => (m[k] || k).split("|")[0];
const tone = (m, k) => m[k] || k;
const num = (n) => (n === null || n === undefined ? "—" : String(n));
const short = (id) => String(id).slice(0, 8);
const EVID = {
  signed_handoff_note: "Signed Handoff Note",
  recipient_attestation: "Recipient Attestation",
  receipt_number: "Receipt Number",
  signed_sheet: "Signed Handoff Sheet",
};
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
      title: `Report Details · ${short(r.id)}`,
      kv: KV([
        ["Reference", `${short(r.id)}|ltr`],
        ["Status", tone(AR.ver, r.verification_status)],
        ["Category", lab(AR.cat, r.reported_category)],
        ["Urgency (reported)", lab(AR.pri, r.reported_urgency)],
        ["Reported quantity", r.reported_quantity == null ? "Unknown" : String(r.reported_quantity)],
        ["Source", lab(AR.src, r.source_type)],
        ["Incident", L.incident[r.incident_id] || "—"],
        ["Region", L.region[r.region_id] || "—"],
        ["Observed at", when(r.observed_at)],
        ["Recorded at", when(r.recorded_at)],
        r.review_reason && ["Review rationale", r.review_reason],
      ]),
      secs: [
        {
          type: "table",
          t: "Incident Link History",
          cols: ["From", "To", "Reason", "Timestamp"],
          rows: links.items.length
            ? links.items.map((l) => [L.incident[l.previous_incident_id] || "—", L.incident[l.new_incident_id] || "—", l.reason || "—", when(l.linked_at)])
            : [["—", "—", "No link changes", "—"]],
        },
        restricted
          ? {
              type: "table",
              t: "Restricted Location & Notes",
              cols: ["Location", "Notes"],
              rows: [[restricted.location_text || "—", restricted.notes || "—"]],
            }
          : {
              type: "text",
              t: "Restricted Location & Notes",
              b: "Your active role or scope grant does not authorize reading restricted location details for this report.",
            },
      ],
      acts: r.verification_status === "reported"
        ? [
            {
              l: "Review report",
              k: "p",
              roles: ["aso", "crd"],
              dlg: {
                t: "Review Field Report",
                b: "Choose a verification decision and enter a reason. Submitters cannot review their own report.",
                ok: "Save decision",
                opts: ["Verify", "Reject"],
                reason: 1,
                reasonRequired: 1,
                run: async ({ optionIndex, reason }) => {
                  await api(`/reports/${id}/review`, {
                    method: "POST",
                    body: { expected_version: r.row_version, verification_status: optionIndex === 0 ? "verified" : "rejected", review_reason: reason },
                  });
                  c.tip("Review decision saved");
                  c.reload();
                },
              },
            },
            { l: "Create need from report", k: "s", roles: ["aso"], path: `/reports/${id}/need` },
          ]
        : [{ l: "Create need from report", k: "s", roles: ["aso"], path: `/reports/${id}/need` }],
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
      kv: KV([
        ["Incident", i.title],
        ["Severity", tone(AR.sev, i.severity)],
        ["Status", tone(AR.ist, i.status)],
        ["Hazard type", i.hazard_type || "—"],
        ["Region", L.region[i.region_id] || "—"],
        ["Started", day(i.started_at)],
        i.resolved_at && ["Resolved", day(i.resolved_at)],
      ]),
      secs: [
        {
          type: "table",
          t: "Linked Field Reports",
          cols: ["Reference", "Category", "Status"],
          rows: reports.items.length
            ? reports.items.map((r) => [`${short(r.id)}|ltr`, lab(AR.cat, r.reported_category), tone(AR.ver, r.verification_status)])
            : [["—", "No linked reports", "—"]],
        },
        {
          type: "table",
          t: "Humanitarian Needs",
          cols: ["Item / Scope", "Required", "Confirmed", "Fulfillment"],
          rows: needs.items.length
            ? needs.items.map((n) => [(n.item_id && L.item[n.item_id]) || n.service_scope || lab(AR.cat, n.category), num(n.required_quantity), num(n.confirmed_quantity), tone(AR.ful, n.fulfillment_status)])
            : [["—", "—", "—", "No needs logged"]],
        },
        {
          type: "table",
          t: "Missions",
          cols: ["Mission", "Type", "Status"],
          rows: missions.items.length
            ? missions.items.map((m) => [m.title, lab(AR.mty, m.mission_type), tone(AR.mst, m.status)])
            : [["—", "—", "No missions"]],
        },
      ],
    };
  },

  S06: async (id, c) => {
    const { L } = c;
    const [n, revs] = await Promise.all([api(`/needs/${id}`), page(`/needs/${id}/revisions`, { limit: 20 }).catch(() => ({ items: [] }))]);
    const req = n.required_quantity;
    const remaining = req == null ? null : Math.max(0, req - n.confirmed_quantity);
    const uncovered = remaining == null ? null : Math.max(0, remaining - n.allocated_quantity - n.pledged_quantity);
    const name = (n.item_id && L.item[n.item_id]) || n.service_scope || lab(AR.cat, n.category);
    return {
      title: `Need Details · ${name}`,
      kv: KV([
        ["Item / Service", name],
        ["Priority", lab(AR.pri, n.priority)],
        ["Verification", tone(AR.ver, n.verification_status)],
        ["Fulfillment", tone(AR.ful, n.fulfillment_status)],
        ["Incident", L.incident[n.incident_id] || "—"],
        ["Region", L.region[n.region_id] || "—"],
        n.reconciliation_hold && ["Reconciliation hold", "Active|warn"],
      ]),
      secs: [
        {
          type: "table",
          t: "Separated Quantities",
          cols: ["Metric", "Quantity"],
          rows: [
            ["Required target", num(req)],
            ["Confirmed delivered", num(n.confirmed_quantity)],
            ["Allocated (pending delivery)", num(n.allocated_quantity)],
            ["Active public pledges (unreceived)", num(n.pledged_quantity)],
            ["Remaining target", num(remaining)],
            ["Uncovered gap", num(uncovered)],
          ],
        },
        {
          type: "table",
          t: "Revision History",
          cols: ["#", "Target", "Priority", "Rationale"],
          rows: revs.items.length
            ? revs.items.map((r) => [String(r.revision_number), num(r.target_quantity), lab(AR.pri, r.priority), r.rationale])
            : [["—", "—", "—", "No revisions"]],
        },
      ],
      note: "Donation receipts replenish warehouse stock; only verified deliveries reduce remaining humanitarian demand.",
      acts: [
        { l: "Add revision", k: "p", roles: ["aso", "crd"], path: `/needs/${id}/revise` },
        { l: "Create mission", k: "s", roles: ["aso", "crd"], path: "/missions/new" },
      ],
    };
  },

  S09: async (id, c) => {
    const { L } = c;
    const [l, mv] = await Promise.all([api(`/lots/${id}`), page("/stock/movements", { lot_id: id, limit: 10 }).catch(() => ({ items: [] }))]);
    const COND = { new: "New", good: "Good", fair: "Fair", damaged: "Damaged", quarantined: "Quarantined", expired: "Expired" };
    const ELIG = { eligible: "Eligible|ok", quarantined: "Quarantined|warn", expired: "Expired|err", depleted: "Depleted|mute" };
    return {
      title: `Lot Details · ${l.batch_code}`,
      kv: KV([
        ["Item", L.item[l.item_id] || "—"],
        ["Batch Code", `${l.batch_code}|ltr`],
        ["Condition", COND[l.condition] || l.condition],
        ["Eligibility", tone(ELIG, l.eligibility_status)],
        ["Expiry Date", l.expiry_date ? day(l.expiry_date) : "—"],
        ["Received", when(l.received_at)],
      ]),
      secs: [
        {
          type: "table",
          t: "Recent Movements",
          cols: ["Type", "Quantity", "Reason", "Timestamp"],
          rows: mv.items.length
            ? mv.items.map((m) => [lab(AR.mov, m.movement_type), `${m.quantity > 0 ? "+" : ""}${m.quantity}`, m.reason, when(m.occurred_at)])
            : [["—", "—", "No movements", "—"]],
        },
      ],
      acts: [
        {
          l: "Update eligibility",
          k: "s",
          roles: ["aso"],
          dlg: {
            t: "Change Lot Eligibility",
            b: "Marking a lot quarantined or expired prevents it from being reserved in new allocations.",
            ok: "Confirm",
            opts: ["Eligible", "Quarantined", "Expired"],
            run: async ({ optionIndex }) => {
              await api(`/lots/${id}`, { method: "PATCH", body: { eligibility_status: ["eligible", "quarantined", "expired"][optionIndex] } });
              c.tip("Lot eligibility updated");
              c.reload();
            },
          },
        },
      ],
    };
  },

  S17: async (id, c) => {
    const { L } = c;
    const [m, allocs, asg] = await Promise.all([
      api(`/missions/${id}`),
      page(`/missions/${id}/allocations`, { limit: 50 }).catch(() => ({ items: [] })),
      page(`/missions/${id}/assignments`, { limit: 50 }).catch(() => ({ items: [] })),
    ]);
    const needs = Object.fromEntries(
      await Promise.all([...new Set(allocs.items.map((a) => a.need_id))].map((nid) => api(`/needs/${nid}`).then((n) => [nid, n]).catch(() => [nid, null]))),
    );
    const itemOf = (a) => {
      const n = needs[a.need_id];
      return (n?.item_id && L.item[n.item_id]) || n?.service_scope || "—";
    };
    const ALST = { reserved: "Reserved|warn", dispatched: "Dispatched|info", partially_confirmed: "Partially Confirmed|info", confirmed: "Confirmed|ok", released: "Released|mute", cancelled: "Cancelled|mute" };
    const open = !["completed", "failed", "cancelled"].includes(m.status);
    return {
      title: m.title,
      kv: KV([
        ["Type", lab(AR.mty, m.mission_type)],
        ["Status", tone(AR.mst, m.status)],
        ["Deadline", when(m.deadline_at)],
        ["Incident", L.incident[m.incident_id] || "—"],
        ["Organization", L.org[m.organization_id] || "—"],
        ["Region", L.region[m.region_id] || "—"],
        m.emergency_service_scope && ["Service scope", m.emergency_service_scope],
      ]),
      secs: [
        {
          type: "table",
          t: "Allocations",
          cols: ["Item", "Reserved", "Dispatched", "Confirmed", "Status"],
          rows: allocs.items.length
            ? allocs.items.map((a) => [itemOf(a), String(a.reserved_quantity), String(a.dispatched_quantity), String(a.confirmed_quantity), tone(ALST, a.status)])
            : [["No allocations yet", "—", "—", "—", "—"]],
        },
        {
          type: "table",
          t: "Assigned Team",
          cols: ["Volunteer", "Role", "Status"],
          rows: asg.items.length
            ? asg.items.map((a) => [who(L, a.user_id).split("|")[0], a.role_in_mission || "—", tone(AR.asg, a.status)])
            : [["No assignments yet", "—", "—"]],
        },
        {
          type: "text",
          t: "Eligible Candidates",
          b: "Volunteers matching verified qualifications and availability appear with freshness timestamps.",
          a: ["View candidates", null, `/missions/${id}/candidates`],
        },
      ],
      acts: open
        ? [
            { l: "Allocate stock", k: "p", roles: ["aso", "crd"], path: `/missions/${id}/allocate` },
            { l: "Offer assignment", k: "s", roles: ["aso", "crd"], path: `/missions/${id}/assign` },
            ...allocs.items
              .filter((a) => a.reserved_quantity > a.dispatched_quantity && ["reserved", "dispatched", "partially_confirmed"].includes(a.status))
              .map((a) => ({
                l: `Dispatch · ${itemOf(a)}`,
                k: "s",
                roles: ["aso", "crd"],
                dlg: {
                  t: "Dispatch Allocation",
                  b: `Remaining undispatched reserved balance: ${a.reserved_quantity - a.dispatched_quantity}. Custody moves from stock to the mission.`,
                  ok: "Confirm dispatch",
                  qty: 1,
                  qtyDefault: a.reserved_quantity - a.dispatched_quantity,
                  reason: 1,
                  reasonRequired: 1,
                  run: async ({ quantity, reason }) => {
                    await api(`/allocations/${a.id}/dispatch`, { method: "POST", body: { expected_version: a.row_version, quantity, reason } });
                    c.tip("Allocation dispatched");
                    c.reload();
                  },
                },
              })),
            {
              l: "Mission action",
              k: "s",
              roles: ["aso", "crd"],
              dlg: {
                t: "Mission Lifecycle Action",
                b: "Choose the transition and provide an operational reason.",
                ok: "Confirm",
                opts: ["Start", "Complete", "Fail", "Cancel"],
                reason: 1,
                run: async ({ optionIndex, reason }) => {
                  await api(`/missions/${id}/actions`, {
                    method: "POST",
                    body: { action: ["start", "complete", "fail", "cancel"][optionIndex], expected_version: m.row_version, reason: reason || null },
                  });
                  c.tip("Mission updated");
                  c.reload();
                },
              },
            },
          ]
        : [],
    };
  },

  V03: async (id, c) => {
    const { L } = c;
    const a = await api(`/assignments/${id}`);
    const m = await api(`/missions/${a.mission_id}`).catch(() => null);
    const allocs = await page(`/missions/${a.mission_id}/allocations`, { limit: 50 }).catch(() => ({ items: [] }));
    const needs = Object.fromEntries(
      await Promise.all([...new Set(allocs.items.map((x) => x.need_id))].map((nid) => api(`/needs/${nid}`).then((n) => [nid, n]).catch(() => [nid, null]))),
    );
    const itemOf = (x) => {
      const n = needs[x.need_id];
      return (n?.item_id && L.item[n.item_id]) || n?.service_scope || "—";
    };
    return {
      title: m?.title || `Assignment ${short(a.mission_id)}`,
      kv: KV([
        ["Mission", m?.title || "—"],
        ["Role", a.role_in_mission || "—"],
        ["Deadline", m ? when(m.deadline_at) : "—"],
        ["Status", tone(AR.asg, a.status)],
        ["Offered at", when(a.offered_at)],
        a.responded_at && ["Responded at", when(a.responded_at)],
      ]),
      secs: [
        {
          type: "table",
          t: "Mission Dispatched Quantities",
          cols: ["Item", "Dispatched", "Confirmed"],
          rows: allocs.items.length
            ? allocs.items.map((x) => [itemOf(x), String(x.dispatched_quantity), String(x.confirmed_quantity)])
            : [["No visible allocations", "—", "—"]],
        },
        {
          type: "text",
          t: "Completion Requirements",
          b: "Deliver assigned units and record the handoff reference. Signed delivery notes or receipt numbers are accepted; photographs are not required.",
        },
      ],
      acts: a.status === "offered"
        ? [
            {
              l: "Accept assignment",
              k: "p",
              dlg: {
                t: "Accept Mission Assignment?",
                b: "The backend re-checks your verified qualifications and availability upon acceptance.",
                ok: "Accept",
                run: async () => {
                  await api(`/assignments/${id}/respond`, { method: "POST", body: { expected_version: a.row_version, status: "accepted" } });
                  c.tip("Assignment accepted");
                  c.reload();
                },
              },
            },
            {
              l: "Decline",
              k: "s",
              dlg: {
                t: "Decline Assignment",
                b: "Optionally provide a note.",
                ok: "Decline",
                reason: 1,
                reasonLabel: "Note",
                run: async ({ reason }) => {
                  await api(`/assignments/${id}/respond`, { method: "POST", body: { expected_version: a.row_version, status: "declined", notes: reason || null } });
                  c.tip("Assignment declined");
                  c.reload();
                },
              },
            },
          ]
        : a.status === "accepted"
          ? [{ l: "Submit delivery report", k: "p", path: `/tasks/${id}/delivery` }]
          : [],
    };
  },

  S20: async (id, c) => {
    const { L } = c;
    const d = await api(`/deliveries/${id}`);
    const allocs = Object.fromEntries(
      await Promise.all(d.lines.map((l) => api(`/allocations/${l.allocation_id}`).then((a) => [l.allocation_id, a]).catch(() => [l.allocation_id, null]))),
    );
    const needs = Object.fromEntries(
      await Promise.all([...new Set(Object.values(allocs).filter(Boolean).map((a) => a.need_id))].map((nid) => api(`/needs/${nid}`).then((n) => [nid, n]).catch(() => [nid, null]))),
    );
    const itemOf = (aid) => {
      const n = needs[allocs[aid]?.need_id];
      return (n?.item_id && L.item[n.item_id]) || n?.service_scope || `Allocation ${short(aid)}`;
    };
    const pending = d.review_status === "reported";
    return {
      title: `Delivery Review · ${d.handoff_reference}`,
      kv: KV([
        ["Mission", L.mission[d.mission_id] || "—"],
        ["Handoff Ref", `${d.handoff_reference}|ltr`],
        ["Reported By", who(L, d.reported_by_id)],
        ["Status", tone(AR.dly, d.review_status)],
        ["Evidence", EVID[d.evidence_type] || d.evidence_type],
        d.evidence_ref && ["Evidence Ref", `${d.evidence_ref}|ltr`],
        d.delivered_at && ["Delivered at", when(d.delivered_at)],
        d.review_reason && ["Review rationale", d.review_reason],
      ]),
      secs: [
        {
          type: "table",
          t: "Delivery Lines",
          cols: ["Allocation", "Dispatched", "Reported", "Confirmed"],
          rows: d.lines.map((l) => [itemOf(l.allocation_id), num(allocs[l.allocation_id]?.dispatched_quantity), String(l.reported_quantity), l.confirmed_quantity == null ? "—" : String(l.confirmed_quantity)]),
        },
        {
          type: "text",
          t: d.review_status === "verified" ? "Verified" : d.review_status === "rejected" ? "Rejected" : "Awaiting independent verification",
          b: d.review_status === "verified"
            ? "Need fulfillment and custody ledger updated with confirmed quantities."
            : d.review_status === "rejected"
              ? "Observation preserved in audit history without mutating need progress."
              : "Delivery reported and awaiting independent review.",
        },
      ],
      acts: pending
        ? [
            {
              l: "Confirm delivery",
              k: "p",
              roles: ["aso", "crd"],
              dlg: {
                t: "Confirm Delivery",
                b: "Enter confirmed quantities per line (cannot exceed reported or dispatched quantities; reporter cannot confirm own delivery).",
                ok: "Confirm",
                reason: 1,
                reasonRequired: 1,
                lines: d.lines.map((l) => ({
                  id: l.allocation_id,
                  label: itemOf(l.allocation_id),
                  max: Math.min(l.reported_quantity, allocs[l.allocation_id]?.dispatched_quantity ?? l.reported_quantity),
                  value: l.reported_quantity,
                })),
                run: async ({ lines, reason }) => {
                  await api(`/deliveries/${id}/review`, {
                    method: "POST",
                    body: { expected_version: d.row_version, review_status: "verified", reason, lines: d.lines.map((l) => ({ allocation_id: l.allocation_id, quantity: lines[l.allocation_id] ?? 0 })) },
                  });
                  c.tip("Delivery confirmed and need updated");
                  c.reload();
                },
              },
            },
            {
              l: "Reject report",
              k: "d",
              roles: ["aso", "crd"],
              dlg: {
                t: "Reject Delivery Report",
                b: "Provide a reason. The report stays recorded without updating need totals.",
                ok: "Reject",
                danger: 1,
                reason: 1,
                reasonRequired: 1,
                run: async ({ reason }) => {
                  await api(`/deliveries/${id}/review`, { method: "POST", body: { expected_version: d.row_version, review_status: "rejected", reason, lines: [] } });
                  c.tip("Delivery report rejected");
                  c.reload();
                },
              },
            },
          ]
        : [],
    };
  },
};

Object.assign(DETAIL, DETAIL_OPS);
export const hasLiveDetail = (id) => id in DETAIL;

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
