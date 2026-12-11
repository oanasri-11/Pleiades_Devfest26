# Domain and data

**Proposed.** PostgreSQL owns business state. UUIDs identify business records. WASL request IDs and event IDs are 16-byte values exposed as lowercase hex on HTTP. Timestamps use UTC. Each quantity is an integer in the item's canonical minimum unit. Controlled conversions use exact integer ratios and reject fractional minimum units. Revisions describe signed SOS content. Row versions protect browser commands from stale edits.

```mermaid
erDiagram
  ACCOUNT ||--o{ MEMBERSHIP : holds
  ORGANIZATION ||--o{ MEMBERSHIP : grants
  ACCOUNT ||--o{ QUALIFICATION : proves
  REGION ||--o{ INCIDENT : contains
  REGION ||--o{ ASSESSMENT : assesses
  INCIDENT ||--o{ REPORT : groups
  BENEFICIARY o|--o{ REPORT : concerns
  SOS_REQUEST o|--|| REPORT : sources
  SOS_REQUEST ||--o{ MESSAGE_EVENT : tracks
  SOS_REQUEST ||--o{ STATUS_INTENT : publishes
  INCIDENT ||--o{ NEED : contains
  NEED ||--o{ NEED_REVISION : assesses
  PLEDGE_GROUP ||--|{ PLEDGE : contains
  NEED ||--o{ PLEDGE : expects
  PLEDGE o|--o{ RECEIPT : references
  RECEIPT o|--o{ LOT : introduces
  STOCK_LOCATION ||--o{ LOT_BALANCE : holds
  LOT ||--o{ LOT_BALANCE : has
  LOT ||--o{ INVENTORY_MOVEMENT : traces
  TRANSFER ||--o{ TRANSFER_LINE : carries
  MISSION ||--o{ ALLOCATION : reserves
  NEED ||--o{ ALLOCATION : commits
  LOT_BALANCE ||--o{ ALLOCATION : supplies
  MISSION ||--o{ ASSIGNMENT : staffs
  MISSION ||--o{ DELIVERY : records
  DELIVERY ||--o{ DELIVERY_LINE : verifies
  ALLOCATION ||--o{ DELIVERY_LINE : fulfills
```

## Records and storage

Use composite ownership keys and explicit scope on writable records. In a multi-region instance, scope roles by organization and region, with incident access grants for case sharing and named resource grants for coordination. Public projections have dedicated query functions. Each foreign key has a supporting index unless covered by a composite index. History carries actor, timestamp, reason, source and operation ID. Audit records contain references and change codes, with sensitive details kept in the restricted domain table.

| Records | Fields and rules beyond IDs |
|---|---|
| Organization, Membership, DeviceIdentity | Verification and active status. Membership unique by account, org, region and role. Device bound to enrollment and credential handles, with key purpose and validity. An SMS ingress device also carries an E.164 ingress number published in the signed directory. Index active membership by account. |
| Region, Incident, ScopeGrant | Region hierarchy and configurable time zone. Incident is a coordination case, with owner, region and optional hazard. Exact site stored in restricted Report or Assessment. Unique access grant per subject, resource and permission. |
| Report, Assessment | Provenance, reported/verified/rejected, observed/recorded times, source confidence, optional restricted coordinates and identity. One report per SOS. Report-to-incident link history. Assessment tracks coverage area, denominator and period, even when no need is established. |
| Beneficiary, IdentityLink | Individual or household UUID, optional household relationship, restricted names/contact and normalized matching attributes. Opaque QR reference if enabled. Record candidate/link/merge/reversal with reviewer, reason and effective identity. Preserve original references and audit every reassociation. No name or coordinate uniqueness constraint. |
| Need, NeedRevision | Incident and explicit subject type (incident, beneficiary or area) with constrained FK targets. Item/unit or service, priority, owner, version, source observation and verification. Append revisions with target quantity or null, previous version and rationale. Index verified open needs by region/item/priority. Start with reported urgency for triage routing, then use authorized severity, waiting time, freshness and justified vulnerability in the operations queue. Record override reason and actor. Clinical triage requires qualified staff. |
| Item, StockLocation, CollectionPoint | Item canonical unit and category. Warehouse and collection point belong to verified org. Public collection location and handling instructions distinct from delivery addresses. |
| PledgeGroup, Pledge, Receipt, Lot | A group owns collection point, item, expiry and donor session/account or management-token digest. Each pledge line carries need, quantity and applied receipt quantity. A physical handoff record has a collection-point-scoped reference and may consume several lines. Excess stays unassigned. Lot carries item, batch, condition and expiry. Public campaigns are safe demand projections. |
| LotBalance, InventoryMovement | Balance per lot and stock location, on hand and reserved. Append movement lines per operation with lot, source and destination custody accounts, quantity and reason. FEFO index via lot item, expiry, status plus location balance index. Null expiry sorts last when eligible. |
| Transfer, TransferLine | Origin and destination organizations/locations, acceptances, lot, reserved/dispatched/received/disposition quantities. Separate in-transit custody per line. Receipt preserves batch and expiry. Shortage, damage and excess require discrepancy events. |
| Mission, Allocation, Assignment | Mission targets one Incident and links only that incident’s Needs through Allocation or has a named emergency service scope. Allocation links Need, Mission and LotBalance. Track reserved, dispatched, confirmed, returned, lost and released units. Assignment links member/qualified volunteer with credential and availability evidence at eligibility check. |
| Qualification, Availability | Skill taxonomy, verified credential issuer/validity and freshness of availability, plus approximate working area and access constraints. Rank candidates only after checking role, valid qualification, availability and safe access. Use approximate work area as a planning aid and retain freshness. Professional records stay in the restricted operational view. |
| Delivery, DeliveryLine, Feedback | Field submission, confirmation/rejection/correction, responsible assignment and evidence type/ref. Quantity per allocation plus a mission-scoped handoff reference. Service outcomes have separate incident-scoped records with evidence and review status. Feedback uses scoped case link and protected narrative. |
| SOSRequest, MessageEvent, Conflict | Stable request ID and origin pubkey, latest applied revision, case/report link and closure watermark. Packet digest, source revision or issuer sequence, received time, disposition and the carrier channel of the first accepted copy (direct, sms or mesh; a bounded label that confers no authority). No phone number is stored. Track bounded pending dependencies and conflicts with explicit reviewer decision. |
| StatusIntent, SyncBatch, Idempotency, AuditEvent | Status intent stores stable wire identifiers, base revision, issuer sequence and signed payload when ready. Batch metadata, per-item dispositions and channel labels help retry and delivery-channel statistics. Authoritative replay keys live on MessageEvent. Scoped command replay record holds operation outcome. Audit is append-only to the application role. |

### Draft constraints

```sql
-- Abbreviated tables for the critical constraints.
CREATE TABLE lot_balance (
  id uuid PRIMARY KEY,
  lot_id uuid NOT NULL REFERENCES lot(id),
  location_id uuid NOT NULL,
  organization_id uuid NOT NULL,
  on_hand bigint NOT NULL CHECK (on_hand >= 0),
  reserved bigint NOT NULL CHECK (reserved >= 0 AND reserved <= on_hand),
  UNIQUE (lot_id, location_id),
  FOREIGN KEY (location_id, organization_id)
    REFERENCES stock_location(id, organization_id)
);

CREATE TABLE message_event (
  event_id bytea PRIMARY KEY CHECK (octet_length(event_id) = 16),
  request_id bytea CHECK (octet_length(request_id) = 16),
  revision bigint NOT NULL CHECK (revision BETWEEN 0 AND 4294967295),
  issuer_id bytea CHECK (octet_length(issuer_id) = 16),
  issuer_seq bigint CHECK (issuer_seq BETWEEN 1 AND 4294967295),
  digest bytea NOT NULL CHECK (octet_length(digest) = 32),
  kind text NOT NULL CHECK (kind IN ('SOS','UPDATE','CANCEL','ACK','ALERT')),
  CHECK (kind = 'ALERT' OR request_id IS NOT NULL),
  CHECK (kind <> 'ACK' OR (issuer_id IS NOT NULL AND issuer_seq IS NOT NULL))
);
CREATE UNIQUE INDEX origin_revision ON message_event(request_id, revision)
  WHERE kind IN ('SOS','UPDATE','CANCEL');
CREATE UNIQUE INDEX event_issuer_sequence
  ON message_event(request_id, issuer_id, issuer_seq) WHERE kind = 'ACK';
```

A body mismatch at a uniqueness key generates a separate bounded conflict record. Updates may arrive before their SOS, so the admitted packet table does not require a pre-existing SOS row. An applied projection always references a valid aggregate. Use unique report source, collection-point handoff reference, receipt operation, mission handoff reference, delivery client observation ID per source actor/device, ledger operation/line and status intent event keys. Use one staff-generated handoff reference at the physical event across retries and reviewers. Independent observations of the same handoff link to that record. Uncertain matches remain under review before confirmation. Cross-row sums are enforced through locked domain commands. Make quantities, versions and ownership references non-null where state permits. Prevent overlapping active emergency service assignments with a partial unique index on incident and service scope. Shared service work requires explicit nonoverlapping subtasks and reviewed scope changes.

## Quantities and custody

For a verified numeric need at transaction time:

| Quantity | Definition |
|---|---|
| Actual remaining | max(0, verified required − net confirmed deliveries). Unknown quantity remains unknown. |
| Allocated undelivered | Eligible units assigned to this need in reserved on-hand or dispatched custody. Deduct confirmed, returned, lost, released or invalidated portions once. |
| Outstanding pledge | Unreceived, uncancelled units of unexpired pledge for this need. |
| Uncovered | max(0, actual remaining − allocated undelivered − outstanding pledge). |
| Warehouse available | Eligible on-hand minus reserved. Transfer and mission custody tracked independently. |

Process a receipt and its pledge consumption in one transaction. Example: receipt 50 against a 60 pledge reduces outstanding pledge to 10 while adding 50 to physical stock. Allocate up to the consumed 50 within that transaction by assigning the new lot to a mission for the same need, or leave it unassigned and allow uncovered demand to reopen. Excess stock or a late receipt gets physical credit once and no active pledge credit. Unassigned goods have no need-specific credit. Expiration frees only unreceived units. A cancellation clears the active remainder, leaving receipt history intact.

Dispatch debits warehouse on-hand and releases the matching reservation into in-transit custody. Transfer receipt reduces that custody and credits the destination only for verified units received. Discrepancies hold remaining custody for documented loss/return/correction. A transfer never satisfies need demand. Mission issue sends stock into mission custody. A verified delivery consumes that custody and its allocation, increasing confirmed quantity by the same amount. Never use a scan or unverified field report to move demand balances. A reversal links the original line and explicitly determines physical disposition. A correction to reported fulfillment alone cannot add stock to a warehouse.

Use dispatch and lot eligibility when calculating available/uncovered. Reserve stock that stays eligible through the anticipated handoff date, then recheck at dispatch. When a need revision or unsafe/expired stock leaves uncertain active commitments, flag a reconciliation hold. Publish no new offers for affected needs and block new commitments until an operator releases invalid stock, restores eligibility through an authorized correction, or resolves outstanding custody. A public offer also revalidates current eligible underlying rows when acted on. Revisions, returns and partial actions retain the original evidence and may reopen demand.

## Atomic commands and state

Use short PostgreSQL transactions at READ COMMITTED. Claim scoped idempotency key first. Take locks in ordered groups and sort IDs within each group: request/incident anchors, needs, offer/pledge/receipt rows, mission/assignment/transfer parents, then balances/custody. Commands discover applicable links before the transaction, recheck them under locks and retry if the required lock set changed. Resolve candidate lot rows after taking the need/mission locks, then lock the candidate balances in stable ID order before checking condition/expiry and choosing FEFO. Full-system suggestions filter approved item units, lot condition, access and capacity before ranking by freshness and eligible expiry. All writers to a need's commitment totals hold its row. All writers to physical custody hold the affected balance/custody rows. Recheck membership, permissions, expected versions, time and available capacity under lock. Handle deadlocks with bounded whole-command retry and the same operation ID. Associate late retries with stored effects even after a response is lost. [PostgreSQL locking](https://www.postgresql.org/docs/current/explicit-locking.html)

| Aggregate | State and guards |
|---|---|
| Need | Reported → verified/rejected. Verified need separately projects open, partial, fulfilled or cancelled. Reassessment creates a revision and reconciles commitments atomically or places a hold. Unknown quantities use service scope until verified numeric. |
| Pledge | Active → partially received → received. Expire or cancel remaining part only. Calculate expiry under the need lock from server time even if a cleanup job is late. Lock per collection point as part of the offer lock if capacity is configured. |
| Inventory | Received → eligible or quarantined. Reserve, release, dispatch, transfer, return and adjust via ledger. Expired/unsafe lots excluded from new reservations. |
| Transfer | Proposed → accepted/reserved → dispatched → received or discrepancy. Cancel before dispatch. Record return or reconciliation for dispatched stock. Source authorizes issue and destination authorizes receipt. |
| Mission | Open → assigned/reserved → in progress → completed, failed or cancelled. Draft opens can hold scoped stock before a volunteer accepts. Start requires authorized team, accepted assignment where used and ready stock for commodity work. Deadline triggers review. Release only unused quantities and close when disputed/issued custody is accounted for. |
| Assignment | Offered → accepted/declined/revoked. Recheck qualifications and availability at accept and dispatch. Emergency service exclusivity controlled by mission scope. |
| Delivery | Reported → verified/rejected. Partial confirmation per allocation follows outstanding custody. Close or replan remainder explicitly. Only a verified effect updates the need and inventory and creates an outcome intent. |
| SOS/status | Transport and response are independent projections over signed history. Terminal platform ACK closes only that request and revision watermark. Offline rescue events remain evidence. See [protocol](03-wasl-protocol.md) and [API](02-api-integration.md). |

A mission claim with a commodity commitment and associated reservations commits as one command. Assignment to an already reserved mission reuses the allocations. No unit is reserved for a second need. An urgent intervention can use a service mission without a stock record. Status intent is committed in the same transaction as the report intake or confirmed business effect, then signed after commit. Hold an SOSRequest row during issuer sequence assignment.

## Privacy and retention

| Class | Examples and handling |
|---|---|
| Public | Coarse shortage buckets, verified collection-point details and safe aggregate counts. Suppress sensitive buckets and small populations, use stable publication windows and avoid differencing through custom filters. |
| Operational | Org stock, work-area availability, aggregate coverage and mission planning. Org/region and resource-scoped access with auditing on sensitive joins. |
| Restricted | Exact sites, distress notes, identity data, attachments, evidence and credential records. Collect the minimum, scope reads, encrypt storage and backups, strip from public serializers and logs. Sender phone numbers seen by an SMS ingress phone stay in its local expiring reply map and are never uploaded. MVP uses no attachments. |
| Secrets | Private keys, tokens, session material and password hashes. Restrict service access, protect device keys, exclude from backup where required by the key lifecycle. |

MVP synthetic environment is reset after evaluation. Production policy remains open with jurisdiction and operating partner. Use separate retention clocks for restricted payloads, evidence, pseudonymous replay keys, aggregate statistics, audit and backup expiry. Purge decrypted details first as the case permits, restrict legal holds, issue deletion tasks for device caches at sync, and keep only minimum dedup/watermark data for the approved retention period. Relay retention, the SMS reply map and SMS reassembly buffers are governed by [03-wasl-protocol.md](03-wasl-protocol.md). Server closed-request watermarks remain for the applicable replay horizon and case history, including after ciphertext removal.
