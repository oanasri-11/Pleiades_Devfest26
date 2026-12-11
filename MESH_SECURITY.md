# WASL BLE mesh: security notes

Code: `android/app/src/main/kotlin/dz/pleiades/wasl/mesh/`. Tests: `android/app/src/test/.../mesh/MeshProtocolTest.kt` (JVM, real libsodium via lazysodium).

## What is implemented
- **Transport**: native Android BLE GATT (no Play Services, no Nearby). Every phone is advertiser + scanner + GATT server + GATT client. One active connection; serialized writes/notifications; connect timeout; bounded retries; per-peer cooldown.
- **Protocol**: HELLO → INV (≤48 ids, priority order) → WANT (≤16) → ITEM (one at a time) → RECEIPT → DONE. Fragmentation by negotiated MTU (≤64 fragments), bounded reassembly with timeouts.
- **Confidentiality**: payload sealed with libsodium `crypto_box_seal` to the pinned backend X25519 key. Relays and originator storage hold ciphertext only.
- **Integrity**: Ed25519 over `"WASL-ENV-1\0" || signed header || sealed payload`. Signed: version, id, type, priority, lifetime, max hops, sender pk, recipient key id (SHA-256(box pk)[:8]), payload. A fresh signing key is generated per request; its private key is stored only wrapped with a non-exportable Android Keystore AES-256-GCM key.
- **Mutable (untrusted) metadata**: hop count and cumulative age. Not signed, not tamper-proof; retention is capped by *local* time (72 h) regardless.
- **Dedup/anti-replay**: persistent id + content-hash records kept 7 days (longer than max lifetime). Same id + same content → ignored; same id + different content → rejected.
- **Anti-flood**: size/structure checks before any crypto; per-connection and global byte buckets; global message bucket; per-session quota; unsolicited items rejected; fragment/transfer limits; relay storage caps (200 msgs / 200 KB); own messages (≤20) are never evicted by relay traffic; full store rejects instead of evicting, so declared priority cannot buy space (priority only orders forwarding).
- **Acknowledgments**: transport receipt (peer persisted it) can only move own message CREATED → RELAYED. PLATFORM_RECEIVED / CLAIMED / RESOLVED require a backend-signed ack verified against the pinned Ed25519 key, referencing a known message id, with per-message increasing `seq`; stale, conflicting and regressing acks are rejected. RESOLVED on a relay deletes the ciphertext (tombstone) and keeps dedup/ack records for the retention period.
- **No plaintext fallback**: with no pinned key, release builds refuse to create a message. Debug builds use a discarded throwaway key, only for the debug "test SOS".

## Limitations (be honest about these)
- BLE transport is **untested on hardware**.
- Anonymous signatures prove integrity relative to a throwaway key only; they do not identify the civilian or prove the emergency is real. Anyone can create valid SOS messages (spam), limited only by rate limits.
- Hops/age are forgeable. A malicious relay can reset age or hops. Mitigated only by local retention caps, the signed lifetime, and backend idempotency.
- Transport receipts are unauthenticated: a malicious peer can falsely make an own message show RELAYED. It can never produce CLAIMED/RESOLVED.
- A relay can silently drop or delay messages; nothing here detects it.
- Dedup records expire after 7 days; a replay after that is only stopped by backend idempotency.
- BLE link-level encryption/pairing is not used; peers are anonymous and untrusted, and all protection is at the message layer. Metadata (message ids, sizes, sender signing pk, timing, hop counts) is visible to relays and to BLE eavesdroppers.
- No forward secrecy and no key rotation: compromise of the backend box key exposes all stored/captured payloads. The keys are pinned at build time; changing them needs a new app build.
- The app's own local request store (existing SharedPreferences JSON) still holds the person's own request in plaintext on their own device; the mesh store does not.
- Foreground only; Android may throttle scanning; one peer at a time.
- Acks use a per-message increasing seq check. The backend should issue a global monotonic counter (which satisfies this).
- Existing request-status UI is **not yet** driven by mesh states (visible only in Mesh debug). Real requests are handed to the mesh (`AppViewModel.recordRequest`) only when a backend key is pinned.

## Backend contract (NOT implemented: backend owned by another team member, and `routes/offline.py` explicitly defers packet ingestion)
Keys (provisioned to the app at build time, base64 raw 32 bytes): `wasl.backendBoxPk` = X25519 public key (libsodium `crypto_box_keypair`); `wasl.backendSignPk` = Ed25519 public key (`crypto_sign_keypair`). Private keys stay on the backend only.

**Envelope binary (big-endian)**: `ver u8=1 | id[16] | type u8=1 | prio u8(0-3) | lifetimeSec u32 | maxHops u8 | senderPk[32] | recipientKid[8] | payloadLen u16 | payload (crypto_box_seal ciphertext) | sig[64] | hops u8 | ageSec u32`. Signature = Ed25519 detached over `"WASL-ENV-1\0"` + all bytes from `ver` through the end of `payload`. Backend must verify this signature, check `recipientKid == SHA-256(boxPk)[:8]`, open the sealed box, and validate the JSON plaintext: `{ref?,cat,urg,people,lat,lon,acc,loc,note,rev}`. Ignore `hops/ageSec`.

`POST /offline/packets` (HTTPS, no account; `Idempotency-Key` header):
```
{"packets":[{"id":"<hex16>","envelope":"<base64 envelope>"}]}
→ 200 {"results":[{"id":"<hex>","status":"accepted|duplicate|rejected","reason":"..."}],"acks":["<base64 ack>"]}
```
Must dedupe by `id` (idempotent; same id+same bytes → `duplicate`; same id + different content → `rejected`), apply abuse controls, create at most one case per id.

`GET /offline/acks?since_seq=N` → `{"acks":["<base64 ack>"]}`

**Ack binary (98 bytes)**: `ver u8=1 | msgId[16] | state u8 (2 PLATFORM_RECEIVED, 3 CLAIMED, 4 RESOLVED) | seq u64 | issuedAtSec u64 | sig[64]`; sig = Ed25519 over `"WASL-ACK-1\0"` + the first 34 bytes. `seq` must increase for each ack the server issues for a message (a global counter is fine); state must never regress.
