# Implementation plan after approval

**Proposed.** The task sheet lists 24 and four people. If the team confirms 24 hours, use the checkpoints below. Skills, device access, hosting and event rules are open. A person can cover more than one workstream. Learn feasibility before extending scope.

## Proposed repository layout and contracts

| Directory | Ownership and boundary |
|---|---|
| android/app | Android screens, lifecycle and Nearby adapter and permission state. Kotlin protocol module interfaces for bytes and queue events. |
| android/wasl | Canonical codec, trust checks, durable queue, projection and HTTPS sync adapter. Crypto binding limited to primitive calls. |
| platform/relief | Django accounts and scoped domain commands, website and APIs, PostgreSQL data, public projection and tests. |
| platform/wasl | Batch ingest, packet verification/decrypt, conflicts and committed status signing. Interfaces call relief commands rather than bypassing scope/quantity guards. |
| protocol/fixtures | Versioned schema reference, synthetic byte fixtures and cross-runtime acceptance cases. |
| docs | Architecture, reproducible demo, participation requirements and submission material. |

```mermaid
flowchart LR
  D[Three phones and roster] --> L[Offline link and separated contacts]
  F[Wire contract and fixtures] --> K[Android and server crypto compatibility]
  L --> Q[Durable relay and reboot]
  K --> Q
  Q --> I[Ingest, initial report and reverse status]
  K --> I
  S[PostgreSQL and scoped accounts] --> N[Need, pledge, ledger and mission commands]
  S --> I
  N --> O[Verified outcome and outbox]
  I --> O
  O --> R[Offline return and full rehearsal]
  K --> C[Offline rescue prototype]
  C --> R
```

## First spikes and pass gates

1. **Three phones and direct link.** Inventory Android/Play Services/ABI and battery settings. Load the app before isolation. Disable internet and mobile service. Test transport pairing, callbacks, sequential A–B and B–C, size limits, disconnect, and restart B with stored bytes. Repeat reverse B path and prove A and C did not meet. Use physical separation and logs of link pairs only.
2. **Crypto and byte contract.** Verify supported Android artifact for device ABIs, PyNaCl raw formats, Android secure wrapping and deterministic encoder. Both ends produce/verify signatures and open each other's addressed ciphertext. Test terminal signer authority, two recipients and largest permitted frame. Test initial no-fix and Arabic UTF-8 text.
3. **Round-trip integration.** Restore internet only on C. Upload twice. Durable receipt/status returns on same offline contacts. Test cursor gaps across signer lag and process crash. Execute one device-enrolled offline action and later sync it against a competing or newer server record.
4. **Transactional ledger.** Use real PostgreSQL for competing commands, partial receipt, lost response, partial delivery and reconciliation. Reject UI-only assignment and quantity checks.

## Conditional 24-hour checkpoints

| Window if confirmed | Result | Workstreams |
|---|---|---|
| H0–H3 | Device and binding gates, protocol schema frozen, host connection and database verified | Android/radio, protocol/trust, Part A/domain, integration/QA and demo logistics |
| H3–H9 | Durable A–B–C relay, one backend report, initial signed return packet, and verified need and pledge balanced in DB | Android queue and UX, integration ingestion, backend domain/account scopes, and UX/QA |
| H9–H16 | One assigned mission, partial receipt and delivery, coordinated outcome ACK. Addressed rescue action and sync or documented target gap | Join mobile/server work at round trip, with domain transactions and Arabic screens in parallel |
| H16–H21 | Rehearse three-device slice, exercise failure cases and freeze behavior | All workstreams use [07-validation.md](07-validation.md) for evidence |
| H21–H24 | Package judge setup, short video and written submission, with time for repeatable demo | Integration/QA owns release rehearsal, with domain/protocol owners checking claims |

Use one protocol contract owner before splitting runtime work. Keep independent front-end motion limited to screens needed by the vertical slice. Demo synthetic setup provisions least-privilege test users, gateway bearer and rescue roles before isolation. Provide ready-to-use demo-role sign-in information through the judge setup or isolated seeded access, with secrets generated outside tracked files and promptly rotated or expired after use. Keep maps, advanced matching, optional hardware, QR identity, alerts, cancellation UX, volunteer team composition and rich public analytics behind P0 completion. Full transfer workflow remains P1.

### Fallback and cut line

- If P2P_CLUSTER fails on available devices, try a proven local point-to-point adapter via BLE or Wi-Fi Direct with the same queue and code comparison flow and retain live three-physical-phone forwarding. A LAN, QR or simulator demo can debug the stack but must be disclosed as a gap if physical offline multi-hop cannot be shown.
- If the Android crypto binding fails, select a supported libsodium wrapper or minimal vetted native bindings and repeat byte-vector tests. No plaintext mode or unverified closure.
- If scoped rescue or reconciliation fails the spike, demonstrate encrypted platform-only receipt via enrolled gateway and explicitly mark FR-B06, FR-I03 and T07 unmet. Keep reverse ACK and truthful status. Do not represent this fallback as completed WASL V2 scope.
- If external hosting is unavailable, use a private laptop-hosted instance over an isolated demo HTTPS network that only C and the web operator join after offline transfer. A and B stay internet-offline. Document local host constraints and certificate setup. Keep screen recording of an actual rehearsal as a backup, with environment and any gaps disclosed.

## Test, deploy and submission checklist

- Plan an isolated seeded environment with PostgreSQL, app, signer and ingress. Set safe request limits and health checks, test backup/restart and credential provisioning. Capture only sanitized experiment evidence.
- Run unit checks for wire/role rules, PostgreSQL concurrency and API retries, Android persistence and physical encounter tests. Use independent accounts for access-denial testing and Arabic RTL manual review. The architecture phase ran none of these tests.
- Prepare GitHub README, architecture diagram, setup/run/test steps, test-role access and dependencies/AI disclosure. Core code starts during the hackathon subject to event rules.
- Prepare a solution document within five pages covering existing solutions, differentiation, architecture/rationale, impact and sustainability, and an Algeria pilot grounded in field input. Verify solution comparisons and document field research before making claims. No partner or interview is confirmed. Locate the detailed Hacker Guideline and confirm eligibility, submission logistics and deadline with organizers. Prepare a 3–5 minute working-product video. Figma is optional. See the official Connected Relief challenge brief, pp. 5–9.
