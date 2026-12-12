# GAITH Web Platform — Demo & Testing Checklist

> See [web-guide.md](./web-guide.md) for the full page/route reference and database bootstrap details.

---

## 1. Choose Your Demo Mode

### Option A — Fixture Mode (Fastest, Pre-Populated Algerian Data)
Best when you want every role, chart, and workflow pre-populated without database setup:
```bash
cd /home/idris/Desktop/Pleiades_Devfest26/web
npm run dev
```
Open `http://localhost:5173`. On `/sign-in`, **any** non-empty email and password works and lets you pick any of the 6 workspaces on `/workspace`.

### Option B — Live API Mode (Real Database Persistence + Real Auth)
Best when demonstrating real FastAPI persistence, JWT login, RBAC enforcement, and Swagger (`/docs`):
1. First, bootstrap an admin account (`admin@gaith.org` / `AdminPass123!`) in `backend/gaith.db` using the Python snippet in `web-guide.md` (because `backend/gaith.db` currently has no admin account).
2. Start both servers using `./run-dev.sh`:
   ```bash
   cd /home/idris/Desktop/Pleiades_Devfest26
   ./run-dev.sh
   ```
   - Web app: `http://127.0.0.1:5173`
   - Swagger API docs: `http://127.0.0.1:8000/docs`

> **Tip for Live API Mode:** Before presenting, log in as `admin@gaith.org` and seed at least one verified Algerian organization, region, item, collection point, verified need, and staff accounts (`reporter`, `operator`, `volunteer`, `viewer`), otherwise public shortages and staff queues will start empty.

---

## 2. Pre-Demo Technical Checks (5 Minutes Before Presenting)

Run these commands to confirm everything is healthy:
```bash
# 1. Backend tests (expect 49 passed, 1 skipped)
cd /home/idris/Desktop/Pleiades_Devfest26/backend && ../.venv313/bin/pytest tests -v

# 2. Frontend production builds (both modes)
cd /home/idris/Desktop/Pleiades_Devfest26/web && npm run build && VITE_USE_API=1 npm run build
```
Also verify in the browser:
- Desktop (`>=1000px`): only **one** navigation bar on the left side (`.side`), no horizontal topbar, centered page content, transparent `logo.svg`.
- Mobile (`<1000px` or browser DevTools `390x844`): left sidebar collapses into the menu button + slide-out drawer.
- Zero unexpected console errors in DevTools.

---

## 3. Everything to Test (Step-by-Step Demo Flow)

### Act 1 — Public / Donor Portal (No Login Required)
1. **Browse & Filter Shortages (`/`)**:
   - Confirm Algerian wilayas appear (`Algiers`, `Oran`, `Constantine`, `Bejaia`, `Ghardaia`, etc.).
   - Click region filter chips and verify the shortage count and cards update.
   - Point out that quantities are shown as **ranges/bands** (privacy protection).
2. **Regional Statistics & Charts (`/statistics`)**:
   - Verify all **4 KPI cards** (`Total Needs Reported`, `Open Needs`, `Partially Covered`, `Fulfilled`).
   - Verify both **SVG charts** render (`Needs by Region` stacked horizontal bars + `Coverage Share` donut chart).
   - Verify the table below matches the charts and suppresses small buckets (`< 5`) as `—`.
3. **Create & Track a Pledge (`/offers/:ref` -> `/pledges`)**:
   - Click any shortage card -> review collection point details -> enter a pledge quantity -> submit.
   - Confirm a **Drop Reference** (`DO-...`) is generated.
   - Open **My Pledges (`/pledges`)**, confirm the pledge appears, and test cancelling an unfulfilled pledge.

---

### Act 2 — Authentication & Multi-Role Workspace Switching
1. **Sign In (`/sign-in`)**:
   - Click **Sign in** at the bottom of the left sidebar.
   - Confirm the centered login card, `"Have an invitation? Create account"` (`/enroll`), and `"Back to shortages"` (`/`) links work.
2. **Enrollment (`/enroll`)** *(Live API Mode)*:
   - Invite a user from Admin -> `/admin/invitations/new`, copy the token, sign out, and create an account on `/enroll`.
3. **Workspace Switcher (`/workspace`)**:
   - Confirm multi-role users land on `/workspace` and can switch active `(Organization · Region · Role)` from either `/workspace` or the sidebar `Workspace` dropdown.

---

### Act 3 — Field Reporter / Assessor (`rep`)
1. **Submit Field Report (`/reports/new` -> `/reports` -> `/reports/:id`)**:
   - Fill incident, Algerian region, source type, category, urgency, location, and notes.
   - Verify the **2-step review screen** (`Review details before submitting`) -> `Confirm & submit`.
   - Open `/reports` and click the report row to view `/reports/:id`.
2. **Field Assessments (`/assessments/new` -> `/assessments`)**:
   - Submit a population assessment and verify it appears in the table.
3. **Anonymized Beneficiaries (`/beneficiaries/new` -> `/beneficiaries`)**:
   - Register a household and confirm **no personal names** are exposed in `/beneficiaries`.

---

### Act 4 — Association Operator (`aso`)
1. **Operations Overview (`/overview`)**:
   - Check all 4 dashboard cards (`Reports Awaiting Review`, `Deliveries Pending Confirmation`, `Open Verified Needs`, `Active Missions`).
2. **Verify Report -> Create Need (`/reports/review` -> `/reports/:id` -> `/needs/from-report/:id`)**:
   - Open a pending report, verify it, and convert it into a Humanitarian Need (`/needs`).
   - Open a need (`/needs/:id`) and test **Revise Need (`/needs/:id/revise`)**.
3. **Inventory & Collection Points (`/collection-points`, `/receipts/new`, `/inventory`, `/movements`)**:
   - Open `/collection-points` (or create one on `/collection-points/new`).
   - Record a physical receipt (`/receipts/new`) and confirm a new lot appears in **Inventory (`/inventory`)** and an immutable entry appears in **Movements (`/movements`)**.
   - Test **Stock Adjustment (`/inventory/adjust`)** on a lot.
4. **Missions, Allocations & Transfers (`/missions`, `/missions/:id`, `/transfers`)**:
   - Create a mission (`/missions/new`) -> open it (`/missions/:id`) -> **Allocate Stock (`/missions/:id/allocate`)** -> check **Eligible Volunteers (`/volunteers/candidates`)** -> **Offer Assignment (`/missions/:id/assign`)**.
   - Test **Propose Stock Transfer (`/transfers/new`)** and inspect progression on `/transfers/:id`.

---

### Act 5 — Volunteer (`vol`)
1. **Availability (`/availability`)**:
   - Update availability status (`Available` / `Deployed` / `Unavailable`) and check qualifications.
2. **Accept Assignment & Submit Delivery (`/assignments` -> `/assignments/:id` -> `/deliveries/new`)**:
   - Open an offered assignment, **Accept** it, then submit a delivery report (`/deliveries/new`).
   - Confirm it appears in **Delivery History (`/deliveries/history`)**.
3. **Operator Delivery Confirmation (`/deliveries` -> `/deliveries/:id`)**:
   - Switch back to **Association Operator**, open the submitted delivery, and **Verify** it so stock and need fulfillment update.

---

### Act 6 — Coordinator & Read-Only Viewer (`crd`)
1. **Operations Center (`/operations`)**:
   - Check the 4 queues (`Open Offline SOS Requests`, `Open Conflicts`, `Unverified Needs`, `Regions Without Recent Assessments`).
2. **Synced Offline Records & Incidents**:
   - Browse `/incidents` (+ `/incidents/new`), `/sos` -> `/sos/:id`, `/sync-batches` -> `/sync-batches/:id`, `/evidence` -> `/evidence/:id`, and `/conflicts` -> `/conflicts/:id`.
   - Record a service outcome (`/outcomes/new`) and view `/feedback`.
3. **Read-Only Viewer Check** *(Live API Mode)*:
   - Log in with a `viewer` membership and open `/missions` -> confirm the **"Read-only viewer workspace"** banner appears and create/edit actions are disabled.

---

### Act 7 — Platform Administrator (`adm`)
1. **Users & Invitations (`/admin/users`, `/admin/invitations`)**:
   - Create a user (`/admin/users/new`), inspect `/admin/users/:id` (toggle active/inactive), and issue an invitation (`/admin/invitations/new`).
2. **Roles, Organizations & Memberships (`/admin/roles`, `/admin/organizations`, `/admin/memberships`, `/admin/scope-grants`)**:
   - Register and **Verify** an organization (`/admin/organizations/new` -> `/admin/organizations/:id`).
   - Assign a user to an organization/region (`/admin/memberships/new`) and test `/admin/scope-grants/new`.
3. **Devices, Qualifications & Audit Log (`/admin/devices`, `/admin/qualifications`, `/admin/audit`)**:
   - Register a device (`/admin/devices/new`) and add a credential (`/admin/devices/:id/credentials/new`).
   - Verify a volunteer qualification (`/admin/qualifications/:id`).
   - Open **Audit Log (`/admin/audit`)** to show immutable action history.

---

### Act 8 — Sign Out & Security Guard Check
1. Click **Sign out** in the sidebar footer -> verify `/session` displays **Signed out**.
2. Manually navigate to `/reports` or `/admin/users` while signed out -> verify the **Sign in required** blocked screen appears with no leaked data.
