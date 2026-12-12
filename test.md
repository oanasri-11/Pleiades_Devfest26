# GAITH test accounts (synthetic demo data)

Start everything with `./start-all.sh` (backend + web; migrations and demo data are loaded automatically).
Web: http://127.0.0.1:5173 · API docs: http://127.0.0.1:8000/docs

**All accounts share the password:** `Gaith@Demo2026`

| Email | Workspace(s) | Scope |
|---|---|---|
| `admin@gaith-demo.org` | Platform Administrator | Global: users, roles, memberships, audit, devices, offline/SOS, conflicts |
| `operator@gaith-demo.org` | Association Operator (3 workspaces) | Al-Amal Relief Association · Algiers; Tadamoun Relief Network · Bejaia and · Batna (org admin) |
| `coordinator@gaith-demo.org` | Regional Coordinator (2 workspaces) | Sahara Logistics Relief Initiative · Djelfa; Tadamoun Relief Network · Batna |
| `reporter@gaith-demo.org` | Field Reporter & Assessor | Tadamoun Relief Network · Bejaia |
| `volunteer@gaith-demo.org` | Field Volunteer | Saharan Emergency Response Network · Ghardaia (has 6 mission assignments) |
| `viewer@gaith-demo.org` | Read-only viewer | Sahara Logistics Relief Initiative · Djelfa |
| `volunteer1@gaith-demo.org` … `volunteer8@gaith-demo.org` | Field Volunteer | Ghardaia, extra volunteers for candidate/assignment lists |

The public donor portal (offers, pledges, statistics) needs no login.

## Seeded data
- 6 regions (Algiers, Bejaia, Blida, Djelfa, Ghardaia, Batna), 4 organizations
- 6 item types with stock lots in 4 warehouses and 4 collection points
- 6 incidents (the Discovery Map has 9 irregular zones for each; all zones are on land, and **Batna Aures snowstorm** is a fully inland demo area), 60 verified needs, 30 field reports, 10 missions, volunteer qualifications and assignments
- 3 field devices and 10 offline SOS requests

## Notes
- Data is synthetic. The seed (`backend/seed_demo.py`) is idempotent: it does nothing if the admin account already exists. To reset, stop the servers, delete `backend/gaith.db` and start again.
- Operational data is scoped by membership: the platform admin sees users/audit/offline data, while stock, needs and missions are visible through the organization workspaces.
- Phone mesh: `./mesh-keys.sh` prints the backend public keys for `android/local.properties`.
