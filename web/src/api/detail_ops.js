import { api, page } from "./client.js";
import { ARL as AR, when, day } from "./live.js";

// Live detail builders for coordinator, administrator, collection point, and transfer screens.
const lab = (m, k) => (m[k] || k).split("|")[0];
const tone = (m, k) => m[k] || k;
const num = (n) => (n === null || n === undefined ? "—" : String(n));
const short = (id) => String(id).slice(0, 8);
const KV = (rows) => rows.filter(Boolean);
const items = (p) => (Array.isArray(p) ? p : p?.items ?? []);

const EVT = { SOS: "SOS Request", ACK: "Acknowledgement", STATUS: "Status", CANCEL: "Cancellation", REVISION: "Revision" };
const DISP = { accepted: "Accepted|ok", duplicate: "Duplicate|mute", conflict: "Conflict|err", rejected: "Rejected|warn" };
const SIGN = { pending: "Pending signature|warn", signed: "Signed|ok", failed: "Signing failed|err" };
const ASSET = { signed_field_report: "Signed Field Report", recipient_attestation: "Recipient Attestation", receipt_number: "Receipt Number" };
const RES_LABEL = {
  under_review: "Under review",
  retained: "Retain both claims",
  linked: "Link records",
  confirmed: "Confirm",
  rejected: "Reject",
  resolved: "Resolve",
};
const RES_KEYS = Object.keys(RES_LABEL);
const TST = AR.tst;

const ctxDone = (c, msg) => { c.tip(msg); c.reload(); };

export const DETAIL_OPS = {
  S27: async (id, c) => {
    const { L } = c;
    const cp = await api(`/collection-points/${id}`);
    const acts = [];
    if (!cp.is_verified) {
      acts.push({
        l: "Verify collection point",
        k: "p",
        roles: ["aso", "adm"],
        dlg: {
          t: "Verify Collection Point?",
          b: "Verified collection points under verified organizations appear on public donor offers.",
          ok: "Verify",
          run: async () => { await api(`/collection-points/${id}`, { method: "PATCH", body: { is_verified: true } }); ctxDone(c, "Collection point verified"); },
        },
      });
    }
    acts.push({
      l: "Update operating status",
      k: "s",
      roles: ["aso", "adm"],
      dlg: {
        t: "Collection Point Status",
        b: "Update public operating status for intake planning.",
        ok: "Save",
        opts: ["Active", "Temporarily Closed", "Closed"],
        run: async ({ optionIndex }) => {
          await api(`/collection-points/${id}`, { method: "PATCH", body: { status: ["active", "temporarily_closed", "closed"][optionIndex] } });
          ctxDone(c, "Collection point status updated");
        },
      },
    });
    return {
      title: cp.name,
      kv: KV([
        ["Name", cp.name],
        ["Organization", L.org[cp.organization_id] || "—"],
        ["Region", L.region[cp.region_id] || "—"],
        ["Status", tone(AR.cps, cp.status)],
        ["Verification", cp.is_verified ? "Verified|ok" : "Pending verification|mute"],
        ["Capacity", num(cp.max_capacity_units)],
        ["Hours", cp.operating_hours || "—"],
        cp.public_address && ["Public Address", cp.public_address],
      ]),
      secs: [
        {
          type: "text",
          t: "Handling Instructions",
          b: cp.handling_instructions || "No special handling instructions recorded.",
        },
      ],
      acts,
    };
  },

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
      title: `SOS Request · ${String(s.request_id).slice(0, 10)}`,
      kv: KV([
        ["Request ID", `${String(s.request_id).slice(0, 12)}|ltr`],
        ["Lifecycle", tone(AR.sos, s.lifecycle_status)],
        ["Region", L.region[s.region_id] || "—"],
        ["Incident", L.incident[s.incident_id] || "—"],
        ["First Originated", when(s.first_originated_at)],
        ["Last Event", when(s.last_event_at)],
        ["Latest Applied Rev", String(s.latest_applied_revision)],
        s.closure_watermark != null && ["Closure Watermark", String(s.closure_watermark)],
      ]),
      secs: [
        {
          type: "table",
          t: "Received Message Events",
          cols: ["Kind", "Rev", "Issued", "Received", "Disposition"],
          rows: ev.items.length
            ? ev.items.map((e) => [EVT[e.kind] || e.kind, String(e.revision), when(e.issued_at), when(e.received_at), tone(DISP, e.disposition)])
            : [["—", "—", "—", "—", "No events"]],
        },
        {
          type: "table",
          t: "Platform Status Intents",
          cols: ["Position", "Status Code", "Signature Status"],
          rows: si.items.length
            ? si.items.map((i) => [String(i.stream_position), String(i.status_code), tone(SIGN, i.signing_status)])
            : [["—", "No status intents yet", "—"]],
        },
        {
          type: "table",
          t: "Conflicts",
          cols: ["Type", "Status", "Detected"],
          rows: conf.items.length
            ? conf.items.map((x) => [lab(AR.cft, x.conflict_type), tone(AR.crs, x.resolution_status), when(x.detected_at)])
            : [["—", "No conflicts", "—"]],
        },
        {
          type: "table",
          t: "Provisional Rescue Evidence",
          cols: ["Type", "Note", "Review Status"],
          rows: evd.items.length
            ? evd.items.map((x) => [x.evidence_type, x.evidence_note || "—", tone(AR.evr, x.review_status)])
            : [["—", "No rescue evidence", "—"]],
        },
        {
          type: "table",
          t: "Service Outcomes",
          cols: ["Evidence", "Review Status", "Confirmed"],
          rows: mine.length
            ? mine.map((o) => [ASSET[o.evidence_type] || o.evidence_type, tone(AR.evr, o.review_status), when(o.confirmed_at)])
            : [["—", "No service outcomes", "—"]],
        },
        {
          type: "text",
          t: "Status Authority",
          b: "Relay receipts and local rescue claims are provisional evidence only. Platform SOS closure requires an independent verified ServiceOutcome.",
        },
      ],
      acts: [
        { l: "Review rescue evidence", k: "p", roles: ["crd", "aso"], path: "/rescue-evidence" },
        { l: "Record service outcome", k: "s", roles: ["crd", "aso"], path: `/outcomes/new?sos=${id}` },
        ...mine.filter((o) => o.review_status === "reported").map((o) => ({
          l: `Review outcome · ${ASSET[o.evidence_type] || o.evidence_type}`,
          k: "s",
          roles: ["crd"],
          dlg: {
            t: "Review Service Outcome",
            b: "The submitter cannot review their own outcome. Approval closes the SOS request via platform authority.",
            ok: "Save",
            opts: ["Approve", "Reject"],
            reason: 1,
            run: async ({ optionIndex, reason }) => {
              await api(`/service-outcomes/${o.id}/review`, {
                method: "POST",
                body: { review_status: optionIndex === 0 ? "verified" : "rejected", reason: reason || null },
              });
              ctxDone(c, "Service outcome reviewed");
            },
          },
        })),
      ],
    };
  },

  C06: async (id) => {
    const b = await api(`/offline/sync-batches/${id}`);
    return {
      title: `Sync Batch · ${String(b.batch_id).slice(0, 10)}`,
      kv: KV([
        ["Batch ID", `${String(b.batch_id).slice(0, 12)}|ltr`],
        ["Gateway", `${short(b.gateway_device_id)}|ltr`],
        ["Uploaded", when(b.uploaded_at)],
        ["Total Items", String(b.item_count)],
        ["Accepted", String(b.accepted_count)],
        ["Duplicates", String(b.duplicate_count)],
        ["Conflicts", String(b.conflict_count)],
        ["Rejected", String(b.rejected_count)],
      ]),
      secs: [
        {
          type: "table",
          t: "Item Outcomes",
          cols: ["#", "Event ID", "Disposition", "Rejection Code"],
          rows: (b.items || []).length
            ? b.items.map((i) => [String(i.item_index), i.message_event_id ? `${String(i.message_event_id).slice(0, 8)}|ltr` : "—", tone(DISP, i.disposition), i.rejection_code ? `${i.rejection_code}|ltr` : "—"])
            : [["—", "—", "No batch items", "—"]],
        },
      ],
    };
  },

  C09: async (id, c) => {
    const x = await api(`/conflicts/${id}`);
    const open = ["open", "under_review"].includes(x.resolution_status);
    return {
      title: `Conflict Decision · ${lab(AR.cft, x.conflict_type)}`,
      kv: KV([
        ["Conflict Type", lab(AR.cft, x.conflict_type)],
        ["Status", tone(AR.crs, x.resolution_status)],
        ["SOS ID", `${String(x.sos_request_id).slice(0, 12)}|ltr`],
        ["Detected", when(x.detected_at)],
        x.resolved_at && ["Resolved", when(x.resolved_at)],
        x.resolution_notes && ["Resolution Notes", x.resolution_notes],
      ]),
      secs: [
        {
          type: "text",
          t: "Evidence Preservation",
          b: "No conflicting claim is deleted. Underlying signed events remain preserved with original provenance and timestamps.",
        },
      ],
      acts: open
        ? [
            {
              l: "Record decision",
              k: "p",
              roles: ["crd", "aso"],
              dlg: {
                t: "Resolve Offline Conflict",
                b: "Choose the resolution decision and provide required audit notes.",
                ok: "Save decision",
                opts: RES_KEYS.map((k) => RES_LABEL[k]),
                reason: 1,
                reasonRequired: 1,
                reasonLabel: "Resolution notes",
                run: async ({ optionIndex, reason }) => {
                  await api(`/conflicts/${id}/decisions`, { method: "POST", body: { resolution_status: RES_KEYS[optionIndex], resolution_notes: reason } });
                  ctxDone(c, "Conflict decision saved");
                },
              },
            },
          ]
        : [],
    };
  },

  C12: async (id, c) => {
    const e = await api(`/offline/rescue-evidence/${id}`);
    return {
      title: "Rescue Evidence Review",
      kv: KV([
        ["SOS ID", `${String(e.sos_request_id).slice(0, 12)}|ltr`],
        ["Evidence Type", e.evidence_type],
        ["Note", e.evidence_note || "—"],
        ["Device", `${short(e.rescue_device_id)}|ltr`],
        ["Status", tone(AR.evr, e.review_status)],
        ["Recorded", when(e.created_at)],
        e.reviewed_at && ["Reviewed", when(e.reviewed_at)],
      ]),
      secs: [
        {
          type: "text",
          t: "Provisional Offline Claim",
          b: "Verifying rescue evidence accepts the field observation as reviewed evidence without closing the SOS request or modifying inventory.",
        },
      ],
      acts: e.review_status === "reported"
        ? [
            {
              l: "Review evidence",
              k: "p",
              roles: ["crd", "aso"],
              dlg: {
                t: "Review Rescue Evidence",
                b: "Choose verification outcome for this offline rescue claim.",
                ok: "Save",
                opts: ["Verify", "Reject"],
                run: async ({ optionIndex }) => {
                  await api(`/offline/rescue-evidence/${id}/review`, { method: "POST", body: { review_status: optionIndex === 0 ? "verified" : "rejected" } });
                  ctxDone(c, "Rescue evidence reviewed");
                },
              },
            },
          ]
        : [],
    };
  },

  D02: async (id, c) => {
    const { L } = c;
    const [u, ms, userRoles, allRoles] = await Promise.all([
      api(`/users/${id}`),
      page("/memberships", { user_id: id, limit: 50 }).catch(() => ({ items: [] })),
      api(`/users/${id}/roles`).catch(() => []),
      page("/roles", { limit: 50 }).catch(() => ({ items: [] })),
    ]);
    const assigned = items(userRoles);
    const assignedIds = new Set(assigned.map((r) => r.role_id));
    const availableRoles = allRoles.items.filter((r) => !assignedIds.has(r.id));

    return {
      title: u.full_name,
      kv: KV([
        ["Full Name", u.full_name],
        ["Email", `${u.email}|ltr`],
        ["Status", u.is_active ? "Active|ok" : "Suspended|warn"],
        ["Verified", u.is_verified ? "Verified|ok" : "Unverified|info"],
        ["Last Login", when(u.last_login_at)],
        ["Global Roles", assigned.map((r) => r.role?.name).filter(Boolean).join(", ") || "None"],
      ]),
      secs: [
        {
          type: "table",
          t: "Organization Memberships",
          cols: ["Organization", "Region", "Role", "Status"],
          rows: ms.items.length
            ? ms.items.map((m) => [L.org[m.organization_id] || "—", L.region[m.region_id] || "—", lab(AR.role, m.org_role), tone(AR.mem, m.status)])
            : [["—", "—", "No memberships", "—"]],
        },
      ],
      acts: [
        {
          l: u.is_active ? "Suspend account" : "Activate account",
          k: u.is_active ? "d" : "p",
          roles: ["adm"],
          dlg: {
            t: u.is_active ? "Suspend User Account?" : "Activate User Account?",
            b: u.is_active ? "Revokes all active sessions immediately while keeping membership history intact." : "Allows this user to sign in again.",
            ok: u.is_active ? "Suspend" : "Activate",
            danger: u.is_active ? 1 : 0,
            cancel: u.is_active ? "Keep active" : "Cancel",
            run: async () => {
              await api(`/users/${id}`, { method: "PATCH", body: { expected_version: u.row_version, is_active: !u.is_active } });
              ctxDone(c, "Account updated");
            },
          },
        },
        ...(availableRoles.length
          ? [
              {
                l: "Assign global role",
                k: "s",
                roles: ["adm"],
                dlg: {
                  t: "Assign Global Role",
                  b: "Select a platform role to grant.",
                  ok: "Assign role",
                  opts: availableRoles.map((r) => r.name),
                  run: async ({ optionIndex }) => {
                    await api(`/users/${id}/roles`, { method: "POST", body: { role_id: availableRoles[optionIndex].id } });
                    ctxDone(c, "Global role assigned");
                  },
                },
              },
            ]
          : []),
        ...(assigned.length
          ? [
              {
                l: "Remove global role",
                k: "d",
                roles: ["adm"],
                dlg: {
                  t: "Remove Global Role",
                  b: "Select the global role to revoke from this user.",
                  ok: "Remove role",
                  danger: 1,
                  opts: assigned.map((r) => r.role?.name || r.role_id),
                  run: async ({ optionIndex }) => {
                    await api(`/users/${id}/roles/${assigned[optionIndex].role_id}`, { method: "DELETE" });
                    ctxDone(c, "Global role removed");
                  },
                },
              },
            ]
          : []),
      ],
    };
  },

  D11: async (id, c) => {
    const { L } = c;
    const [d, cr] = await Promise.all([api(`/devices/${id}`), page(`/devices/${id}/credentials`, { limit: 20 }).catch(() => ({ items: [] }))]);
    return {
      title: `Device ${d.device_identifier}`,
      kv: KV([
        ["Identifier", `${d.device_identifier}|ltr`],
        ["Role", lab(AR.dvr, d.device_role)],
        ["Organization", L.org[d.organization_id] || "—"],
        ["Region", L.region[d.region_id] || "—"],
        ["Status", d.is_active ? "Active|ok" : "Inactive|mute"],
        ["Last Seen", when(d.last_seen_at)],
      ]),
      secs: [
        {
          type: "table",
          t: "Public Credentials (No Private Keys)",
          cols: ["Purpose", "Algorithm", "Valid From", "Valid Until", "Status"],
          rows: cr.items.length
            ? cr.items.map((k) => [k.purpose === "signing" ? "Signing" : "Encryption", k.algorithm, day(k.valid_from), day(k.valid_until), k.is_revoked ? "Revoked|err" : "Active|ok"])
            : [["—", "—", "—", "—", "No credentials registered"]],
        },
      ],
      acts: [
        { l: "Issue credential", k: "p", roles: ["adm"], path: `/admin/devices/${id}/credentials/new` },
        ...cr.items.filter((k) => !k.is_revoked).map((k) => ({
          l: `Revoke ${k.purpose} credential`,
          k: "d",
          roles: ["adm"],
          dlg: {
            t: "Revoke Device Credential?",
            b: "Messages signed by this key will no longer be trusted. This cannot be undone.",
            ok: "Revoke",
            danger: 1,
            reason: 1,
            reasonRequired: 1,
            run: async ({ reason }) => {
              await api(`/device-credentials/${k.id}/revoke`, { method: "POST", body: { is_revoked: true, revocation_reason: reason } });
              ctxDone(c, "Credential revoked");
            },
          },
        })),
      ],
    };
  },

  D13: async () => {
    const devs = await page("/devices", { limit: 50 });
    const credLists = await Promise.all(devs.items.map((d) => page(`/devices/${d.id}/credentials`, { limit: 50 }).catch(() => ({ items: [] }))));
    const allCreds = credLists.flatMap((x) => x.items);
    const maxVersion = allCreds.reduce((acc, k) => Math.max(acc, k.directory_version || 0), 0);
    return {
      title: "Signed Directories & Policies",
      kv: KV([
        ["Registered Devices", String(devs.items.length)],
        ["Tracked Credentials", String(allCreds.length)],
        ["Highest Directory Version", String(maxVersion)],
        ["Online Sync Status", "Deferred Offline Phase"],
      ]),
      secs: [
        {
          type: "text",
          t: "External Provisioning Boundary",
          b: "Root-signed offline directories and key rotation schedules are distributed externally outside the online REST API. Device credential versions shown above reflect currently registered DeviceCredential rows.",
        },
      ],
      acts: [{ l: "Manage devices", k: "s", roles: ["adm"], path: "/admin/devices" }],
    };
  },

  D17: async (id, c) => {
    const { L } = c;
    const g = await api(`/scope-grants/${id}`);
    return {
      title: "Scope Grant",
      kv: KV([
        ["User", L.user[g.subject_user_id] || `${short(g.subject_user_id)}|ltr`],
        ["Resource Type", `${g.resource_type}|ltr`],
        ["Resource ID", `${short(g.resource_id)}|ltr`],
        ["Permission", `${g.permission}|ltr`],
        ["Expires", g.expires_at ? when(g.expires_at) : "Never"],
        ["Status", g.revoked_at ? "Revoked|mute" : "Active|ok"],
        g.revoked_at && ["Revoked at", when(g.revoked_at)],
      ]),
      secs: [{ type: "text", t: "Scope Boundary", b: "Grants delegated, auditable access to a specific resource. Revocation takes effect immediately." }],
      acts: g.revoked_at
        ? []
        : [
            {
              l: "Revoke grant",
              k: "d",
              roles: ["adm"],
              dlg: {
                t: "Revoke Scope Grant?",
                b: "The user immediately loses delegated access.",
                ok: "Revoke",
                danger: 1,
                run: async () => { await api(`/scope-grants/${id}/revoke`, { method: "POST" }); ctxDone(c, "Scope grant revoked"); },
              },
            },
          ],
    };
  },

  D19: async (id, c) => {
    const { L } = c;
    const m = await api(`/memberships/${id}`);
    const ROLE_K = Object.keys(AR.role);
    const ST_K = ["active", "suspended", "revoked"];
    return {
      title: "Membership Details",
      kv: KV([
        ["User", L.user[m.user_id] || `${short(m.user_id)}|ltr`],
        ["Organization", L.org[m.organization_id] || "—"],
        ["Region", L.region[m.region_id] || "—"],
        ["Role", lab(AR.role, m.org_role)],
        ["Status", tone(AR.mem, m.status)],
        ["Joined", when(m.joined_at)],
      ]),
      secs: [{ type: "text", t: "Policy Note", b: "Membership role or status changes apply immediately to subsequent API requests." }],
      acts: [
        {
          l: "Change status",
          k: "p",
          roles: ["adm", "aso"],
          dlg: {
            t: "Change Membership Status",
            b: "Choose new membership status.",
            ok: "Save",
            opts: ["Active", "Suspended", "Revoked"],
            run: async ({ optionIndex }) => { await api(`/memberships/${id}`, { method: "PATCH", body: { status: ST_K[optionIndex] } }); ctxDone(c, "Membership updated"); },
          },
        },
        {
          l: "Change role",
          k: "s",
          roles: ["adm", "aso"],
          dlg: {
            t: "Change Organization Role",
            b: "Select the new role within this organization.",
            ok: "Save",
            opts: ROLE_K.map((k) => AR.role[k]),
            run: async ({ optionIndex }) => { await api(`/memberships/${id}`, { method: "PATCH", body: { org_role: ROLE_K[optionIndex] } }); ctxDone(c, "Membership updated"); },
          },
        },
      ],
    };
  },

  D20: async (id, c) => {
    const { L } = c;
    const o = await api(`/organizations/${id}`);
    const V_K = ["verified", "suspended", "rejected", "pending"];
    return {
      title: o.name,
      kv: KV([
        ["Name", o.name],
        ["Slug", `${o.slug}|ltr`],
        ["Type", lab(AR.oty, o.organization_type)],
        ["Verification", tone(AR.over, o.verification_status)],
        ["Active", o.is_active ? "Yes" : "No"],
        ["Primary Region", L.region[o.primary_region_id] || "—"],
        o.contact_email && ["Email", `${o.contact_email}|ltr`],
        o.verified_at && ["Verified at", when(o.verified_at)],
      ]),
      secs: [{ type: "text", t: "Verification Impact", b: "Unverified organizations cannot publish public collection points on the donor portal." }],
      acts: [
        {
          l: "Update verification",
          k: "p",
          roles: ["adm"],
          dlg: {
            t: "Organization Verification Status",
            b: "Select verification status.",
            ok: "Save",
            opts: ["Verified", "Suspended", "Rejected", "Pending"],
            run: async ({ optionIndex }) => {
              await api(`/organizations/${id}`, { method: "PATCH", body: { expected_version: o.row_version, verification_status: V_K[optionIndex] } });
              ctxDone(c, "Organization updated");
            },
          },
        },
        {
          l: o.is_active ? "Deactivate organization" : "Activate organization",
          k: o.is_active ? "d" : "s",
          roles: ["adm"],
          dlg: {
            t: o.is_active ? "Deactivate Organization?" : "Activate Organization?",
            b: "Affects active memberships and public collection points.",
            ok: "Confirm",
            danger: o.is_active ? 1 : 0,
            run: async () => {
              await api(`/organizations/${id}`, { method: "PATCH", body: { expected_version: o.row_version, is_active: !o.is_active } });
              ctxDone(c, "Organization updated");
            },
          },
        },
      ],
    };
  },

  D21: async (id, c) => {
    const { L } = c;
    const q = await api(`/qualifications/${id}`);
    const K = ["verified", "rejected", "revoked"];
    return {
      title: q.credential_title || "Qualification",
      kv: KV([
        ["Volunteer", L.user[q.user_id] || `Volunteer ${String(q.user_id).slice(0, 4)}|ltr`],
        ["Credential", q.credential_title || "—"],
        ["Issuing Authority", q.issuing_authority || "—"],
        ["Status", tone(AR.qvs, q.verification_status)],
        ["Valid From", q.valid_from ? day(q.valid_from) : "—"],
        ["Valid Until", q.valid_until ? day(q.valid_until) : "—"],
        q.verified_at && ["Verified at", when(q.verified_at)],
      ]),
      secs: [{ type: "text", t: "Verification Rule", b: "Volunteers cannot self-verify credentials. Verified, unexpired qualifications are required for mission eligibility." }],
      acts: [
        {
          l: "Update verification",
          k: "p",
          roles: ["adm", "aso", "crd"],
          dlg: {
            t: "Verify Qualification",
            b: "Choose verification outcome.",
            ok: "Save",
            opts: ["Verify", "Reject", "Revoke"],
            run: async ({ optionIndex }) => { await api(`/qualifications/${id}`, { method: "PATCH", body: { verification_status: K[optionIndex] } }); ctxDone(c, "Qualification updated"); },
          },
        },
      ],
    };
  },

  S23: async (id, c) => {
    const { L } = c;
    const t = await api(`/transfers/${id}`);
    const pend = ["proposed", "accepted", "reserved", "dispatched"].includes(t.status);
    const act = (action, side) => async ({ reason, lines }) => {
      await api(`/transfers/${id}/actions`, {
        method: "POST",
        body: {
          action,
          expected_version: t.row_version,
          side,
          reason: reason || null,
          ...(lines && Object.keys(lines).length ? { lines: t.lines.map((l) => ({ line_id: l.id, quantity: lines[l.id] ?? 0 })) } : {}),
        },
      });
      ctxDone(c, "Transfer action completed");
    };
    const NEXT = { accepted: ["Reserve", "reserve"], reserved: ["Dispatch", "dispatch"], dispatched: ["Confirm receipt", "receive"] };
    const acc = (side, label) => ({
      l: `Accept (${label})`,
      k: "p",
      roles: ["aso", "crd"],
      dlg: { t: `Accept Transfer (${label})`, b: "Both origin and destination must accept before reservation.", ok: "Accept", run: act("accept", side) },
    });
    return {
      title: `Transfer · ${short(t.id)}`,
      kv: KV([
        ["Status", tone(TST, t.status)],
        ["From", `${L.org[t.origin_organization_id] || "—"} · ${L.loc[t.origin_location_id] || "—"}`],
        ["To", `${L.org[t.destination_organization_id] || "—"} · ${L.loc[t.destination_location_id] || "—"}`],
        ["Origin Acceptance", t.origin_accepted_at ? `${when(t.origin_accepted_at)}|ok` : "Pending|warn"],
        ["Destination Acceptance", t.destination_accepted_at ? `${when(t.destination_accepted_at)}|ok` : "Pending|warn"],
        t.reason && ["Reason", t.reason],
        t.dispatched_at && ["Dispatched", when(t.dispatched_at)],
        t.received_at && ["Received", when(t.received_at)],
      ]),
      secs: [
        {
          type: "table",
          t: "Transfer Lines",
          cols: ["Lot", "Requested", "Reserved", "Dispatched", "Received", "Discrepancy"],
          rows: t.lines.map((l) => [`${L.lot[l.lot_id] || short(l.lot_id)}|ltr`, String(l.requested_quantity), String(l.reserved_quantity), String(l.dispatched_quantity), String(l.received_quantity), l.discrepancy_reason || "—"]),
        },
      ],
      note: "Origin reserves and dispatches stock; destination accepts and receives it. Any shortfall enters discrepancy custody.",
      acts: [
        ...(t.status === "proposed" || t.status === "accepted"
          ? [
              ...(t.origin_accepted_at ? [] : [acc("origin", "Origin")]),
              ...(t.destination_accepted_at ? [] : [acc("destination", "Destination")]),
            ]
          : []),
        ...(NEXT[t.status]
          ? [
              {
                l: NEXT[t.status][0],
                k: "p",
                roles: ["aso", "crd"],
                dlg: NEXT[t.status][1] === "receive"
                  ? {
                      t: "Receive Transfer",
                      b: "Enter received quantities per line. Shortfalls remain in custody until reconciled.",
                      ok: "Confirm receipt",
                      lines: t.lines.map((l) => ({ id: l.id, label: `${L.lot[l.lot_id] || short(l.lot_id)}`, max: l.dispatched_quantity, value: l.dispatched_quantity })),
                      reason: 1,
                      reasonLabel: "Discrepancy reason (required if short)",
                      run: act("receive", "destination"),
                    }
                  : { t: `${NEXT[t.status][0]} Transfer`, b: "This action is logged under your account.", ok: "Confirm", run: act(NEXT[t.status][1], "origin") },
              },
            ]
          : []),
        ...(t.status === "discrepancy"
          ? [
              {
                l: "Reconcile discrepancy",
                k: "p",
                roles: ["aso", "crd"],
                dlg: {
                  t: "Reconcile Shortfall",
                  b: "Choose disposition for unreceived units. Returned units restore origin stock; lost units are written off with an audit note.",
                  ok: "Reconcile",
                  opts: ["Returned to origin", "Lost in transit"],
                  reason: 1,
                  reasonRequired: 1,
                  reasonLabel: "Reconciliation reason",
                  lines: t.lines
                    .map((l) => ({
                      id: l.id,
                      label: `${L.lot[l.lot_id] || short(l.lot_id)}`,
                      max: Math.max(0, l.dispatched_quantity - l.received_quantity - l.disposition_quantity),
                      value: Math.max(0, l.dispatched_quantity - l.received_quantity - l.disposition_quantity),
                    }))
                    .filter((l) => l.max > 0),
                  run: async ({ optionIndex, reason, lines }) => {
                    const body = t.lines.map((l) => ({ line_id: l.id, quantity: lines[l.id] || 0, disposition_type: optionIndex === 0 ? "returned" : "lost" })).filter((l) => l.quantity > 0);
                    await api(`/transfers/${id}/actions`, { method: "POST", body: { action: "reconcile", expected_version: t.row_version, reason, lines: body } });
                    ctxDone(c, "Discrepancy reconciled");
                  },
                },
              },
            ]
          : []),
        ...(pend && t.status !== "dispatched"
          ? [
              {
                l: "Cancel transfer",
                k: "d",
                roles: ["aso", "crd"],
                dlg: { t: "Cancel Transfer?", b: "Only undispatched transfers can be cancelled.", ok: "Cancel transfer", danger: 1, run: act("cancel", "origin") },
              },
            ]
          : []),
      ],
    };
  },

  R08: async (id, c) => {
    const { L } = c;
    const [b, cand] = await Promise.all([api(`/beneficiaries/${id}`), api(`/beneficiaries/${id}/duplicate-candidates`).catch(() => [])]);
    const list = items(cand);
    return {
      title: "Duplicate & Identity Link Review",
      kv: KV([
        ["Type", b.beneficiary_type === "household" ? "Household" : "Individual"],
        ["Region", L.region[b.region_id] || "—"],
        ["Status", b.is_active ? "Active|ok" : "Inactive|mute"],
        ["Household Size", num(b.household_size)],
      ]),
      secs: [
        {
          type: "table",
          t: "Candidate Matches (Non-PII Criteria Only)",
          cols: ["Record ID", "Match Signals"],
          rows: list.length ? list.map((x) => [`${short(x.beneficiary_id)}|ltr`, (x.match_reasons || []).join(", ") || "—"]) : [["No duplicates detected", "—"]],
        },
      ],
      note: "No personal names or contact phone numbers are exposed here. Link decisions remain reversible and audited.",
      acts: list.map((x) => ({
        l: `Link decision · ${short(x.beneficiary_id)}`,
        k: "p",
        roles: ["rep", "aso"],
        dlg: {
          t: "Record Identity Link Decision",
          b: "Select the decision and enter a mandatory rationale.",
          ok: "Save decision",
          opts: ["Candidate only", "Link", "Merge"],
          reason: 1,
          reasonRequired: 1,
          run: async ({ optionIndex, reason }) => {
            await api("/identity-links", { method: "POST", body: { source_beneficiary_id: id, target_beneficiary_id: x.beneficiary_id, link_type: ["candidate", "link", "merge"][optionIndex], reason } });
            ctxDone(c, "Identity link decision saved");
          },
        },
      })),
    };
  },
};
