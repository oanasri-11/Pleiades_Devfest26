# GAITH web

React + Vite front end for the GAITH (غيث) web design: public donor site and the staff workspaces. Arabic-first, `lang="ar-DZ" dir="rtl"`.

```
npm install
npm run dev        # http://localhost:5173, /api is proxied to http://localhost:8000
npm run build
```

- Design tokens: `src/styles/tokens.css` (from the brand sheet). Component styles: `src/styles/app.css`. Layout switches on the frame width (container queries), so the 1440 / 768 / 390 previews are exact.
- Screen inventory and synthetic fixtures: `src/data/screens.js`. Table, detail, form and dashboard pages render from it.
- The bar at the top is prototype scaffolding (role, page state, viewport). It is not authentication.
- **Fixture mode (default)**: every screen runs on synthetic data and the prototype bar.
- **Live mode** (`VITE_USE_API=1 npm run dev`, backend on :8000 or `GAITH_API=<url>`): real sign-in (`/session/login`, `/session/logout`, `/session/enroll`), session restore after reload (token in `sessionStorage`, sent as `Authorization: Bearer`), workspace picker from real memberships, role from the membership (platform administrator from the global `admin` role), public offers / statistics / pledge / status / cancel, and live lists for R01, S02, S05, S08, S15, C02, D01, D06, D08 with `next_cursor` paging. A 401 ends the session and shows the session-expired screen; a 403 shows the forbidden state. The pledge management token stays in `localStorage` on the donor's device and is only sent in request bodies.
- **Live coverage**: every list, detail page and data form for the donor, reporter, operator, volunteer, coordinator and platform-admin screens runs against the real API (reports, needs, missions and allocations, dispatch, delivery reports and confirmation, stock and receipts, transfers, SOS / sync / conflicts / evidence / service outcomes, users, organizations, memberships, scope grants, devices and credentials, qualifications). The role comes from the membership, not from the prototype bar. Dashboards (S01, C01) show the first few rows of short list queries because the backend has no counters.
- Still fixture-only in live mode: walkthroughs, the prototype state selector, and the screens marked `gap` in the registry (for example D13 directories and policies), which have no backend route. Detail actions the backend refuses (self-review, wrong mission state, missing reason) show the backend code and message.
- Code: `src/api/client.js` (fetch + errors), `src/api/live.js` (lists, dashboards, lookups), `src/api/detail.js` and `detail_ops.js` (detail builders and actions), `src/api/forms.js` (live forms), `src/state/auth.jsx` (session), `src/pages/PublicLive.jsx` (donor pages).
- Backend gaps still open: password reset, `/operations`, `/wasl`, and item / region / collection-point labels in `/public/offers` (live donor cards show quantity band, unit and a short ID instead). Listed on the screen index page (`/_index`).
- More backend gaps found while wiring: `/users` is admin-only, so operators and coordinators see volunteers as "متطوع xxxx"; a reporter needs a scope grant to list incidents; operators cannot list other organizations' stock locations (cross-org transfers need the destination location ID pasted in); there is no GET for a single rescue-evidence record (the detail screen pages through the list); `requirements.txt` pulls heavy AI packages that are not needed to run the API.
