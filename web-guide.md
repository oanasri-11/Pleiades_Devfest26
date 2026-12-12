# GAITH Web Platform — Workflows, Page Reference & Testing Guide

> **Scope:** This guide covers the **GAITH web platform** (`web/`) and its online FastAPI backend (`backend/`). Mobile/Android peer-to-peer offline communication is outside the scope of this document; only the web views that inspect synced records (SOS requests, sync batches, rescue evidence, and conflicts) are included.

---

## 1. End-to-End Website Workflows

### Workflow 1: Public Supply Discovery, Regional Statistics & Donor Pledging
**Roles:** Public / Donor (`pub`)  
**Goal:** Allow donors to browse verified supply shortages without exposing private beneficiary identities, inspect regional progress via charts, pledge supplies to a verified collection point, and track drop-off status.

1. **Browse Verified Shortages (`/`)**: Donors filter open needs by Algerian wilaya (`Algiers`, `Oran`, `Constantine`, `Bejaia`, `Ghardaia`, etc.). Quantities appear as approximate bands (e.g., `100–250`) to protect household privacy.
2. **Inspect Regional Statistics (`/statistics`)**: Donors view KPI cards, a stacked bar chart by region (`Open`, `Partial`, `Fulfilled`), and an overall `Coverage Share` donut chart. Counts below the privacy threshold are suppressed as `—`.
3. **Create a Pledge (`/offers/:ref`)**: Donor selects a shortage, reviews collection point address & capacity, enters a pledge quantity, and submits. The backend returns a **Drop Reference** (e.g., `DO-958A761E`) and a management token stored in browser `localStorage`.
4. **Track or Cancel Pledge (`/pledges`)**: Donor checks pledge progress (`Pledged`, `Received`, `Cancelled`) and can cancel an unfulfilled pledge using their stored management token.

---

### Workflow 2: Staff Authentication, Invitation Enrollment & Workspace Selection
**Roles:** All authenticated staff (`rep`, `aso`, `vol`, `crd`, `adm`)  
**Goal:** Enforce invite-only onboarding, JWT bearer authentication, and multi-organization / multi-role workspace switching.

1. **Invitation Enrollment (`/enroll`)**: A new staff member receives an invitation token from an administrator (`D04`), opens `/enroll`, enters the token, full name, optional phone, and password (`8–72` UTF-8 bytes), creating their account.
2. **Sign In (`/sign-in`)**: Staff sign in with email and password (`POST /api/v1/session/login`).
   - Platform admins with no organization memberships go straight to `/admin/users` (`D01`).
   - Users with a single organization membership go straight to that role's home page.
   - Users with multiple memberships or combined admin + org roles go to **Select Workspace (`/workspace`)**.
3. **Switch Workspace & Session Lifecycle (`/workspace`, `/session`)**: Staff switch active organization/region context from `/workspace` or the sidebar `Workspace` dropdown. Signing out calls `POST /api/v1/session/logout` and routes to `/session` (`Signed out`), while an expired JWT triggers `/session` (`Session expired`).

---

### Workflow 3: Field Reporting, Assessments & Anonymized Beneficiary Intake
**Roles:** Reporter / Assessor (`rep`)  
**Goal:** Capture on-the-ground observations, population assessments, and anonymized household records for verification by operators.

1. **Submit Field Report (`/reports/new` -> `/reports` -> `/reports/:id`)**: Field staff select an incident, region, source type, need category, urgency, optional quantity, location description (no personal data), and notes, review the summary, and submit.
2. **Record Population Assessment (`/assessments/new` -> `/assessments`)**: Assessors record covered area labels, population denominators, date ranges, and field summaries.
3. **Register Anonymized Beneficiary & Review Duplicates (`/beneficiaries/new` -> `/beneficiaries` -> `/beneficiaries/identity-links/:id`)**: Intake workers register household size and vulnerability attributes without publishing names on standard lists, and link/reject suspected duplicate household identities.

---

### Workflow 4: Need Verification & Incident Coordination
**Roles:** Association Operator (`aso`), Coordinator / Viewer (`crd`)  
**Goal:** Convert raw field reports into verified, trackable humanitarian needs tied to incidents.

1. **Triage Incoming Reports (`/overview` -> `/reports/review` -> `/reports/:id`)**: Operators inspect submitted reports awaiting verification, verify or reject them, and convert verified reports into formal needs via **Create Need from Report (`/needs/from-report/:id`)**.
2. **Manage Needs (`/needs` -> `/needs/:id` -> `/needs/:id/revise`)**: Operators track `Open`, `Partial`, `Fulfilled`, and `Reconciliation Hold` states, revise required quantities, or resolve holds.
3. **Incident Context (`/incidents` -> `/incidents/new` -> `/incidents/:id`)**: Coordinators create incidents and operators inspect linked needs, reports, and missions per incident.

---

### Workflow 5: Collection Points, Physical Receipts & Inventory Control
**Roles:** Association Operator (`aso`)  
**Goal:** Manage donation drop-off points, record physical handoffs, and maintain an auditable lot ledger.

1. **Manage Locations & Collection Points (`/stock-locations/new`, `/collection-points`, `/collection-points/new`, `/collection-points/:id`)**: Operators create warehouses/hubs and public collection points with capacity limits and verification status.
2. **Record Physical Receipt (`/receipts/new`)**: When supplies arrive (from a donor pledge or direct drop-off), operators record the handoff reference, quantity, condition, and destination warehouse, generating a traceable **Lot**.
3. **Lot & Movement Ledger (`/inventory`, `/inventory/lots/:id`, `/inventory/adjust`, `/movements`)**: Operators inspect lot eligibility (`Eligible`, `Expiring`, `Quarantined`), adjust damaged/expired stock, and audit immutable movement entries (`Receipt`, `Reserve`, `Dispatch`, `Confirm Delivery`, `Transfer In/Out`, `Loss`).

---

### Workflow 6: Mission Execution, Volunteer Assignment & Delivery Verification
**Roles:** Association Operator (`aso`), Volunteer (`vol`), Coordinator (`crd`)  
**Goal:** Allocate inventory to missions, match qualified volunteers, execute field deliveries, and independently verify completion.

1. **Create Mission & Allocate Stock (`/missions/new` -> `/missions` -> `/missions/:id` -> `/missions/:id/allocate`)**: Operators create a mission linked to a need, reserve eligible inventory lots (`Allocate Stock`), and review mission progress.
2. **Volunteer Matching & Offer (`/volunteers/candidates` -> `/missions/:id/assign`)**: Operators inspect active, verified, and available volunteers and send an assignment offer.
3. **Volunteer Acceptance & Delivery Reporting (`/availability`, `/assignments`, `/assignments/:id`, `/deliveries/new`, `/deliveries/history`)**:
   - Volunteers update availability and review qualifications (`/availability`).
   - Volunteers accept or decline assignment offers (`/assignments/:id`).
   - Upon delivery, volunteers submit a delivery report (`/deliveries/new`) with handoff reference and delivered quantity.
4. **Operator Verification & Outcome Feedback (`/deliveries`, `/deliveries/:id`, `/outcomes/new`, `/feedback`)**: Operators verify or reject submitted delivery reports (finalizing stock deduction and need fulfillment), while coordinators record service outcomes (`/outcomes/new`) and review delivery feedback (`/feedback`).

---

### Workflow 7: Inter-Organization Stock Transfers
**Roles:** Association Operator (`aso`)  
**Goal:** Move surplus inventory safely between relief organizations and reconcile discrepancies.

1. **Propose Transfer (`/transfers/new` -> `/transfers`)**: Sending or receiving operator proposes a transfer of specific item quantities between organizations.
2. **Progress & Reconcile (`/transfers/:id`)**: Operators track `Proposed -> Accepted -> Reserved -> Dispatched -> Received` or resolve `Discrepancy` / `Cancelled` states without silently altering need balances.

---

### Workflow 8: Coordinator Oversight & Synced Offline Triage
**Roles:** Coordinator / Viewer (`crd` — note: `viewer` role has read-only access)  
**Goal:** Monitor regional operations, resolve conflicts, and review SOS/evidence payloads uploaded from field gateways.

1. **Operations Center (`/operations`)**: Monitor 4 queues: `Open Offline SOS Requests`, `Open Conflicts`, `Unverified Needs`, and `Regions Without Recent Assessments`.
2. **SOS & Sync Batches (`/sos`, `/sos/:id`, `/sync-batches`, `/sync-batches/:id`)**: Inspect synced SOS lifecycles (`Open`, `Claimed`, `In Progress`, `Resolved`), status intents, and gateway sync batch records.
3. **Rescue Evidence & Conflict Resolution (`/evidence`, `/evidence/:id`, `/conflicts`, `/conflicts/:id`)**: Review uploaded rescue evidence and resolve competing claims or revoked-key collisions.

---

### Workflow 9: Platform Administration & Governance
**Roles:** Platform Administrator (`adm`)  
**Goal:** Govern accounts, roles, organizations, device trust, qualifications, and immutable audit logs.

1. **Users, Invitations & Global Roles (`/admin/users`, `/admin/users/new`, `/admin/users/:id`, `/admin/invitations`, `/admin/invitations/new`, `/admin/roles`, `/admin/roles/new`)**: Create accounts, send invite tokens, activate/deactivate users, and grant global roles (`admin`).
2. **Organizations, Memberships & Scope Grants (`/admin/organizations`, `/admin/organizations/new`, `/admin/organizations/:id`, `/admin/memberships`, `/admin/memberships/new`, `/admin/memberships/:id`, `/admin/scope-grants`, `/admin/scope-grants/new`, `/admin/scope-grants/:id`)**: Verify organizations, assign organization-level roles (`owner`, `admin`, `coordinator`, `operator`, `assessor`, `reporter`, `volunteer`, `viewer`), and issue fine-grained scope grants.
3. **Devices, Signed Directories, Qualifications & Audit (`/admin/devices`, `/admin/devices/new`, `/admin/devices/:id`, `/admin/devices/:id/credentials/new`, `/admin/directories`, `/admin/qualifications`, `/admin/qualifications/:id`, `/admin/audit`)**: Register field devices and public credentials, verify volunteer qualifications, inspect signed offline directory policies, and review the immutable audit log.

---

## 2. Frontend Pages & Sections Reference

### Global Shell (`web/src/components/Shell.jsx`)
Appears on every non-auth page:
- **Left Sidebar (`.side`, desktop `>=1000px`)**: Single navigation bar containing the GAITH logo, optional `Workspace` switcher (staff only), role-specific navigation links (`PUB_NAV` or `nav[role]`), and footer (`Sign in` for public; active user/role + `Sign out` for staff).
- **Mobile Topbar + Slide-out Drawer (`.topbar` / `.drawer`, `<1000px`)**: Compact menu button + logo + mobile `Sign in` button.
- **Context Bar (`.ctxbar`, staff desktop)**: Displays active `Organization · Region` (with `(Read-only)` indicator for viewers) and live/sample data freshness badge.

### Public & Authentication Pages
| ID | Route | Page | Sections & Role in Workflows |
|---|---|---|---|
| `P01` | `/` | Verified Shortages | **Header + Lead** (explains privacy-banded quantities), **Region Filter Chips**, **Meta Bar** (count + link to `/statistics`), **2-Column Shortage Grid** (`.offers` cards linking to `P02`). *Workflow 1.* |
| `P02` | `/offers/:ref` | Pledge Supplies | **3-Step Wizard**: Step 1 Shortage & Collection Point Details; Step 2 Quantity Stepper + Submit; Step 3 Confirmation with `Drop Reference` (`DO-...`). *Workflow 1.* |
| `P03` | `/pledges` | My Pledges | Lists saved donor pledges from `localStorage` (with live status lookup), progress bar, and cancel button. *Workflow 1.* |
| `P04` | `/statistics` | Regional Statistics | **KPI Grid** (4 cards: Total, Open, Partial, Fulfilled), **Needs by Region** (stacked horizontal SVG bar chart), **Coverage Share** (SVG donut chart), and **Regional Breakdown Table** (`—` for suppressed counts `< 5`). *Workflow 1.* |
| `A01` | `/sign-in` | Sign in | Centered logo + card with Email & Password form, link to `/enroll`, and `Back to shortages`. *Workflow 2.* |
| `A02` | `/enroll` | Create Account | Centered logo + card with Invitation Token, Full Name, Phone, and Password form. *Workflow 2.* |
| `A03` | `/workspace` | Select Workspace | List of authorized `(Organization · Region · Role)` cards; picking one sets active context and navigates to that role's home page. *Workflow 2.* |
| `A04` | `/session` | Session Status | Displays `Signed out`, `Session expired`, or `Access restricted` status card with recovery CTA (`Back to shortages` / `Sign in`). *Workflow 2.* |

### Reporter / Assessor Workspace (`rep`)
| ID | Route | Page | Sections & Role in Workflows |
|---|---|---|---|
| `R01` | `/reports` | Field Reports | Status filter chips + clickable table of submitted field reports + `New Field Report` button. *Workflow 3.* |
| `R02` | `/reports/new` | New Field Report | 2-step form (Input -> `Review details before submitting` -> Submit) for incident, region, source type, category, urgency, quantity, location, notes. *Workflow 3.* |
| `R03` | `/reports/:id` | Report Details | **Key-Value Summary** (status, category, urgency, incident, region), **Field Notes**, and **Verification Actions** (Verify / Reject / `Create Need from Report` when operator). *Workflows 3 & 4.* |
| `R04` | `/assessments` | Field Assessments | Table of population assessments + `New Field Assessment` CTA. *Workflow 3.* |
| `R05` | `/assessments/new` | New Field Assessment | Form capturing incident, region, coverage area label, population denominator, dates, and summary. *Workflow 3.* |
| `R06` | `/beneficiaries` | Beneficiaries (Anonymized) | Anonymized household table (no full names on list view) + `Register Beneficiary` CTA. *Workflow 3.* |
| `R07` | `/beneficiaries/new` | Register Beneficiary | Intake form for household size, region, vulnerability flags, and consent status. *Workflow 3.* |
| `R08` | `/beneficiaries/identity-links/:id` | Duplicate & Identity Link Review | Compares candidate duplicate beneficiary records with Confirm/Reject link actions. *Workflow 3.* |

### Association Operator Workspace (`aso`)
| ID | Route | Page | Sections & Role in Workflows |
|---|---|---|---|
| `S01` | `/overview` | Operations Overview | **4 Queue Cards**: `Reports Awaiting Review` (`S02`), `Deliveries Pending Confirmation` (`S19`), `Open Verified Needs` (`S05`), `Active Missions` (`S15`). *Workflows 4, 5, 6.* |
| `S02` | `/reports/review` | Report Review Queue | Filterable queue of unverified field reports linking to `R03`. *Workflow 4.* |
| `S04` | `/incidents/:id` | Incident Details | Incident metadata + linked needs, reports, and active missions. *Workflow 4.* |
| `S05` | `/needs` | Humanitarian Needs | Filterable needs table (`Open`, `Partial`, `Fulfilled`, `Hold`) linking to `S06`. *Workflow 4.* |
| `S06` | `/needs/:id` | Need Details | Need summary, fulfillment progress, reconciliation hold status, allocations, and links to `S07` / `S16`. *Workflows 4 & 6.* |
| `S07` | `/needs/:id/revise` | Revise Need | Form to update required quantity, priority, or status with justification. *Workflow 4.* |
| `S25` | `/needs/from-report/:id` | Create Need from Report | Pre-filled form converting a verified field report into an official Need. *Workflow 4.* |
| `S08` | `/inventory` | Inventory & Lot Balances | Filterable lot table showing item, warehouse, available/reserved quantity, expiry, and eligibility. *Workflow 5.* |
| `S09` | `/inventory/lots/:id` | Lot Details | Lot breakdown, condition, eligibility actions, and link to `S14`. *Workflow 5.* |
| `S10` | `/movements` | Inventory Movement Ledger | Immutable audit table of all stock movements (`Receipt`, `Reserve`, `Dispatch`, `Confirm Delivery`, `Adjustment`, `Transfer`). *Workflow 5.* |
| `S11` | `/collection-points` | Collection Points | Table of public drop-off locations with verification status and capacity. *Workflow 5.* |
| `S12` | `/collection-points/new` | New Collection Point | Form to create a collection point linked to a warehouse and capacity ceiling. *Workflow 5.* |
| `S27` | `/collection-points/:id` | Collection Point Details | Address, capacity usage, verification toggle, and linked receipts. *Workflow 5.* |
| `S13` | `/receipts/new` | Record Physical Receipt | Form logging incoming physical supplies (or pledge fulfillment) into a lot. *Workflow 5.* |
| `S14` | `/inventory/adjust` | Stock Adjustment | Form recording inventory loss, spoilage, or count correction. *Workflow 5.* |
| `S28` | `/stock-locations/new` | New Stock Location | Form registering a warehouse or field depot. *Workflow 5.* |
| `S15` | `/missions` | Missions | Filterable missions table + `Create Mission` CTA. *Workflow 6.* |
| `S16` | `/missions/new` | Create Mission | Form creating a commodity, rescue, medical, assessment, or service mission. *Workflow 6.* |
| `S17` | `/missions/:id` | Mission Details | **Mission Summary**, **Allocated Lots Table**, **Assigned Team Table**, and actions (`Allocate stock`, `Offer assignment`, lifecycle transitions). *Workflow 6.* |
| `S24` | `/missions/:id/allocate` | Allocate Stock to Mission | Form reserving eligible lot quantity for the mission. *Workflow 6.* |
| `S26` | `/missions/:id/assign` | Offer Assignment to Volunteer | Form sending a mission offer to an eligible volunteer. *Workflow 6.* |
| `S18` | `/volunteers/candidates` | Eligible Volunteer Candidates | Table of volunteers filtered by verified qualifications and availability. *Workflow 6.* |
| `S19` | `/deliveries` | Deliveries Awaiting Verification | Table of volunteer delivery reports pending operator sign-off. *Workflow 6.* |
| `S20` | `/deliveries/:id` | Delivery Review | Delivery evidence, handoff reference, quantity, and `Verify` / `Reject` actions. *Workflow 6.* |
| `S21` | `/transfers` | Stock Transfers | Table of inter-org stock transfers + `Propose Stock Transfer` CTA. *Workflow 7.* |
| `S22` | `/transfers/new` | Propose Stock Transfer | Form proposing item quantities to transfer between organizations. *Workflow 7.* |
| `S23` | `/transfers/:id` | Transfer Details | Step progression (`Accept`, `Reserve`, `Dispatch`, `Receive`, `Cancel`, or `Discrepancy`). *Workflow 7.* |

### Volunteer Workspace (`vol`)
| ID | Route | Page | Sections & Role in Workflows |
|---|---|---|---|
| `V01` | `/availability` | My Availability & Qualifications | Availability status form (`Available`, `Deployed`, `Unavailable`) + current qualification summary. *Workflow 6.* |
| `V02` | `/assignments` | My Assignment Offers | Table of offered, accepted, and completed mission assignments. *Workflow 6.* |
| `V03` | `/assignments/:id` | Assignment Details | Mission brief, region, role, and `Accept` / `Decline` / `Submit Delivery Report` actions. *Workflow 6.* |
| `V04` | `/deliveries/new` | Submit Delivery Report | Form submitting handoff reference, delivered quantity, and field notes. *Workflow 6.* |
| `V05` | `/deliveries/history` | Delivery History | Historical list of volunteer's submitted deliveries and verification status. *Workflow 6.* |

### Coordinator / Viewer Workspace (`crd`)
| ID | Route | Page | Sections & Role in Workflows |
|---|---|---|---|
| `C01` | `/operations` | Regional Operations Center | **4 Queue Cards**: `Open Offline SOS Requests` (`C03`), `Open Conflicts` (`C08`), `Unverified Needs` (`S05`), `Regions Without Recent Assessments` (`R04`). *Workflow 8.* |
| `C02` | `/incidents` | Incidents | Table of active and past incidents + `Create Incident` CTA. *Workflows 4 & 8.* |
| `C13` | `/incidents/new` | Create Incident | Form registering an incident (title, hazard type, severity, region). *Workflows 4 & 8.* |
| `C03` | `/sos` | Offline SOS Requests | Table of synced SOS requests with status filter chips. *Workflow 8.* |
| `C04` | `/sos/:id` | SOS Timeline & Status Intents | Event timeline, status intents, and claim/resolution actions. *Workflow 8.* |
| `C05` | `/sync-batches` | Sync Batches | Table of gateway upload batches (device, counts, timestamp). *Workflow 8.* |
| `C06` | `/sync-batches/:id` | Sync Batch Details | Batch metadata and ingested/rejected message summary. *Workflow 8.* |
| `C07` | `/evidence` | Rescue Evidence Queue | Table of rescue evidence claims awaiting coordinator review. *Workflow 8.* |
| `C12` | `/evidence/:id` | Rescue Evidence Review | Detailed evidence metadata with Confirm/Reject verification actions. *Workflow 8.* |
| `C08` | `/conflicts` | Offline Conflicts | Table of revision, sequence, and key conflicts. *Workflow 8.* |
| `C09` | `/conflicts/:id` | Conflict Resolution | Side-by-side competing claims with Retain/Link/Resolve actions. *Workflow 8.* |
| `C10` | `/outcomes/new` | Record Service Outcome | Form recording completed service delivery outcomes. *Workflow 6.* |
| `C11` | `/feedback` | Delivery Feedback | Table of community/beneficiary feedback linked to deliveries. *Workflow 6.* |

### Platform Administrator Workspace (`adm`)
| ID | Route | Page | Sections & Role in Workflows |
|---|---|---|---|
| `D01` | `/admin/users` | Users | Searchable/filterable user directory + `Create User` CTA. *Workflow 9.* |
| `D22` | `/admin/users/new` | Create User | Direct account creation form (email, name, phone, password). *Workflow 9.* |
| `D02` | `/admin/users/:id` | User Details | Profile summary, active/inactive toggle, assigned global roles & memberships. *Workflow 9.* |
| `D03` | `/admin/invitations` | Invitations | Table of issued enrollment invitations (`Active`, `Consumed`, `Expired`). *Workflows 2 & 9.* |
| `D04` | `/admin/invitations/new` | Invite User | Form generating a one-time invitation token for an org + region + role. *Workflows 2 & 9.* |
| `D05` | `/admin/roles` | Global Roles | List of platform roles + `Create Global Role` CTA. *Workflow 9.* |
| `D23` | `/admin/roles/new` | Create Global Role | Form adding a named global role. *Workflow 9.* |
| `D06` | `/admin/organizations` | Organizations | Directory of organizations with verification status (`Pending`, `Verified`, `Suspended`). *Workflow 9.* |
| `D07` | `/admin/organizations/new` | Register Organization | Form creating a new relief organization. *Workflow 9.* |
| `D20` | `/admin/organizations/:id` | Organization Details | Organization metadata + Verify / Suspend / Reject controls. *Workflow 9.* |
| `D08` | `/admin/memberships` | Memberships | Table linking users to organizations, regions, and org roles. *Workflow 9.* |
| `D18` | `/admin/memberships/new` | Add Membership | Form assigning a user to an organization and region with a specific role. *Workflow 9.* |
| `D19` | `/admin/memberships/:id` | Membership Details | Membership status & role management actions. *Workflow 9.* |
| `D09` | `/admin/scope-grants` | Scope Grants | Table of fine-grained resource permission grants. *Workflow 9.* |
| `D16` | `/admin/scope-grants/new` | Create Scope Grant | Form granting a user permission on a specific region, org, or incident. *Workflow 9.* |
| `D17` | `/admin/scope-grants/:id` | Scope Grant Details | Grant details and revocation action. *Workflow 9.* |
| `D10` | `/admin/devices` | Registered Devices | Table of registered offline/gateway devices. *Workflow 9.* |
| `D24` | `/admin/devices/new` | Register Device | Form registering a device identity and role (`Gateway`, `Rescue`, `Relay`). *Workflow 9.* |
| `D11` | `/admin/devices/:id` | Device & Credentials | Device metadata, public credentials list, and revocation controls. *Workflow 9.* |
| `D12` | `/admin/devices/:id/credentials/new` | Add Device Credential | Form attaching a public key credential to a registered device. *Workflow 9.* |
| `D13` | `/admin/directories` | Signed Directories & Policies | Read-only status view of signed offline directory policies. *Workflow 9.* |
| `D14` | `/admin/audit` | Audit Log | Immutable chronological log of system and security events. *Workflow 9.* |
| `D15` | `/admin/qualifications` | Volunteer Qualifications | Table of submitted volunteer licenses/certifications awaiting verification. *Workflow 9.* |
| `D21` | `/admin/qualifications/:id` | Qualification Verification | Credential review page with `Verify` / `Reject` actions. *Workflow 9.* |

---

## 3. How to Test Everything & Admin Login Credentials

### A. Admin Username & Password
> **Important:** There is **no default hardcoded admin password** in the repository, and the current `backend/gaith.db` database does **not** contain an admin user yet (it only contains a single unprivileged `user@example.com` row with no roles).

You have two ways to test the Admin Panel and all staff roles:

#### Option 1: Fixture Mode (Instant UI Testing — No Backend Needed)
Run:
```bash
cd /home/idris/Desktop/Pleiades_Devfest26/web
npm run dev
```
1. Open `http://localhost:5173`.
2. Click **Sign in** at the bottom of the left sidebar (`/sign-in`).
3. Enter **any** non-empty email and password (e.g. `admin@gaith.org` / `12345678`) and submit.
4. On **Select Workspace (`/workspace`)**, pick **`GAITH Global Platform · All Regions & Organizations (Platform Administrator)`** to open the Admin Panel (`/admin/users`), or pick any of the other 5 Algerian workspaces (`Algiers`, `Bejaia`, `Djelfa`, `Blida`, `Ghardaia`).
5. Use the sidebar **Workspace** dropdown anytime to switch between `Association Operator`, `Field Reporter`, `Volunteer`, `Regional Coordinator`, and `Platform Administrator`.

#### Option 2: Live API Mode (Real FastAPI + SQLite Database)
First, bootstrap a Platform Admin user in `backend/gaith.db` (one-time setup):
```bash
cd /home/idris/Desktop/Pleiades_Devfest26/backend
../.venv313/bin/python -c "
from app.db.session import SessionLocal
from app.models.identity import User, Role, UserRole
from app.core.security import hash_password

db = SessionLocal()
role = db.query(Role).filter(Role.name == 'admin').first()
if not role:
    role = Role(name='admin', description='Platform Administrator')
    db.add(role)
    db.flush()

user = db.query(User).filter(User.email == 'admin@gaith.org').first()
if not user:
    user = User(
        email='admin@gaith.org',
        full_name='Platform Admin',
        password_hash=hash_password('AdminPass123!'),
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.flush()

if not db.query(UserRole).filter(UserRole.user_id == user.id, UserRole.role_id == role.id).first():
    db.add(UserRole(user_id=user.id, role_id=role.id))
db.commit()
print('Admin ready: admin@gaith.org / AdminPass123!')
"
```
Then start both the backend and live-API frontend together:
```bash
cd /home/idris/Desktop/Pleiades_Devfest26
./run-dev.sh
```
Open `http://127.0.0.1:5173` (and Swagger API docs at `http://127.0.0.1:8000/docs`).

---

### B. Step-by-Step Checklist to Test Website Functions (Live API Mode)
1. **Admin Setup (`/sign-in` -> `/admin/users`)**:
   - Sign in with **`admin@gaith.org`** / **`AdminPass123!`**.
   - Go to **Organizations (`/admin/organizations/new`)**, create an Algerian organization, open it (`/admin/organizations/:id`), and **Verify** it.
   - Go to **Users (`/admin/users/new`)** or **Invitations (`/admin/invitations/new`)** to create/invite staff accounts for `reporter`, `operator`, `volunteer`, and `viewer` roles, and assign them via **Memberships (`/admin/memberships/new`)**.
2. **Public Donor Flow (`/` -> `/statistics` -> `/offers/:ref` -> `/pledges`)**:
   - Sign out, return to `/` (`Shortages`), filter by wilaya, open `/statistics` to verify the live KPI cards & SVG charts, select an open shortage, pledge a quantity to obtain a `DO-...` Drop Reference, and view/cancel it on `/pledges`.
3. **Field Reporter Flow (`/reports/new` -> `/reports`)**:
   - Sign in as your `reporter` account, submit a new field report (2-step review + confirm), and verify it appears in `/reports`.
4. **Operator Flow (`/overview` -> `/reports/review` -> `/needs` -> `/missions` -> `/deliveries`)**:
   - Sign in as your `operator` account:
     - Verify the field report on `/reports/review` and convert it into a Need (`Create Need from Report`).
     - Create a Stock Location (`/stock-locations/new`), Collection Point (`/collection-points/new`), and Physical Receipt (`/receipts/new`).
     - Create a Mission (`/missions/new`), allocate stock (`/missions/:id/allocate`), and offer an assignment (`/missions/:id/assign`).
5. **Volunteer & Verification Flow (`/assignments` -> `/deliveries/new` -> `/deliveries`)**:
   - Sign in as your `volunteer` account, accept the assignment on `/assignments/:id`, submit a delivery report on `/deliveries/new`, then sign back in as `operator` to verify the delivery on `/deliveries/:id`.
6. **Read-Only Viewer Enforcement (`/operations` -> `/missions`)**:
   - Sign in as a `viewer` account and verify the `Read-only viewer workspace: mutations are disabled for your role` banner appears and mutation buttons are disabled/hidden.
7. **Automated Verification Suites**:
   - Backend tests:
     ```bash
     cd /home/idris/Desktop/Pleiades_Devfest26/backend && ../.venv313/bin/pytest tests -v
     ```
   - Frontend production builds (both modes):
     ```bash
     cd /home/idris/Desktop/Pleiades_Devfest26/web && npm run build && VITE_USE_API=1 npm run build
     ```
