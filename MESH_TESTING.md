# WASL BLE mesh: physical-device testing

**Status: none of the physical-device tests below have been run.** The protocol, crypto and store logic is covered by JVM unit tests (`./gradlew :app:testDebugUnitTest`). The BLE transport (`mesh/BleMesh.kt`) compiles but has never touched a radio.

## Setup
- 3 Android phones (API 24+; API 31+ recommended), Bluetooth on, app installed: `cd android && ./gradlew :app:installDebug`.
- Debug builds with no pinned backend key use a throwaway encryption key whose private half is discarded, so test SOS packets are undecryptable. To pin the real key: `-Pwasl.backendBoxPk=<base64 X25519 pk> -Pwasl.backendSignPk=<base64 Ed25519 pk> -Pwasl.backendUrl=https://...` (or in `~/.gradle/gradle.properties`).
- Open **More → Mesh debug (BLE)** on each phone. Grant the Bluetooth permissions, tap **Start mesh**. Keep the screen on (foreground only).
- Emulators cannot advertise over BLE; use real devices.

## Tests
| Test | Steps | Expect |
|---|---|---|
| T1 direct | Wi-Fi, mobile data off, BT on. A: **Create test SOS**. Start mesh on A and B. | Within ~30 s B lists A's message id (same id, hops 1/6); A's row turns `RELAYED`. Transfer line ends `session complete`. |
| T2 multi-hop | A creates SOS, syncs to B. Stop mesh on A (or move away). Start C near B. | C shows the same id, hops 2/6. |
| T3 confidentiality | After T2, on a debug phone: `adb exec-out run-as dz.pleiades.wasl cat files/mesh_book.bin \| strings`. | No coordinates, notes or personal text; only binary. |
| T4 integrity | Needs a modified build or the unit test `tamperingRejected` / `tamperedInTransitNotStoredNorAcked`. | Rejected counter `bad-signature` increments; nothing stored. |
| T5 replay | Repeat A↔B encounters. | One row on B; `Rejected` shows no growth beyond skipped duplicates. |
| T6 forged ack | Covered by unit tests `forgedAndStaleAcksRejected`, `ackMonotonicityAndTombstone`. | `forged-ack` counter. |
| T7 resource | Unit test `oversizedAndIncompleteTransfersBounded`, `storageBoundsAndOwnProtection`. | Bounded, no growth. |
| T8 persistence | Create SOS, force-stop the app, reopen. | Row still there, same id, state kept. |
| T9 interrupted | Start a transfer, walk A out of range / toggle BT mid-session. | No partial row on B; A stays `CREATED`; error list shows `timeout`/`disconnected`. Next encounter completes it. |
| T10 backend | Needs the backend endpoints (see MESH_SECURITY.md). C regains internet, **Sync now**. | Currently shows `BLOCKED: backend ... missing`. |

## Troubleshooting
- `NO_ADVERTISER`: phone cannot advertise (some low-end devices). It can still scan/connect to others.
- Peers discovered but never connect: check `Recent errors`; Android may throttle scanning after repeated restarts, so toggle Bluetooth.
- Connection rule: the phone with the lower random alias connects; the other waits ~12 s then connects if nobody did.
