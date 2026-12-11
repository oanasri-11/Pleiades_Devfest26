# WASL offline protocol v1

**Proposed.** Store, carry and forward over intermittent authenticated encounters. The transport has no routing or business authority. Any compatible participating phone can cross clusters while moving. Optional vehicle phones or portable radios use the same custody contract, with a separate feasibility review for framing, regulation and power.

## Link and encounter

The adapter exposes `advertise/discover`, `connect/accept/reject`, `send(bytes)`, `onData(bytes)` and `disconnect`. Use Nearby Connections P2P_CLUSTER with BYTES payloads. Advertise a common app service ID and random encounter alias, never a name or location. Use the SDK's comparison digits and explicit acceptance at both ends for the MVP. Full operation continues to support user-approved opportunistic contacts. Unattended unknown-peer relaying requires a separate link authentication decision. Individual transport acceptance confers no trust in the person or role. Validate permission, Bluetooth/Wi-Fi state and Play Services compatibility on the actual devices. Keep emergency/relay mode visibly active in the foreground. Persist on stop, release radio sessions, then resume manually. Tune scan intervals and pauses after device measurements. Android's runtime requirements vary by OS and target. [Nearby permissions](https://developers.google.com/nearby/connections/android/get-started) · [Nearby connection authentication](https://developers.google.com/nearby/connections/android/manage-connections) · [Nearby data types](https://developers.google.com/nearby/connections/overview)

| Frame | Array layout and semantics |
|---|---|
| HELLO 0 | `[0,version,nonce16]`. Fresh local nonce, single accepted version, abort incompatible peers. All further frames are bound to this accepted connection instance and reset at disconnect. |
| INVENTORY 1 | `[1,page,entries]`, up to 32 `[eventId,digestPrefix8]` pairs. Up to two pages per direction per encounter. Advertise eligible queue content only, rotating the start locally between contacts. |
| REQUEST 2 | `[2,eventIds]`, max 16 requested IDs for this encounter, selected from offered eligible entries absent locally. Known ID with different digest prefix merits bounded collision check. |
| CUSTODY 3 | `[3,eventId,digestPrefix8,result]`, result 0 stored or 1 identical already durably held. Matched only to an outstanding transfer on that connection. |
| DATA 4 | `[4,hops,ageSeconds,packetBytes]`. Both counters unsigned and mutable. Send only requested data. |

Start with proposed limits of 1,024 bytes per frame, 768 bytes per signed packet, one active peer, 16 DATA per direction per encounter, bounded timeouts and token buckets for invite/frame/verification work per link and globally. Use connection timeout and bounded retry with jitter across later encounters. Stop after protocol violations or work budget exhaustion. Credits and offer rotation favor terminal/response packets, originating SOS and critical reports, with reserved turns for ordinary traffic and oldest waiting packets. Reported priority is untrusted. Bound urgent admission separately. Avoid deterministic starvation by rotating old items past the inventory cap. Origin's first transmission uses hop 1. Increment exactly once per forwarding send, retrying the same hop for the same custody. Store even at hop limit if locally useful, but never forward again.

## Wire packet

Use RFC 8949 core deterministic CBOR and definite arrays, shortest integers and lengths, opaque bytes and valid UTF-8. V1 permits no maps, tags, floats, indefinite fields or unknown/trailing elements. Check structural bounds and decode/re-encode equality before signature verification. Limit nesting to eight containers including the frame, and choose a decoder or bounded pre-parser that enforces these limits before allocation. Ranges are enforced in addition to CBOR types. A signed packet is `[core, sig64]`.

```text
core = [1, type, eventId16, requestId16, revision, priority,
        issuedAt, ttlSeconds, hopLimit, signer, body]
type: 0 SOS, 1 UPDATE, 2 CANCEL, 3 ACK, 4 ALERT
signer: originEd25519Pub32 for types 0..2; certified keyId16 otherwise
eventId: random 16 bytes; requestId: first 16 bytes of
         SHA-256(ASCII("WASL1-RID") || originEd25519Pub32)
revision: uint32, SOS = 1, UPDATE/CANCEL >= 2, ACK >= 1
          ALERT uses revision 0 and all-zero request ID
priority: 0 routine, 1 urgent, 2 critical
issuedAt: uint32 UTC epoch seconds
ttlSeconds: 1..259200; hopLimit: 1..8
sig: Ed25519 detached over ASCII("WASL1-PACKET") || canonicalCBOR(core)
```

Use distinct keys by purpose and a deployment-specific Nearby service ID. Trust roots and issuer-directory mappings are deployment-specific. A separate key per origin request gives a random-like request ID that is bound to its signing key. Reserve the all-zero request ID for alerts. Compute canonical packet SHA-256 for full dedup digest. Mesh age and hop never enter the signature or status authority. [CBOR deterministic encoding](https://www.rfc-editor.org/rfc/rfc8949.html#section-4.2) · [libsodium signatures](https://doc.libsodium.org/doc/classical_cryptography/public-key_signatures)

| Type | Body and validations |
|---|---|
| SOS and UPDATE | `[nonce24, [[recipientKid16,sealedKey80], ...], cipherBytes]`. Unique keys sorted lexicographically by raw ID, mandatory current platform role plus at most one rescue device in v1. Each entry seals the 32-byte content key separately. Encrypt each revision with new random key and nonce. AAD is ASCII("WASL1-CONTENT") followed by canonical CBOR of the first 10 core fields as an array. The outer signature covers all recipient entries and ciphertext. |
| CANCEL | `[]`. Same origin key and higher revision, expresses withdrawal request. No private reason field. Send with origin dependencies where still eligible. |
| ACK | `[code,issuerSeq,detail]`. Positive uint32 sequence per (request ID, signing key). Detail is 0 unspecified or 1 partial assistance, limited to progress statuses. No site, victim reference, free text or quantities. |
| ALERT | `[regionId16,alertCode,text]`. Public guidance categories 0 warning, 1 shelter and 2 safety instructions. Limit text to 160 UTF-8 bytes and TTL to 86400 seconds. Verify region and action against the alert issuer. The alert is independent of private reports. |

Encrypted plaintext is `[category,urgency,peopleCount,condition,location,notes]` and ≤ 256 canonical bytes. Category 0 rescue, 1 medical, 2 water, 3 blankets/supplies, 4 food, 5 shelter, 6 other. Urgency uses the routing scale, but verified priority is separately decided in Part A. People count 1..65535 or null. Condition 0 unknown, 1 safe at present, 2 injured, 3 trapped, 4 other. Location is `[0]` no fix, `[1,latE7,lonE7,accuracyM,fixTime]` or `[2,manualText]`. Validate signed integer ranges for coordinates, uint16 accuracy meters or null and uint32 fix time or null. Manual text and notes each max 96 UTF-8 bytes, with the overall plaintext limit also enforced. Reject invalid or invisible-control input where unsafe for display. Preserve a GPS fix's age/accuracy. Unknown location is explicit. If recipient entry is missing or invalid, use valid platform-only encryption and disclose the reachability limitation.

### Byte accounting

Calculated bounds, with five-byte CBOR uint32 values for revision, issue time and TTL and a one-byte hop cap. Origin fixed overhead is 155 bytes inclusive of both array headers and signature but excluding body. Recipient entry is 100 bytes (one array header, 17-byte encoded key ID and 82-byte encoded sealed key). A 32-byte key plus 48 bytes of sealed-box overhead gives 80 bytes. The body adds 47 bytes outside entries and plaintext at its maximum encoding widths (array, nonce, recipient-array header, ciphertext length and 16-byte tag).

| Packet | Calculation |
|---|---|
| Two-recipient hard SOS upper bound | 155 + 47 + 2 × 100 + 256 = **658 bytes**. One recipient is at most **558 bytes**. |
| Representative two-recipient SOS | Plaintext `[3,2,4,0,[1,361500000,35000000,25,1795000000],"blankets"]` is 33 bytes. At rev 1 and TTL 86400, subtract four bytes for the short revision and one for the shorter ciphertext length. Total **430 bytes**, or **330** with one recipient. Synthetic coordinates. |
| ACK | Shorter signer entry reduces fixed overhead to 138. Body max 8 bytes, so **146 bytes**, or **138** with rev 1 and sequence 1. |
| DATA and inventory | Up to 11 bytes DATA wrapper, giving **669 bytes** at the maximal SOS. Two maximal pages travel as separate frames. Each 32-entry inventory array is 2 + 32 × 27 = 866 bytes before its short wrapper. |

Certificates come from provisioned directories and consume no packet bytes. The historic 512-byte hypothesis cannot accommodate the maximum V2 SOS. Validate these bounds with exact encoded fixtures and measure transfer overhead separately. [libsodium sealed boxes](https://doc.libsodium.org/doc/classical_cryptography/sealed_boxes) · [XChaCha20-Poly1305](https://doc.libsodium.org/doc/secret-key_cryptography/aead/chacha20-poly1305/xchacha20-poly1305_construction)

## Queue, relay and aging

Maintain Room tables for packet, seen-digest, request watermark, origin history and protected key ref, encounter retry metadata, pending trust/dependency and gateway spool. Use a transaction to store valid bytes, counters, eligibility, actual role projections and dedup state before custody. An already-seen ID without retained bytes yields no durable custody promise. An ordinary relay cannot decode content or establish factual truth.

Initial proposal is 256 queued DATA items and 256 KiB of DATA per handset, with protected quotas for own emergency entries and verified control packets. Cap peer-derived state, seen IDs and terminal watermarks independently (initially 4,096 seen IDs and 1,024 terminal watermarks). Apply early backpressure when protected storage is full and preserve unexpired verified tombstones. Prune expired soft entries and drop oldest low-priority traffic only within declared custody retention policy. Local custody is a point-in-time observation. Keep bounded metadata even if a nonessential payload is evicted. Origin history and operator evidence have separate user-visible retention and quotas.

On receipt track cumulative advertised age and increase it with elapsed monotonic time including sleep. Save age, last monotonic time, boot count and wall checkpoint. Process restart in the same boot keeps the same baseline. After device reboot add nonnegative plausible elapsed wall delta (minimum one second) without lowering stored age. If reboot time is unavailable or inconsistent, retain the packet and hold forwarding until a usable time estimate is restored. Test boot-count availability and permission for the chosen Android versions before adopting this storage design. On a plausible wall clock, enforce signed absolute deadline `issuedAt + ttlSeconds` independently of mutable age, with a proposed five-minute uncertainty/future-skew margin. On same-boot monotonic time with untrusted wall, age and local retention still apply, and packets are visibly time-uncertain. Server applies UTC freshness before creating any new report. An implausible origin time can be corrected by a new origin submission with an explicit warning to avoid duplicates. Urgent local escalation stays available when safely authorized. No expiry field authenticates a civilian clock. A malicious relay can reset counters or suppress traffic. Keep dedup keys and verified terminal watermarks for a proposed 96 hours from first valid acceptance, also honoring the later signed issue time plus that period when clock trust allows. As initial demo policy use 24-hour SOS/UPDATE/CANCEL and up to 72-hour ACK windows, with independent ACK issue time. Long outages and clock failures can cause packet loss or delayed processing. [Android clocks](https://developer.android.com/reference/android/os/SystemClock) · [Android boot count](https://developer.android.com/reference/android/provider/Settings.Global)

```text
on incoming DATA:
  check session, request credit, quotas, size, canonical schema and routing bounds
  verify signature, authority where known, and freshness policy
  if trust unavailable for a privileged packet: stage within a small quarantine; no custody
  in one local transaction:
    if event ID already committed: only identical retained bytes qualify for repeat custody
    otherwise reject stale copies covered by a trusted terminal watermark
    record eligible packet, seen digest, counters and local projection
    if this is a verified platform closure: store watermark and suppress covered packets
  after commit: reply CUSTODY only if bytes remain durably held
  if locally addressed and authorized: decrypt, validate schema and enable local response
```

The relay forwards an original SOS before its queued UPDATE/CANCEL if both are eligible and requested. Intermediate nodes may receive either order. Keep SOS while transmissible, coalesce older UPDATEs after a valid newer snapshot and honor duplicate/fork detection. Do not delete evidence. The server stages missing dependencies under quota. For an ACK referring to a future local revision, hold the status projection until request context catches up. Deliver outcome ACKs independently of the original SOS's remaining forwarding lifetime.

## Status reducer and terminal behavior

| Code | Authorized issuer and meaning |
|---|---|
| Local only | CREATED after origin commit, RELAYED after matched custody, and EXPIRED when eligible forwarding ends. |
| 1 GATEWAY_QUEUED | Enrolled receipt key, committed upload spool. |
| 2 PLATFORM_RECEIVED | Platform signing key after validated durable envelope intake. |
| 3 RESCUE_RECEIVED | Addressed rescue credential, verified payload and scope. |
| 4 LOCAL_CLAIMED, 5 LOCAL_IN_PROGRESS, 6 LOCAL_OUTCOME_REPORTED | Addressed qualified rescue credential, provisional local evidence. Display alongside any explicit platform assignment. |
| 7 CLAIMED, 8 IN_PROGRESS | Platform signature over persisted authorized operational decision. Detail 1 can indicate partial assistance while the request remains open. |
| 9 RESOLVED, 10 CLOSED_CANCELLED | Platform signature for current, verified terminal decision. Both act as terminal tombstones. Cancel requested is represented by origin CANCEL. |

Retain events by ID and issuer sequence. Hold competing valid bytes for the same request revision or issuer sequence as a conflict. Keep the last unambiguous authority projection and surface the conflict. Choose the highest valid platform sequence for operational display, independent of receipt states. The platform sequence allocator uses a single per-request publication sequence across credential rotation. Keep competing local claims separately for review and never let a local outcome or receipt replace platform state. Terminal ACK can arrive before the SOS at a relay. A trusted terminal ACK suppresses all origin revisions ≤ its watermark and forwards independently. A higher revision is conflicting evidence at the server, with no automatic reopening. Reopen by creating a new request ID and preserving linkage in authorized records. After local tombstone expiry, a stale copy still faces time, hop and remaining dedup checks. The server preserves its closure and replay controls. Key revocation updates invalidate affected pending trust projections and surface previous reliance for review.

## Interoperability and test-vector plan

Generate synthetic fixtures during the approved implementation phase. Use deterministic origin and recipient test keys derived from labeled fixture seeds in the harness. Allow a fresh sealed-box ephemeral key during generation, then freeze public packet bytes and expected decoded values. Never use fixture keys in the demo environment's operational credentials. Generate on each runtime and decode/verify on the other and compare raw CBOR, signed input, AAD, plaintext, lengths and final dispositions. Cover GPS/no-fix/manual Arabic text, 1/2 recipients, max packet, CANCEL, each ACK issuer, alert scope, wrong key, tampered ciphertext and routing counters, out-of-order revisions, wrong-role closure, expired and revoked keys, replay/collision, oversized and noncanonical encodings. Keep signed-vector inputs distinct from transport tests. All tests are planned.
