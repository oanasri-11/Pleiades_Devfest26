# Connected Relief / WASL architecture

**Proposed for team approval.** One Android app carries signed, encrypted requests over a delivery ladder: direct HTTPS when a network path exists, SMS to an enrolled ingress phone when only cellular service exists, and store-and-forward phone contacts, organized into clusters with one cluster gateway each, when neither exists. One online application turns those requests into scoped reports, verifies needs, coordinates people and supplies, and sends signed outcomes back. A pre-provisioned rescue handset can read explicitly addressed requests and act locally during an outage.

The WASL architecture kit’s product specification (PROJECT_SPEC.md) governs product scope. The official DevFest 26 Algiers Connected Relief challenge brief (CHALLENGE.pdf, pp. 3–9) governs competition requirements. The PDF calls the example features starting points and asks teams to show at least three devices in its multi-hop example. WASL retains that demonstration as a product acceptance gate. The solution-document section says “four” and enumerates five topics. The submission plan covers all five within the stated page limit. [08-decisions.md](08-decisions.md) records gaps and approval gates.

## System context and deployment

```mermaid
flowchart LR
  Person[Affected person] --> A[Origin phone]
  A <-->|Offline encounters and cluster hub sessions| B[Relay phones and cluster gateways]
  B <-->|Offline encounters| C[Gateway or rescue phone]
  Responder[Qualified responder] --> C
  C <-->|HTTPS when connected| Platform[Part A coordination]
  A <-->|SMS when cellular service exists| S[SMS ingress phone]
  S <-->|HTTPS when connected| Platform
  Field[Field staff and volunteers] <-->|Scoped web| Platform
  Orgs[Associations and coordinators] <-->|Scoped web| Platform
  Donors[Public and donors] <-->|Aggregate web and pledges| Platform
```

```mermaid
flowchart TB
  subgraph Android["Android process per handset"]
    Screen[SOS, relay, rescue and sync screens]
    Link[Nearby and SMS adapters with cellular check]
    DTN[Protocol, queue and status projection]
    Local[(Room and wrapped key material)]
    Screen --> DTN
    Link <--> Ladder[Layer selector and cluster role]
    Ladder <--> DTN
    DTN <--> Local
  end
  subgraph Host["One trusted application deployment"]
    Edge[HTTPS ingress and request limits]
    API[Django views and versioned HTTP APIs]
    Ingest[WASL validation and decryption]
    Relief[Cases, demand, stock, missions and people]
    Pub[Public aggregate projection]
    Job[Outbox signer and housekeeping command]
    DB[(Private PostgreSQL)]
    Edge --> API
    API --> Ingest
    API --> Relief
    API --> Pub
    Ingest --> Relief
    Ingest --> DB
    Relief --> DB
    Pub --> DB
    Job <--> DB
  end
  DTN <-->|Opaque batches and signed statuses| Edge
  Browser[Web browser] <-->|HTTPS| Edge
```

The handset's active relay session handles local contact. Sync is an independent HTTPS operation, triggered manually in the MVP. A phone can relay between clusters by moving between participating devices. In cluster mode one elected cluster gateway per cluster also scans for other clusters' gateways and exchanges queues with them. The delivery ladder's direct layer uses the same HTTPS operation. Unqualified "gateway" in these documents means the uplink gateway, an enrolled phone that uploads to Part A. A cluster gateway is a transport role with no authority. An SMS ingress phone is an enrolled uplink gateway that also receives SMS. Gateway and rescue permissions may coexist on C for the demo, with separate credentials and actions. Normal deployment can use different phones. Deploy one app, one private PostgreSQL database and one small worker process using the same app build. Place signing and decrypting keys in the service runtime's protected configuration, separate from browser/static assets. Keep the public projection separate from operational serializers. No live map dependency is needed for the MVP.

| Owner | Responsibility and interface |
|---|---|
| Android link | Nearby discovery, connection, bytes and disconnect callbacks, plus the SMS send/receive adapter and the cellular-service check. Reports link state only and holds no policy. |
| Android protocol and storage | Signed packet verification, encounter scheduling, durable custody, status projection and sync handoff. |
| Layer selector and cluster role | Chooses direct HTTPS, SMS or mesh per request from link state, confirmation and priority. Computes the local role score, takes part in cluster gateway election and schedules inter-cluster exchanges. Holds no business authority. |
| SMS ingress | An enrolled phone with a SIM. Reassembles and pre-validates SMS packets, spools and uploads them through the normal batch endpoint, signs a gateway receipt after a durable spool write and optionally returns signed statuses by SMS from a local expiring reply map. |
| WASL intake | Batch ingest, key checks, source revision reduction, pending rescue events and scoped status retrieval. |
| Part A domains | Verified identity and coverage, assessment, quantities, inventory custody, volunteer eligibility, assignment and confirmation. All mutations use transactional commands. |
| Outbox signer | Signs committed intents, exposes only signed packets, and retries without changing event identity. |
| Public projection | Returns bucketed verified shortages, collection-point information and donor self-service controls. |

## Proposed baseline and alternatives

| Area | Choice | Trade-off |
|---|---|---|
| Android | Native Kotlin, Android resources, Room/SQLite, Nearby Connections P2P_CLUSTER, SmsManager and TelephonyManager for the SMS layer | Direct platform bindings and durable local state. Requires compatible Play Services handsets and actual radio tests. The SMS layer also needs a SIM, credit, SEND_SMS permission (RECEIVE_SMS for return statuses) and operator behavior checks; store policy for SMS permissions is not assessed. BLE GATT or Wi-Fi Direct is a fallback spike, with additional link and lifecycle work. |
| Protocol | Deterministic CBOR, libsodium primitives | One contract across runtimes and compact packets. Bindings and strict canonical validation are release gates. |
| Part A | Django server-rendered web and JSON/HTTPS endpoints, PostgreSQL | Built-in account/session foundations, one deployable application and relational locking. A TypeScript monolith with equivalent session, CSRF and transaction discipline is viable if it fits team skills better. A separate SPA or services would add interfaces to validate. |
| Reporting and jobs | SQL projections, PostgreSQL outbox + worker, manual sync | One authoritative store. Signer lag is visible, and database polling suffices for MVP. |
| Delivery | Ladder of direct HTTPS, then SMS to an enrolled ingress phone, then mesh. Escalate when no verified confirmation arrives and send critical requests on every eligible layer at once. | One signed packet and event ID on every carrier, so the server deduplicates. SMS costs credit and exposes the sender number to the operator and the ingress phone. Operator behavior is untested. |
| Mesh topology | Flat pairwise contact is the baseline. Cluster mode adds one elected cluster gateway per cluster that serves members and exchanges queues with other gateways. | Fewer redundant exchanges and a designated inter-cluster scanner. Costs election logic, one more consent and a concentrated metadata view at the gateway. Adds no reach where radios do not touch. |

Official documentation establishes the API foundations. Pin candidate versions after compatibility review. [Nearby overview](https://developers.google.com/nearby/connections/overview) · [Nearby strategy](https://developers.google.com/android/reference/com/google/android/gms/nearby/connection/Strategy) · [Room](https://developer.android.com/training/data-storage/room) · [Django transactions](https://docs.djangoproject.com/en/5.2/topics/db/transactions/) · [PostgreSQL locking](https://www.postgresql.org/docs/current/explicit-locking.html)

## Delivery ladder and clusters

```mermaid
flowchart TB
  P[Signed packet committed on the origin phone] --> D{Network path and enrolled bearer}
  D -->|yes| H[Direct HTTPS batch]
  D -->|no| S{Cellular check, consent and ingress number}
  S -->|yes| M[SMS to the ingress phone]
  P --> R[Mesh exchange armed while relay mode is on]
  H --> V{Verified PLATFORM_RECEIVED}
  M --> V
  R --> V
  V -->|no, timeout| E[Escalate to the next eligible layer and keep retrying]
  V -->|yes| Z[Stop sending on every layer]
```

One signed packet, one event ID and the same bytes travel on every carrier, so the server deduplicates by event ID whichever layer delivers first. A layer being available does not mean the request got through: the selector escalates when no verified confirmation arrives and sends critical requests on every eligible layer at once. SMS needs cellular service and credit and does not count toward the offline relay gate. [03-wasl-protocol.md](03-wasl-protocol.md) holds the selector, the SMS carrier and the cluster rules.

```mermaid
flowchart LR
  subgraph K1[Cluster 1]
    A1[Origin member] --- G1[Cluster gateway 1]
    M1[Member] --- G1
  end
  subgraph K2[Cluster 2]
    G2[Cluster gateway 2 and uplink gateway] --- M2[Member]
  end
  G1 <-->|Inter-cluster exchange| G2
  G2 <-->|HTTPS when connected| Platform[Part A coordination]
```

In cluster mode each cluster elects one cluster gateway. Members sync with it in short sessions and gateways exchange queues with other clusters' gateways. With no gateway the phones fall back to flat pairwise contact. In the three-phone demo B can be the cluster gateway for the cluster of A and B, and C the second cluster's gateway that is also the uplink gateway, so the A to B to C sequence also shows an inter-cluster exchange. Roles can be set manually on the phones if automatic election is not ready.

## Offline request through verified intervention

```mermaid
sequenceDiagram
  participant A as Origin phone
  participant B as Relay phone
  participant C as Rescue and gateway phone
  participant P as Part A
  participant O as Scoped operator
  A->>A: Commit signed encrypted SOS
  A->>B: Transfer during first offline encounter
  B-->>A: Custody after commit
  Note over A,B: A disconnects and B retains the packet across restart
  B->>C: Transfer during second offline encounter
  C->>C: Verify, decrypt addressed SOS, log signed local action
  Note over C: Qualified local response may begin offline
  C->>P: Restore internet on C and upload SOS and action
  P->>P: One report per request, append local evidence, queue platform receipt
  O->>P: Verify assessment, assign responsibility and confirm outcome
  P->>P: Commit business effects and status intent
```

## Reverse path

```mermaid
sequenceDiagram
  participant P as Part A and signer
  participant C as Gateway phone
  participant B as Relay phone
  participant A as Offline origin
  P->>P: Sign committed platform status
  C->>P: Fetch statuses for uploaded request
  P-->>C: Scoped page of signed ACK packets
  C->>C: Commit packets and cursor
  C->>B: Forward during offline contact
  B->>B: Verify, persist, apply terminal tombstone when eligible
  B->>A: Forward during later offline contact
  A->>A: Verify issuer and revision, then show source, outcome and time
```

On the SMS layer the ingress phone fetches signed statuses with the grant it holds for that packet and may return each signed ACK packet by SMS to the sender number kept in its local reply map. The origin accepts such a text only if the packet verifies, so the carrier and the sender number carry no authority. The platform never receives the number.

## Donation to delivery

```mermaid
sequenceDiagram
  participant O as Association
  participant P as Part A
  participant D as Donor
  participant F as Assigned volunteer
  O->>P: Verify need for 100 blankets and allocate 40 eligible units
  D->>P: See aggregate shortage and pledge 60 units
  O->>P: Receive 50 physically and convert them to allocated stock
  P->>P: Remaining 10 pledge units expire
  O->>P: Assign eligible volunteer to the mission holding 90
  F->>P: Accept, then report 90 handed off
  O->>P: Confirm 90 against dispatched custody
  P->>P: Remaining 10 and uncovered 10, with progress ACK if linked
```

The 40 and 50 may be held for the same open mission before volunteer assignment. Mission assignment reuses those allocations. A separate rescue outcome can close a rescue request only when independently verified.

## Scope and assumptions

- **Official requirements** include offline phone-to-phone exchange, meaningful integration, secure roles/accounts, accessible Arabic RTL and the required submission package. The hardware platform and specific feature choices are flexible.
- **Accepted product constraints** include WASL V2, scoped offline decryption, durable opportunistic relay, donor guidance tied to verified unmet demand, auditable custody, human verification and a safe public view.
- **Proposed MVP** covers a simple report and verification queue, single-region donation/stock balancing, one mission with basic qualification and delivery, Arabic RTL flows, real phone relay with reverse ACK and a synthetic offline rescue credential. The SMS layer and cluster mode are P1 additions on top of the flat relay baseline. They never replace the physical three-phone relay gate. Transfer execution, richer identity review and alerts use the full designs with priorities in [07-validation.md](07-validation.md).
- **Full design** includes multi-organization transfers, identity merges and reversals, coverage and feedback, multiple scoped rescue keys and reconciliation of competing actions. Optional portable relay devices adapt the link. The current design leaves advanced optimization, richer matching and budget guidance as optional read-only extensions.
- **Assumptions** are three provisionable Android handsets, one SIM-equipped ingress phone for the SMS layer, one configuration for the demo region and an HTTPS path for C after offline relay. The task sheet lists 24 and four people. The plan provisionally interprets 24 as hours, with skills, device inventory, hosting and event rules still open.

Start review with [08-decisions.md](08-decisions.md). Detailed contracts live in [data](01-domain-data.md), [API](02-api-integration.md), [protocol](03-wasl-protocol.md) and [security](04-security.md). The [UX](05-ux-flows.md), [implementation plan](06-implementation-plan.md) and [validation matrix](07-validation.md) describe delivery and verification.
