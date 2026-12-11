# GAITH Web Frontend

React 19 + Vite 8 web interface for the **GAITH** humanitarian relief coordination platform (English-first, `lang="en" dir="ltr"`), serving the public donor portal and five staff workspaces.

## Quick Start

```bash
npm install
npm run dev                  # Fixture mode (http://localhost:5173)
VITE_USE_API=1 npm run dev   # Live API mode proxying /api -> http://localhost:8000 (or GAITH_API)
npm run build
```

## Architecture & Modes

- **Design Tokens & Styles:** `src/styles/tokens.css` and `src/styles/app.css` (responsive LTR frame via CSS container queries across desktop sidebar, tablet drawer, and mobile stacked tables).
- **Fixture Mode (`npm run dev`, default):** Runs with synthetic multi-country coordination datasets covering **Algeria**, **Bejaia (Algeria)**, and **Djelfa** in `src/data/fixtures.js` and `src/data/screens.js`, supporting all six workspaces (`Public / Donor`, `Reporter / Assessor`, `Association Operator`, `Volunteer`, `Coordinator / Viewer`, `Platform Administrator`).
- **Live API Mode (`VITE_USE_API=1 npm run dev`):**
  - Authenticates staff against `/api/v1/session/login`, `/api/v1/session/logout`, and `/api/v1/session/enroll` using `Authorization: Bearer <JWT>` in `sessionStorage` and `Idempotency-Key` headers on mutations (`src/api/client.js`).
  - Derives workspaces and read-only (`viewer`) restrictions strictly from server-side memberships and global roles (`src/state/auth.jsx`).
  - Never falls back to fixture data when backend calls fail; API errors, 401 expiry, and 403/404 restrictions surface explicit UI states (`src/pages/Generic.jsx`, `src/pages/PublicLive.jsx`).
  - Pledge management tokens remain in donor browser `localStorage` and are sent only in request bodies.
- **Deferred / External Items:** Signed offline directory publishing (`D13`), password reset, and offline peer/gateway batch ingest routes remain outside the online REST surface.
