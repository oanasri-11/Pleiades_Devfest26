# GAITH Backend Architecture & Logic Summary

## 1. High-Level Architecture

GAITH (`backend/app/`) is a synchronous FastAPI + SQLAlchemy 2.0 + Pydantic v2 backend serving **161 operations across 112 OpenAPI paths** under `/api/v1` (with **51 registered SQLAlchemy tables** tracked by Alembic at head `9713fc913dd9`).

### Layered Design

```text
FastAPI Routers (backend/app/routes/)
   │  HTTP parsing, auth dependencies, pagination, idempotency wrapper
   ▼
Service Layer (backend/app/services/)       ◀── Transactional multi-entity workflows & invariants
   │  or directly for simple reads/mutations
   ▼
CRUD Layer (backend/app/crud/)              ◀── Single-entity persistence & deterministic keyset pagination
   ▼
SQLAlchemy Models (backend/app/models/)     ◀── 51 tables across 12 domain modules + Alembic migrations
   ▼
SQLite (local dev) / PostgreSQL (production & concurrency validation)
```

- **Entry point:** `backend/app/main.py` initializes `FastAPI(title=settings.APP_NAME)`, attaches a global `DomainError` exception handler (`{"code", "retryable", "detail"}`), and mounts `api_router` at `/api/v1`.
- **Database & Sessions:** `backend/app/database/session.py` configures SQLAlchemy with `autocommit=False`, `autoflush=False`, `expire_on_commit=False`. SQLite enables `PRAGMA foreign_keys=ON` on every connection; PostgreSQL uses `pool_pre_ping=True` and row-level locking (`SELECT ... FOR UPDATE`).

---

## 2. Core Cross-Cutting Mechanics

### 2.1 Authentication & Sessions
- **Transport:** `Authorization: Bearer <JWT>` (`HTTPBearer(auto_error=False)` in `backend/app/routes/deps.py`). Ambient auth cookies are not used, so browser CSRF middleware is unnecessary.
- **Password Security:** Bcrypt hashing (72 UTF-8 byte ceiling) with constant-time dummy verification when an email is unknown (`verify_password_constant_time` in `backend/app/core/security.py`).
- **Tokens & Revocation:**
  - `POST /api/v1/session/login` authenticates active users and mints a pinned **`HS256` JWT** (`iss=gaith-api`, `aud=gaith-online`, `exp`, `sub=user_id`, `jti=session_id`) paired with a persisted `UserSession` row storing the SHA-256 `token_digest`.
  - Every authenticated request verifies the JWT header algorithm (`HS256` only), signature, claims, `UserSession` existence, non-revocation, expiration, and `hmac.compare_digest` on the token digest.
  - `POST /api/v1/session/logout` revokes the `UserSession` (`revoked_at`) so the token is immediately unusable.

### 2.2 Authorization (`AuthContext`) & Tenant Isolation
- `AuthContext.load()` (`backend/app/core/authz.py`) loads server-side identity state on each authenticated request (never trusting client-supplied org/actor IDs):
  - Global `Role`s (`admin` / `administrator` = platform admin).
  - Active `Membership`s on active `Organization`s (`OWNER`, `ADMIN`, `COORDINATOR`, `OPERATOR`, `ASSESSOR`, `REPORTER`, `MEMBER`, `VIEWER`, `VOLUNTEER`, `RESPONDER`).
  - Active, unrevoked, unexpired `ScopeGrant`s (`ORGANIZATION`, `INCIDENT`, `REGION`, `BENEFICIARY`, `REPORT`) including transitive descendant regions via `_build_region_descendants()`.
  - Mission/incident assignments (`OFFERED`, `ACCEPTED`, `COMPLETED`).
- **Deny-by-default isolation:** Queries and single-resource fetches filter or guard against organization ownership, assigned missions/incidents, or granted regions/scopes.
- **Sensitive Privacy Tier:** `Beneficiary`, `Report`, and `Assessment` expose redacted/standard views by default and separate `/restricted` endpoints requiring restricted org roles + explicit `ScopeGrant(read_restricted)` (or platform admin).
- **No self-approval:** Reviewers cannot approve their own reports, service outcomes, deliveries, rescue evidence, or qualifications.

### 2.3 Online Idempotency (`Idempotency-Key`)
- Implemented in `backend/app/services/idempotency.py` backed by the `IdempotencyRecord` table.
- Scoped by `(principal_scope, action, idempotency_key)` with a SHA-256 canonical request payload digest (`24h` TTL):
  - Same key + same payload → replays the stored HTTP status and JSON body without re-executing side effects.
  - Same key + different payload → `409 Conflict`.
  - Failed operations remove/rollback the pending record so retries remain safe.
  - Concurrent identical requests are serialized via DB uniqueness constraints.

### 2.4 Audit Trail & Optimistic Concurrency
- **Immutable Audit Logs:** `AuditEvent` records (`app/services/audit.py`) log critical mutations with actor user ID, action, change code, entity domain/ID, and organization scope. Audit logs and historical movements cannot be updated or deleted via API.
- **Optimistic Locking:** Mutable operational entities carry `row_version` checks (`StaleVersionError` → `409 STALE_VERSION`) to prevent lost updates.
- **Keyset Pagination:** Cursor-based deterministic pagination validated strictly via Base64URL/binary decoding (`400 INVALID_CURSOR` on malformed cursors).

---

## 3. Domain Modules & Business Logic

| Domain | Router (`routes/`) | Key Models | Core Business Logic |
|---|---|---|---|
| **Identity & Session** | `identity.py` | `User`, `Role`, `UserRole`, `UserSession`, `EnrollmentInvitation` | Admin/org-admin invite workflow, token-based user enrollment (`POST /session/enroll`), case-insensitive email normalization, bcrypt login/logout, global role management. |
| **Organizations & Scopes** | `organizations.py` | `Organization`, `Membership`, `ScopeGrant` | Org creation/verification (platform admin), org-scoped membership administration (`OWNER` escalation restricted), scoped permission delegation with expiration/revocation. |
| **Geography & Field Ops** | `geography.py` | `Region`, `Incident`, `Assessment`, `ServiceOutcome` | Hierarchical `Region` tree with cycle prevention, `Incident` tracking, field `Assessment`s (with `/restricted` sensitive projection), and `ServiceOutcome` review. |
| **Reports** | `reports.py` | `Report`, `ReportIncidentLink` | Intake of field/citizen `Report`s, explicit `review` workflow (no self-review), and relinking reports to `Incident`s while preserving link history. |
| **Beneficiaries** | `beneficiaries.py` | `Beneficiary`, `IdentityLink` | Household/beneficiary registration without leaking identity globally, fuzzy duplicate candidate detection, `IdentityLink` resolution, and `/restricted` protection. |
| **Needs** | `needs.py` | `Need`, `NeedRevision` | Tracks item demand per incident/region/beneficiary; immutable `NeedRevision` history; computes `uncovered_quantity` and `reconciliation_hold` flags on stock/transfer discrepancies. |
| **Public & Donations** | `public.py`, `donations.py` | `CollectionPoint`, `PledgeGroup`, `Pledge`, `Receipt` | Public aggregate `/public/offers` and `/public/statistics` (privacy thresholding via `PUBLIC_MIN_BUCKET_UNITS=10`, `PUBLIC_MIN_COUNT=5`). Anonymous/authenticated `PledgeGroup` creation with hashed `management_token`, capacity enforcement on `CollectionPoint`, automatic expiry (`72h`), self-service status/cancel, and staff `Receipt` int
You are the creative director and video production operator
for the Ghaith brand logo animation.

Your task is to create a professional logo construction
animation using Higgsfield through the already-connected
MCP server.

LOGO REFERENCE:
Use @./ghaith-logo.png as the authoritative logo reference.
Upload it to Higgsfield using the available MCP tools.

Do not redesign the logo. Preserve its original geometry,
colors, molecular structure, crescent and Arabic wordmark.

CREATIVE CONCEPT: THE FORMATION OF GHAITH

Create a beautiful, elegant and sophisticated animation
where the logo is progressively constructed.

ANIMATION SEQUENCE:

SCENE 1 — THE NODES (0–2 seconds)

Start with a clean, warm ivory background.

The small circular molecular nodes appear individually
in their exact positions.

They emerge smoothly using subtle scale and opacity
transitions.

Each node should appear with carefully timed motion.
The effect should feel organic, precise and intentional.

SCENE 2 — THE CONNECTIONS (2–4 seconds)

Once the nodes are visible, thin green lines begin
connecting them.

Each line should progressively draw itself from one
node to another, following the exact geometry
of the original molecular structure.

The connections should appear sequentially, creating
a visually satisfying assembly of the complete network.

Do not create additional nodes or connections.

SCENE 3 — THE CRESCENT (4–6 seconds)

After the molecular network is complete, animate
the crescent.
You are the creative director and video production operator
for the Ghaith brand logo animation.

Your task is to create a professional logo construction
animation using Higgsfield through the already-connected
MCP server.

LOGO REFERENCE:
Use @./ghaith-logo.png as the authoritative logo reference.
Upload it to Higgsfield using the available MCP tools.

Do not redesign the logo. Preserve its original geometry,
colors, molecular structure, crescent and Arabic wordmark.

CREATIVE CONCEPT: THE FORMATION OF GHAITH

Create a beautiful, elegant and sophisticated animation
where the logo is progressively constructed.

ANIMATION SEQUENCE:

SCENE 1 — THE NODES (0–2 seconds)

Start with a clean, warm ivory background.

The small circular molecular nodes appear individually
in their exact positions.

They emerge smoothly using subtle scale and opacity
transitions.

Each node should appear with carefully timed motion.
The effect should feel organic, precise and intentional.

SCENE 2 — THE CONNECTIONS (2–4 seconds)

Once the nodes are visible, thin green lines begin
connecting them.

Each line should progressively draw itself from one
node to another, following the exact geometry
of the original molecular structure.

The connections should appear sequentially, creating
a visually satisfying assembly of the complete network.

Do not create additional nodes or connections.

SCENE 3 — THE CRESCENT (4–6 seconds)

After the molecular network is complete, animate
the crescent.

The crescent should appear through an elegant,
continuous sweeping motion.

Imagine an invisible brush drawing the crescent's
curved shape before revealing its complete solid form.

Preserve the exact curvature, proportions and
position of the original crescent.

SCENE 4 — THE ARABIC NAME (6–8 seconds)

Reveal the Arabic wordmark:

غيث

The name should emerge elegantly from right to left
using a smooth typography mask-reveal animation.

Use subtle opacity and positional transitions.

The Arabic lettering must retain the exact appearance
of the supplied original logo.

Never generate replacement Arabic typography.

SCENE 5 — FINAL REVEAL (8–10 seconds)

The molecular symbol, crescent and Arabic wordmark
come together into the complete original logo.

All elements settle naturally into their final positions.

Hold the finished logo perfectly still for the final
1.5–2 seconds.

VISUAL DIRECTION:

Premium technology brand identity.
Minimalist, sophisticated and elegant.
Professional product-launch animation.
Beautifully choreographed motion.
Smooth acceleration and deceleration.
Natural easing and precise timing.
Subtle depth and refined lighting.

Use the original logo's color palette.
Use a warm ivory background.

AVOID:
- Explosions.
- Excessive particles.
- Neon effects.
- Unnecessary 3D transformations.
- Random camera movements.
- Excessive glow.
- Distorted Arabic lettering.
- Unnecessary decorative elements.
- Generic AI logo transitions.

TECHNICAL REQUIREMENTS:

Duration: approximately 10 seconds.
Aspect ratio: 16:9.
Resolution: highest available.
Camera: fixed frontal composition.
Background: warm ivory.
Audio: none.

HIGGSFIELD EXECUTION:

1. Inspect the connected Higgsfield MCP tools.
2. Upload the local logo reference.
3. Select the best available image-to-video model.
4. Use reference-image guidance to preserve logo identity.
5. Use start/end frame capabilities if supported.
6. Use the appropriate generation parameters.
7. Generate the actual video through Higgsfield.
8. Retrieve the resulting video and save it locally
   if the available tools support downloading it.

IMPORTANT PRODUCTION RULES:

Do not invent MCP tool names or parameters.
Use actual available tool schemas.
Do not stop after writing a generation prompt.
Actually execute the video generation.

If the video model cannot reliably preserve the
Arabic wordmark, use the original wordmark as an
unaltered compositing layer if the available tools
support it.

Prioritize logo fidelity over visual effects.

The final result should look like a professionally
produced brand identity animation, not an AI experiment.

You are the creative director and video production operator
for the Ghaith brand logo animation.

Your task is to create a professional logo construction
animation using Higgsfield through the already-connected
MCP server.

LOGO REFERENCE:
Use @./ghaith-logo.png as the authoritative logo reference.
Upload it to Higgsfield using the available MCP tools.

Do not redesign the logo. Preserve its original geometry,
colors, molecular structure, crescent and Arabic wordmark.

CREATIVE CONCEPT: THE FORMATION OF GHAITH

Create a beautiful, elegant and sophisticated animation
where the logo is progressively constructed.

ANIMATION SEQUENCE:

SCENE 1 — THE NODES (0–2 seconds)

Start with a clean, warm ivory background.

The small circular molecular nodes appear individually
in their exact positions.

They emerge smoothly using subtle scale and opacity
transitions.

Each node should appear with carefully timed motion.
The effect should feel organic, precise and intentional.

SCENE 2 — THE CONNECTIONS (2–4 seconds)

Once the nodes are visible, thin green lines begin
connecting them.

Each line should progressively draw itself from one
node to another, following the exact geometry
of the original molecular structure.

The connections should appear sequentially, creating
a visually satisfying assembly of the complete network.

Do not create additional nodes or connections.

SCENE 3 — THE CRESCENT (4–6 seconds)

After the molecular network is complete, animate
the crescent.

The crescent should appear through an elegant,
continuous sweeping motion.

Imagine an invisible brush drawing the crescent's
curved shape before revealing its complete solid form.

Preserve the exact curvature, proportions and
position of the original crescent.

SCENE 4 — THE ARABIC NAME (6–8 seconds)

Reveal the Arabic wordmark:

غيث

The name should emerge elegantly from right to left
using a smooth typography mask-reveal animation.

Use subtle opacity and positional transitions.

The Arabic lettering must retain the exact appearance
of the supplied original logo.

Never generate replacement Arabic typography.

SCENE 5 — FINAL REVEAL (8–10 seconds)

The molecular symbol, crescent and Arabic wordmark
come together into the complete original logo.

All elements settle naturally into their final positions.

Hold the finished logo perfectly still for the final
1.5–2 seconds.

VISUAL DIRECTION:

Premium technology brand identity.
Minimalist, sophisticated and elegant.
Professional product-launch animation.
Beautifully choreographed motion.
Smooth acceleration and deceleration.
Natural easing and precise timing.
Subtle depth and refined lighting.

Use the original logo's color palette.
Use a warm ivory background.

AVOID:
- Explosions.
- Excessive particles.
- Neon effects.
- Unnecessary 3D transformations.
- Random camera movements.
- Excessive glow.
- Distorted Arabic lettering.
- Unnecessary decorative elements.
- Generic AI logo transitions.

TECHNICAL REQUIREMENTS:

Duration: approximately 10 seconds.
Aspect ratio: 16:9.
Resolution: highest available.
Camera: fixed frontal composition.
Background: warm ivory.
Audio: none.

HIGGSFIELD EXECUTION:

1. Inspect the connected Higgsfield MCP tools.
2. Upload the local logo reference.
3. Select the best available image-to-video model.
4. Use reference-image guidance to preserve logo identity.
5. Use start/end frame capabilities if supported.
6. Use the appropriate generation parameters.
7. Generate the actual video through Higgsfield.
8. Retrieve the resulting video and save it locally
   if the available tools support downloading it.

IMPORTANT PRODUCTION RULES:

Do not invent MCP tool names or parameters.
Use actual available tool schemas.
Do not stop after writing a generation prompt.
Actually execute the video generation.

If the video model cannot reliably preserve the
Arabic wordmark, use the original wordmark as an
unaltered compositing layer if the available tools
support it.

Prioritize logo fidelity over visual effects.

The final result should look like a professionally
produced brand identity animation, not an AI experiment.


The crescent should appear through an elegant,
continuous sweeping motion.

Imagine an invisible brush drawing the crescent's
curved shape before revealing its complete solid form.

Preserve the exact curvature, proportions and
position of the original crescent.

SCENE 4 — THE ARABIC NAME (6–8 seconds)

Reveal the Arabic wordmark:

غيث

The name should emerge elegantly from right to left
using a smooth typography mask-reveal animation.

Use subtle opacity and positional transitions.

The Arabic lettering must retain the exact appearance
of the supplied original logo.

Never generate replacement Arabic typography.

SCENE 5 — FINAL REVEAL (8–10 seconds)

The molecular symbol, crescent and Arabic wordmark
come together into the complete original logo.

All elements settle naturally into their final positions.

Hold the finished logo perfectly still for the final
1.5–2 seconds.

VISUAL DIRECTION:

Premium technology brand identity.
Minimalist, sophisticated and elegant.
Professional product-launch animation.
Beautifully choreographed motion.
Smooth acceleration and deceleration.
Natural easing and precise timing.
Subtle depth and refined lighting.

Use the original logo's color palette.
Use a warm ivory background.

AVOID:
- Explosions.
- Excessive particles.
- Neon effects.
- Unnecessary 3D transformations.
- Random camera movements.
- Excessive glow.
- Distorted Arabic lettering.
- Unnecessary decorative elements.
- Generic AI logo transitions.

TECHNICAL REQUIREMENTS:

Duration: approximately 10 seconds.
Aspect ratio: 16:9.
Resolution: highest available.
Camera: fixed frontal composition.
Background: warm ivory.
Audio: none.

HIGGSFIELD EXECUTION:

1. Inspect the connected Higgsfield MCP tools.
2. Upload the local logo reference.
3. Select the best available image-to-video model.
4. Use reference-image guidance to preserve logo identity.
5. Use start/end frame capabilities if supported.
6. Use the appropriate generation parameters.
7. Generate the actual video through Higgsfield.
8. Retrieve the resulting video and save it locally
   if the available tools support downloading it.

IMPORTANT PRODUCTION RULES:

Do not invent MCP tool names or parameters.
Use actual available tool schemas.
Do not stop after writing a generation prompt.
Actually execute the video generation.

If the video model cannot reliably preserve the
Arabic wordmark, use the original wordmark as an
unaltered compositing layer if the available tools
support it.

Prioritize logo fidelity over visual effects.

The final result should look like a professionally
produced brand identity animation, not an AI experiment.
ake into stock. |
| **Inventory** | `inventory.py` | `Item`, `StockLocation`, `Lot`, `LotBalance`, `Allocation`, `InventoryMovement` | Lot-tracked stock with expiry/condition eligibility guards, immutable `InventoryMovement` ledger, `Allocation` lifecycle (`reserve` → `dispatch` → `release` or `custody-disposition`) preventing negative balances or double-allocation under concurrency. |
| **Transfers** | `transfers.py` | `Transfer`, `TransferLine` | Inter-location stock movement workflow (`actions` transitions), discrepancy handling, reconciliation triggers (`Need.reconciliation_hold`), and safe cancellation preserving underlying demand. |
| **Missions** | `missions.py` | `Mission` | Coordinates relief operations linked to incidents/allocations/volunteers; state-machine transitions via `/missions/{id}/actions`; releases unreleased allocations on close/cancel; candidate matching (`/candidates`). |
| **Volunteers** | `volunteers.py` | `Skill`, `Qualification`, `Availability`, `Assignment` | Self-service profile onboarding (`POST /volunteers/me`), verified skill/qualification gates, availability windows, and mission `Assignment` lifecycle (`offer` → `respond` / `revoke`). |
| **Deliveries** | `deliveries.py` | `Delivery`, `DeliveryLine`, `Feedback` | Records aid handoff against missions/allocations, enforces custody limits and duplicate-observation protection (including nullable reporter cases), independent delivery review, and beneficiary `Feedback`. |
| **Devices & Audit** | `devices.py`, `audit.py` | `DeviceIdentity`, `DeviceCredential`, `AuditEvent` | Org-scoped device registry and credential revocation (`devices.py`), plus read-only tenant-isolated `AuditEvent` inspection (`audit.py`). |
| **Offline Projections** | `offline.py` | `SOSRequest`, `MessageEvent`, `EventRecipient`, `StatusGrant`, `StatusIntent`, `SyncBatch`, `SyncBatchItem`, `RescueEvidence`, `Conflict` | **Online read/review side only:** authenticated, tenant-scoped views of synced SOS requests, events, batches, status intents, plus human review of `RescueEvidence` and `Conflict` decisions (does **not** mutate stock). |

---

## 4. Admin Panel Backend Coverage

Admin capabilities do **not** live under a separate `/api/v1/admin/*` router; instead they are enforced across domain routers via `require_platform_admin` and `require_org_admin_or_platform`:
- **Platform Admin:** Manage users, global roles, organizations (creation/verification), regions, item catalog, volunteer skills, global/unscoped devices, and cross-org audit logs.
- **Organization Admin / Owner:** Manage organization memberships, enrollment invitations, `ScopeGrant`s, collection point verification, organization-scoped devices, and organization-scoped audit logs.

---

## 5. Offline Boundary (Deferred Phase)

While all offline/sync database tables (`9` tables in `models/offline.py`), schemas, and online review endpoints exist and are preserved, **offline communication transport and ingest remain intentionally unimplemented**:
- No peer-to-peer / Nearby Connections / Bluetooth / LoRa / store-and-forward relay logic.
- No batch packet ingestion endpoint, CBOR serialization, or libsodium/Ed25519 packet signature verification.
- No gateway/rescue device bearer authentication for offline ingest (kept skipped in `tests/test_auth/test_auth_and_capabilities.py::test_device_bearer_authentication_for_offline_ingest`).
