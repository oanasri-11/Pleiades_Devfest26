# Security and trust

**Proposed.** Use signatures for byte integrity and origin continuity, credential checks for action authority, and field verification for real-world claims. Keeping these checks independent prevents a transport receipt or a signed civilian report from authorizing assistance records.

```mermaid
flowchart LR
  subgraph U["Untrusted participants"]
    A[Anonymous origin]
    B[Ordinary relay or cluster gateway]
    G[Transport gateway or SMS ingress phone]
  end
  subgraph R["Scoped offline trust"]
    DR[Rescue signing and decryption keys]
  end
  subgraph S["Trusted server boundary"]
    Ing[Ingestion and domain authorization]
    P[Platform recipient and signer]
    DB[(Restricted database)]
  end
  T[Offline enrollment root] -->|Signed directories and credentials| U
  T -->|Signed credentials| R
  T -->|Platform keys certified| S
  A <-->|Sealed SOS and signed statuses| B
  B <--> G
  B <-->|Only addressed SOS decrypts| DR
  G -->|Opaque HTTPS upload| Ing
  DR -->|Signed events and scoped evidence| Ing
  Ing --> P
  P --> DB
  Ops[Scoped staff] -->|Authenticated web| Ing
  Pub[Public or donor] -->|Aggregate only| Ing
```

## Role and action matrix

Every human authorization evaluates membership status, action, organization and region, plus assignment/resource grants where needed. Device identity, online user and organization membership are distinct records. A credential plus a valid signature grants only its enumerated action.

| Actor | Permitted | Scope and enforcement |
|---|---|---|
| Affected person | Create, update or request cancellation and view own ACKs | Own locally retained request key/record. Optional authenticated online services use separate case grants. |
| Public/donor | Browse aggregates, create pledge and manage own commitment | Session or opaque management token for self-service, with only aggregate shortage access. |
| Community reporter | Submit report | Submit-only within configured org/region or limited community channel. No self-approval by default. |
| Field assessor | Record beneficiary/area assessment, verify with delegated permission | Assigned region or case with separate verifier permission and provenance. |
| Volunteer | Maintain profile, respond to assignment, report progress and delivery | Own profile and assigned mission. Server rechecks qualification and availability. No self-granted professional credential. |
| Association operator | Verify scoped reports, manage stock/pledges/missions and confirm evidence | Verified org membership plus job permissions. Other organizations' stock requires explicit command authority and custody acceptance. |
| Rescue clinician/field team | Respond and record local evidence, submit evidence later | Authenticated device unlock, eligible region and actions, addressed recipient key and qualified operator. Offline events have provisional business effect. |
| Coordinator | Cross-org operational read, scoped coordination and conflict review | Explicit regional/resource grants. Organization stock owner retains control unless action delegated. No automatic medical or command authority. |
| Administrator | Manage users, orgs, roles, directories and auditing | Separate purpose-scope grant for sensitive case detail. Protect root signing and audited provisioning workflow. |
| Relay/upload gateway | Opaque custody/upload and scoped status fetch | No decryption. An enrolled receipt-only signing key can attest durable gateway queue receipt. Online upload token cannot issue any signed ACK. |
| SMS ingress phone | Receive SMS text, reassemble, pre-validate and upload opaque packets, and return signed statuses by SMS | Enrolled transport bearer and receipt key. No decryption. Sees sender numbers and keeps them only in an expiring local reply map. Can issue no ACK other than the gateway receipt. Strict body pattern, size limit and per-hash rate limit. |
| Cluster gateway | Transport role: serve cluster members in rotation and exchange queues with other clusters | Any consenting participant. No decryption and no authority. Role and score are unauthenticated hints. Tenure and session budgets are capped. |
| Platform signer | Sign committed accepted/operational/terminal intents | Dedicated environment key, domain-authorized outbox only. No arbitrary sign endpoint. Alert roles are separate. |

## Cryptography and credential lifecycle

Use libsodium Ed25519 detached signatures, libsodium X25519 sealed boxes for content keys and XChaCha20-Poly1305 for authenticated private content. Use SHA-256 for packet digest and request key binding. Treat lib outputs as raw bytes per [03-wasl-protocol.md](03-wasl-protocol.md). Python binding candidate is PyNaCl. Use byte-level fixture interop with Android candidate binding or a small interface to the vetted native library. Do not implement an algorithm. [PyNaCl public-key API](https://pynacl.readthedocs.io/en/latest/public/) · [PyNaCl AEAD API](https://pynacl.readthedocs.io/en/latest/secret/) · [PyNaCl signature API](https://pynacl.readthedocs.io/en/latest/signing/)

1. **Bootstrap trust.** APK contains a pinned deployment root public key and year/region-configured signed bootstrap manifest with platform recipient and platform status verifier. Verify a separately domain-separated deterministic CBOR signed directory under that root. Directory fields include deployment identifier, monotonic directory version, issued/not-before/not-after, complete trust/key records, SMS ingress number records (E.164 number, receipt key ID, region and validity) and revocation list. A key record has ID, algorithm/key bytes, organization and device reference where applicable, action set, region scope, validity interval and linked rescue encryption/signing IDs if applicable. Generate records with distinct purpose keys. Persist highest verified directory version and trusted revocations, validate root and all enums, reject rollback. Root private key is outside the serving process and never shipped. MVP uses a small static signed directory, distributed before field test on all three phones and in Part A. Directory refresh and proof of current time can occur at reconnection or supervised provisioning. No credentials attached by unknown peers are trusted.
2. **Enroll rescue and gateway devices.** Authorized administrator checks human credential, organization and territory. Generate device-local signing and decryption keys separately, prove possession to enrollment with distinct signing challenge or encrypted challenge, install public certification and device-local protected material, record expiry and authorized actions. MVP synthetic rescue key resides only on the C rescue installation. Its separate gateway receipt key can attest spool custody. Origin uses its own new key per request, independent of enrollment.
3. **Select the rescue recipient offline.** The origin selects a configured region (with a coarse location suggestion if available). From a verified, fresh directory select one active rescue key whose scope matches. Prefer the configured regional roster order with a visible selection. Ask for region confirmation when ambiguous. Save the selected recipient and signing identity mapping with the origin request revision. The responder validates recipient, credential, known region, role and operator assignment before unlocking plaintext for use. Use local directory/access policy to gate the decrypt operation. Geography and revocation of copied keys remain operational risks. With no eligible rescue key use the valid pinned platform recipient and show platform-only mode. If no usable platform recipient exists, retain a locally wrapped draft, show why sending is unavailable and refresh provisioning when possible.
4. **Store and rotate.** Wrap libsodium private material and encrypted private local data with an Android Keystore AES-GCM key and fresh nonces, with associated data binding record and purpose. Use private app storage, exclude protected data from backup, restrict exports and require local unlock for rescue actions. Device hardware/biometric properties vary. Verify them before asserting support. Backend unwraps recipient/signing keys only in designated service components. Rotate through signed directory versions and retain eligible old public verification keys and decrypt-only keys for in-flight ciphertext during a controlled overlap. Stop new encryption to retired/expired keys. If a rescue credential expires, normal office review may use platform-held evidence while rescue permissions remain expired. If an origin key is lost, retain any safely readable local history, use a new request for new reports and let an authorized operator review linkage. [Android Keystore](https://developer.android.com/privacy-and-security/keystore)
5. **Time and revocation.** At online enrollment/sync, get trusted UTC over authenticated HTTPS, bind it to current boot elapsed time and record a wall checkpoint. Same-boot monotonic anchor is preferred. After reboot a forward-moving plausible wall clock against a previously verified checkpoint is allowed for *read-only* validation of known signed statuses and stale suppression, within configured directory validity and bounded outage horizon. Display uncertainty and hold privileged packets if continuity is questionable. No initial trusted clock means relay opaque civilian packets under local caps. Use the pinned platform recipient only while its bootstrap validity is plausible, otherwise retain a draft. For rescue selection and privileged offline decrypt/sign require a still-fresh anchored clock, valid directory and credential. This can disable local rescue on a reboot until trusted re-provisioning. Receivers check signed issue time within certificate validity and packet lifetime, and current known revocation before publishing status. Unavailable refresh, time rollback or a compromised device creates residual risk. Revocation takes effect server-side on reconnect and with the next trusted update. Hold unknown/expired scope and revocation conflicts for review.

Exact key, directory and grant windows are operating policy to approve. MVP establishes the trust and validity window before the radios are isolated. Check clock consistency, packet age and roster validity on the actual phones. A relay B reboot uses the cached verification rules with public verification material.

### ACK authorization and offline reconciliation

Verify deployment root, signing credential role, issuer ID, action, scope and signature. The same checks apply to a status that arrives by SMS or HTTPS; a sender number or carrier never carries authority. A recipient device can match its certified rescue scope against decrypted location context. At the origin, require the rescue ACK issuer to be linked to the rescue recipient in that revision and in the selected region. At the server, match the recipient, revision, authorized region and record of enrollment. An opaque relay can validate the signature and certificate class, but treats rescue status scope as provisional until validated by an endpoint. Only the platform-wide authorized outcome signer can issue wire closure. A gateway receipt from an enrolled organization certifies that gateway's queue only. Freshly signed closure can coexist with historical competing local evidence without erasing it. Revoked or out-of-scope evidence can enter a review queue, with no accepted operational projection.

## Online controls and threats

Use Django Argon2id configuration with supported library installed during implementation, secure HTTP-only SameSite session cookies, HTTPS, CSRF, session rotation/revocation, throttling and configurable expiry. Use parameters/ORM for business queries, output escaping for human text, server-authorized filtering, and independent service credentials. Verify deployment settings, allowed hosts, backups and environment secrets during the deployment spike. [Django password management](https://docs.djangoproject.com/en/5.2/topics/auth/passwords/) · [Django sessions](https://docs.djangoproject.com/en/5.2/topics/http/sessions/)

| Threat | Control and residual risk |
|---|---|
| Curious relay or gateway | Sealed payloads and wrapped local records. Request linkability, endpoints, length, priority, times and certificate metadata remain exposed. Use random aliases in advertising. Nearby SDK may collect product diagnostics according to device settings. [Nearby data collection](https://developers.google.com/nearby/connections/overview) |
| Tampering, fake ACK or cross-scope use | Canonical signatures, purpose/certificate checks, revision matching and bounded replays. Invalid envelopes and unqualified outcomes never reach authoritative state. |
| Flood, Sybil, anonymous upload abuse | MVP enrolled upload. Full anonymous intake uses request size/depth/count limits, edge source rate and concurrency caps, global verification/decryption/admission budgets with an authenticated reserved lane, bounded per-peer queues and duplicate caches. Keep quotas across restarts, reject before expensive work when over budget, monitor sanitized counters. Source IP throttling can harm shared networks, and fresh keys cannot reliably identify people. Tune via synthetic tests. |
| Malicious relay/jamming | Bounded replication across encounters, human mobility and alternative paths. Link confirmation reduces unintended peers. Any peer can still drop traffic. |
| Stolen phone/role misuse | Revocation, device unlock, distinct roles, constrained claims, no terminal rescue signature, bounded keys and audited review. A copied private key can expose previously captured ciphertext. |
| False field report / conflicts | Role-signed provenance, independent verification, separate observation and confirmed quantities, human duplicate/link review. Clinical urgency remains a qualified judgment. |
| Public re-identification / leaked diagnostics | Safe publication windows, suppression and coarse aggregation, no sensitive response text or per-victim filters in public APIs, sanitized metrics. Review error messages, traces, crash reports and SDK telemetry. |
| SMS exposure and spoofing | Content stays sealed, but the operator and the ingress phone see the sender number, time and length, and the number is a stable identifier. Ingress numbers come only from the signed directory so a user cannot be steered to a rogue number. Authority comes from signatures, never from a sender number, so spoofed status texts are ignored. Numbers live only in the ingress phone's expiring reply map. Residual: operator metadata and a seized ingress phone. |
| SMS flood and cost abuse | Strict pattern and size limits, at most seven segments, a reassembly timeout, a per-sender-hash rate limit and reserved capacity for authenticated lanes. At most two sends per revision on the origin side. Residual: shared SIMs and SIM-box behavior are untested. |
| Rogue or failed cluster gateway | Role and score are hints with no authority. Handoff keeps custody until a verified receipt or tombstone, so a gateway that drops packets delays a request but does not erase it. Rotation and tenure caps limit concentrated metadata. Election flapping and inflated scores are bounded by margins and rate limits. Residual: the gateway sees queue metadata for its cluster. |

## Planned security tests

Inspect relay packets, Room records, gateway HTTP traffic and logs for exposure. Test altered ciphertext/signed policy, wire bounds, replay, fake closure, old directories, known revocation, wrong region, expired cert, clock rollback, C reboot, rotated platform key and origin key loss. Attempt cross-organization reads/writes, grant/cursor substitution, unauthorized assignment, cross-role status event issuance, session misuse and flood of invalid signatures. Confirm signature coverage and test encrypted records plus backup exclusions. For public intake, test overload rejection and continued authenticated processing under shared-network traffic. Add SMS and cluster tests: malformed, oversized, replayed and fragmented SMS bodies, spoofed status texts, a wrong or unsigned ingress number, reply-map expiry, election abuse with inflated scores, a gateway that drops traffic and withdrawal of consent. Production enrollment governance, data rules and independent review precede real-user use.
