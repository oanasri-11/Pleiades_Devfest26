# Validation and traceability

Every check below is **planned / not run**. Priorities follow the WASL architecture kit’s product specification (PROJECT_SPEC.md, §9). “Target” marks the product's conditional offline rescue gates. The full-system design covers later priorities, with delivery capacity and test results determining the MVP cut. FR-B12, FR-B13 and FR-I04 are proposed additions that are not in PROJECT_SPEC.md and need its owner's approval.

## Requirements

| Requirement | Priority | Component and acceptance method |
|---|---|---|
| FR-A01 | P0 | Cases and reporting. T13 plus credentialed household/area submission with no identity document, phone, QR or account for beneficiary. |
| FR-A02 | P1 | Identity review. T13 normalized candidates, preserve separate history, merge/reverse under audit. |
| FR-A03 | P0 | Assessment/needs. T11 plus independent verification, provenance, null quantities, revisions, units, priority and stale flag. |
| FR-A04 | P0 | Public projection. T09/T12 anonymous browse, aggregate privacy, safe collection points. |
| FR-A05 | P0 | Pledge/receipt commands. T09 partial receipt, expiration, cancellation and racing writes. |
| FR-A06 | P0 | Ledger. T10 stock balances, negative check, race and expiry filtering. |
| FR-A07 | P1 | Transfer and FEFO. T10 plus per-org dispatch/receipt and physical discrepancy. |
| FR-A08 | P0 | Mission and allocation. T10 race against need and physical quantity, plus a service scope claim conflict. |
| FR-A09 | P0 | Assignment. T12 qualification and availability hard filters, accept and decline. |
| FR-A10 | P0 | Delivery and audit. T11 confirmation only, retry, correction, remaining quantities. |
| FR-A11 | P0 | Operations/public projection. T11/T13 quantity separation, time period, denominator, restricted and coarse views. |
| FR-A12 | P1 | Coverage/feedback/reassignment. T13 and authorized closed-loop feedback, stale mission held for review. Optional QR stays opaque. |
| FR-A13 | P2 | Optional Part A extensions. Test configurable local indicative prices, reviewable matching suggestions and valid multi-person assignment/optimization results. |
| FR-B01 | P0 | SOS Android. T01/T15 no signup, no GPS path, explicit unknown location. |
| FR-B02 | P0 | Android link + routing. T01 physical three-phone isolation and sequence. |
| FR-B03 | P0 | Durable queue. T02/T04 bounded exchange, restart/reboot, custody and exact replay. |
| FR-B04 | P0 | Codec/trust. T03/T04 bindings, malformed/tampered inputs and encrypted storage. |
| FR-B05 | P0 | Gateway/response. T05/T06 valid queue, platform receipt, claim and verified resolution reverse path. |
| FR-B06 | P0 target | Rescue keystore and offline role. T07 addressed decryption and local action. |
| FR-B07 | P0 | Terminal authority and queue. T08 signed stale suppression and truthful status. |
| FR-B08 | P1 | Origin revisions and rescue conflicts. T08/T14 UPDATE/CANCEL, forks and competing actions. |
| FR-B09 | P1 | Emergency mode and quotas. T02/T04/T15 baseline visible mode and limits in MVP, with a battery tuning spike. |
| FR-B10 | P2 | Alerts and correlation. T14 verifies public alert scope and manual review of distinct similar reports. |
| FR-B11 | P3 | Alternate adapter. T01 extension with optional hardware and separate compatibility/regulatory gates. |
| FR-B12 | P1 | Delivery ladder and SMS carrier. T16/T18 cellular check, multipart SMS of the identical packet, escalation, parallel critical send and signed return by SMS. Not a substitute for T01. |
| FR-B13 | P1 | Cluster mode. T17 election, hub sessions, inter-cluster exchange, flat fallback, consent and rotation. |
| FR-I01 | P0 | Batch ingest. T05/T14 exact retry and collision. |
| FR-I02 | P0 | Cases/mission/outbox. T05/T06/T11 verify request-to-action loop. |
| FR-I03 | P0 target | Rescue sync. T07/T14 preserve offline observation and compare competing records. |
| FR-I04 | P1 | SMS ingress. T16 strict pattern, pre-validation, spool receipt, channel label and sender numbers kept only on the ingress phone. |
| FR-S01 | P0 | Auth and infrastructure. T03/T04/T12 and session/CSRF, parameterized access, sanitized ingress and secrets checks. |

## Acceptance tests

| ID | Method and pass condition |
|---|---|
| T01 Real multi-hop | On physical A/B/C, disable cellular and internet, enable only needed local radios. Start A and B near each other with C radio off or physically isolated. Record A→B and disconnect/isolate A before B→C. Show B custody and C bytes with synthetic event ID and hop count 2. Check local pairing logs and disable direct A→C opportunity. |
| T02 Durable relay | Force-stop B and separately reboot B after A→B but before B→C. Verify Room recovery and plausible-clock handling. Resend the same packet and verify forwarding and one downstream effect per valid ID. Test clock rollback holds rather than renewing age. |
| T03 Confidentiality | Inspect relay/gateway DB and packet capture without rescue role, before or after other device uploads. No private location or notes in clear. Addressed C rescue and platform open it independently. Include wrong recipient and no local rescue key case. |
| T04 Tamper and abuse | Alter signed hop policy and ciphertext separately, forge ACK, replay, send too-large/noncanonical/malformed frames. Fill anonymous/relay budgets with synthetic data. Check bounded resources, authorized backlog progress and no false custody or operational change. |
| T05 Gateway upload | Re-enable internet for gateway role only among phones. Upload same bytes twice and from a second enrolled uploader. One report, no automatic need, no duplicate verified need on retry. Distinct similar SOS reports remain distinct before reviewed linkage. |
| T06 Reverse path | On one synthetic rescue case return gateway receipt, durable platform receipt, signed claim and verified resolution from C through B to offline A. Demonstrate link separation in reverse. Compare issuer, timestamp and correct projection. Test out-of-order receipt after claim. |
| T07 Offline rescue | Preload scoped keys and verified time, keep C offline, decrypt its target and sign local action. Wrong or expired scope cannot decrypt/act through app. Later sync with competing online responsibility and confirm visible reconciliation. If absent mark target unmet. |
| T08 Tombstone | Deliver authenticated platform closure before stale SOS and test queued stale copy after receipt and reboot. Old revisions suppressed, newer revision can't reopen the server case. Tampered, unknown-key and wrong-role closure leave valid data untouched. Verify independent lifetime and dedup retention. |
| T09 Concurrent pledge | Synchronize two HTTP donors on a final safe offer. Assert no excess commitments. With 60 pledged, receive 50 partially, release 10 on expiry and separately test cancellation and late/excess goods. Check cross-org and token misuse. |
| T10 Stock concurrency | Race missions for final available lot and race same demand across two lots. Assert total committed and nonnegative stock. Verify dispatch and return/issue buckets. For full transfer acceptance, concurrent dispatch/receive retries credit origin, transit and destination exactly once. Force a short receipt and reconcile remainder. Record transfer gap if deferred. |
| T11 Partial delivery | Start with required 100, allocate existing 40, pledge 60, physically receive and allocate 50, expire 10. Confirm 90 against dispatched custody. Assert actual remaining 10 and uncovered 10 for that need, correct aggregated public projection and no terminal status for the open scope. Repeat confirmation and test audited correction. |
| T12 Authorization | Donor and another organization attempt case/stock access. A volunteer tries an unqualified assignment. A gateway key signs closure. Test shared scope and sensitive read grants independently. All unauthorized effects blocked. |
| T13 Coverage | Unassessed area stays unknown with denominator/context. Similar unregistered households remain eligible for separate reports. Verify fields are scoped. |
| T14 Recovery | Interrupt upload and status pull and restart app and signer mid-batch. Re-deliver identical packet, different bytes with same valid key/revision, ACK before original and stale/conflicting offline action. Verify cursor and idempotent effects, histories and error handling. |
| T15 Field UX | Run small-screen Arabic RTL flow with internet absent and GPS denied/unavailable. Assert manual or unknown location, readable labels/large font/focus, localized state and truthful no-path wording. Include web Arabic pledge/mission check and actual low-end device when available. |
| T16 SMS layer | Two SIMs and one ingress phone. Disable data and Wi-Fi on the origin and keep cellular. Send the fixture SOS packet as multipart text and verify the ingress phone reassembles and validates it, signs GATEWAY_QUEUED and uploads one report. Send malformed, oversized, replayed and fragmented bodies and a status text from a spoofed number, and verify rejection or no effect. Return signed statuses by SMS and verify the origin accepts only valid signed ones. Verify the sender number appears in no upload, packet or server table and that the reply map expires. Record segments, delay, delivery report and cost. |
| T17 Cluster mode | Elect gateways, serve members in rotation and exchange between gateways in the simulator, then on three phones with manual roles. Force gateway loss and verify re-election within the loss window and flat fallback. Check that handoff keeps custody, that a gateway that drops packets delays but does not erase a request, and that consent and rotation work. The A–B–C sequence of T01 must pass with B as cluster gateway and again with roles disabled. |
| T18 Ladder and escalation | Vary network, SMS and mesh availability: all up, network only, SMS only, mesh only and none. Verify layer order, escalation timeouts, parallel send for critical requests, one event ID and one server effect across carriers, stop on a verified PLATFORM_RECEIVED, no stop on an operator delivery report, and truthful local status labels. |

## Demo and recorded measures

Use three phones and an operator browser. A sends synthetic report with no account. B receives, persists, restarts and later passes to C. C can decrypt and provisionally act in rescue role before connectivity, then hands opaque bytes to intake via its separately enrolled gateway role. The operator verifies the report and walks the 100/40/60/50/90/10 commodity sequence. C pulls signed status and carries it via B to A, which stays offline. Show a nonterminal outcome for the commodity shortfall, and use an independently verified, separate service request for terminal ACK and tombstone proof. Initialize sufficient synthetic public cohorts according to suppression policy, or use the scoped operating view to show exact quantities. The public view shows only safe aggregate effects. Capture a backup recording of the physical run. If any step is simulated or unavailable, identify it specifically in the demo and deliverables. An optional SMS leg (origin on cellular only, T16) may precede the offline leg and must be labeled as cellular, never as offline proof. B can act as cluster gateway in the offline leg (T17).

For each run record encountered eligible devices and links, packet delivery fraction among controlled eligible handoffs, seconds from local creation to custody, rescue receipt and return status, hop count, encoded bytes and data/frame counts, SMS segments, send results and delivery reports, seconds from send to signed receipt by carrier, cluster election and gateway-loss recovery times, peak queue occupancy and rejection counts, battery delta with duration/baseline, successful/duplicate/conflicted ingest totals, ledger conservation, confirmed fulfillment and denominator, unmet coverage, expired commitments, and RTL completion/errors. For eventual pilot report measured vs. verified data, tested environment, coverage assumptions and time window. Do not claim throughput, battery behavior, hardware reach or field impact from the design.

## Review findings and checks

| Failure considered | Architecture correction | Remaining check |
|---|---|---|
| Relay confirms before a process death, or a signer commits positions out of order | Custody acknowledges only committed bytes. Status pull exposes a contiguous signed prefix and advances the device cursor atomically with storage. | T02, T14 with process death at each commit boundary. |
| Claim, receipt or partial commodity delivery becomes a false resolution | Separate receipt and response projections. Only verified, current platform closure creates a terminal watermark. Demo uses distinct service and commodity cases. | T06, T08 and T11 across stale events and key rotation. |
| Donation receipt covers demand twice or issued stock appears in two locations | Convert pledge coverage in the receiving transaction and account for in-transit custody on dispatch. Confirm delivery against an identified handoff and consumed allocation. | T09–T11 under actual PostgreSQL concurrency and retries. |
| Public donor offer reveals a single household or accepts quantity based on stale aggregate | Provide only safe, cohort-based offer references, then lock and revalidate eligible private needs on pledge. Use synthetic cohorts or the restricted view for exact demo figures. | T09 and T12 with repeated probes and role-scoped response comparisons. |
| B reboots offline, or a stale rescue credential asserts global responsibility | Relay uses persisted age and bounded clock recovery. Rescue privileges require anchored time and a fresh directory. The platform reconciles local evidence without granting exclusivity or mutating stock. | T02 and T07 with reboot, wrong recipient, time rollback and competing claims. |
| Sealed keys or certificate chains exceed the proposed wire budget | Provision directories independently and limit packet recipients. The calculated two-recipient maximum is 658 signed bytes. | Byte-for-byte vectors and physical transfer at limits. |
| An operator delivery report is read as a platform receipt, or SMS reorders or drops segments | Delivery reports stay local-only states and only signed statuses change authority. Strict body pattern, with a fallback to application chunks. | T16 and T18 on real SIMs and operators. |
| A rogue gateway attracts a cluster's traffic and drops it, or a rogue number receives SMS | Handoff keeps custody until a verified receipt or tombstone. Ingress numbers come only from the signed directory. Role is a hint with caps and rotation. | T17, and T16 with inflated scores and wrong numbers. |
| Sender phone numbers leak through uploads, logs or the platform | Numbers stay in the ingress phone's local reply map, are never uploaded and expire. Packets carry no number. | T16 inspection of uploads, database and logs. |

[08-decisions.md](08-decisions.md) records the remaining approvals and feasibility gates.
