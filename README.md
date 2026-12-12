# GHAITH — Connected Relief

GHAITH (غيث) is a humanitarian relief coordination platform designed to connect field teams, relief organizations, volunteers, and donors during emergencies. Its web portal and API support reporting and verifying needs, coordinating stock and missions, and publishing privacy-conscious information for donors. The WASL Android app is designed to let requests move between nearby phones when internet access is unavailable, then sync with the platform when a connection returns.

This repository contains the web portal, FastAPI service, and Android app. The architecture and challenge documents describe the wider design; the project overview below focuses on what is present in this codebase.

## Project overview

- **Public portal:** Browse verified shortages, view regional statistics and discovery-map information, and create and track donation pledges.
- **Relief operations:** Staff workspaces cover field reports and assessments, needs, beneficiaries, inventory, missions, volunteer assignments, deliveries, transfers, and offline SOS review.
- **Accounts and privacy:** The API provides authenticated sessions and role- and organization-scoped access. Public endpoints expose aggregate information rather than operational records.
- **Offline field app:** WASL is a native Android application with a BLE GATT relay, locally stored signed/encrypted messages, and request/status screens. The project includes protocol and cryptography tests; testing BLE on physical phones has not yet been completed.

The architecture documents also describe an SMS delivery layer, but the current Android transport and test guide focus on BLE. Do not treat SMS delivery as a ready-to-demo feature.

## Architecture

```mermaid
flowchart LR
  Person[Affected person] --> App[WASL Android app]
  App <-->|BLE relay while offline| Relay[Nearby Android phones]
  App -->|HTTPS when connected| API[FastAPI service]
  Browser[Public and staff browsers] --> Portal[React web portal]
  API --> DB[(SQLite for local development<br/>PostgreSQL supported)]
  Portal -->|/api/v1 through Vite proxy| API
```

For detailed system and data-flow diagrams, see [architecture/00-architecture.md](architecture/00-architecture.md). More implementation and verification notes are in [MESH_TESTING.md](MESH_TESTING.md) and [demo-checklist.md](demo-checklist.md).

## Technology

| Component | Main technologies |
|---|---|
| Android field app | Kotlin, Jetpack Compose, Android BLE GATT, libsodium via LazySodium |
| Backend API | Python 3.13, FastAPI, SQLAlchemy, Alembic, SQLite by default; PostgreSQL supported |
| Web portal | React 19, Vite 8, React Router, Leaflet |

## Requirements

- Git
- Python 3.13 (the repository pins 3.13.9 in `.python-version`)
- Node.js 20.19+ or 22.12+, with npm
- For the Android app: JDK 17, Android SDK (API 36 platform), and either an Android 7.0 / API 24+ phone or an emulator. Android Studio can install the required SDK components.

## Install and run the web portal and API

From a terminal:

```bash
git clone https://github.com/oanasri-11/Pleiades_Devfest26.git
cd Pleiades_Devfest26
```

Optionally create the backend environment file:

```bash
cp backend/.env.example backend/.env
```

The example config uses SQLite at `backend/gaith.db`; no database server is needed for local development. You can edit `backend/.env` to select another database with `DATABASE_URL`. Keep production secrets out of the repository and configure a strong `AUTH_SECRET_KEY` (at least 32 characters) before using a production environment.

Start the application:

```bash
./start-all.sh
```

On first startup, the script creates `.venv`, installs `backend/requirements.txt`, installs web dependencies with `npm ci`, applies database migrations, and seeds demo data if the demo admin account is not already present. These steps initialize a new local database as well as start the services. Open:

- Web portal: <http://127.0.0.1:5173>
- API documentation: <http://127.0.0.1:8000/docs>

Press **Ctrl+C** to stop both services. `API_PORT` and `WEB_PORT` can be set to change their ports. The API binds to all network interfaces for local-device testing; do not expose this development server to an untrusted network.

## Demo accounts

The seed creates synthetic demo data. Every listed account uses the password **`Gaith@Demo2026`**.

| Account | Workspace |
|---|---|
| `admin@gaith-demo.org` | Platform administrator |
| `operator@gaith-demo.org` | Association operator (also has an organization-admin membership) |
| `coordinator@gaith-demo.org` | Regional coordinator |
| `reporter@gaith-demo.org` | Field reporter / assessor |
| `volunteer@gaith-demo.org` | Field volunteer |
| `viewer@gaith-demo.org` | Read-only viewer |
| `volunteer1@gaith-demo.org` … `volunteer8@gaith-demo.org` | Additional field volunteers |

The public donor portal does not require an account. See [test.md](test.md) for seeded scopes and example data. The seed script does not reset or refresh an existing demo database.

## Build and run the Android app (optional)

Install JDK 17 and Android SDK platform 36, then set `ANDROID_HOME` to your SDK directory if it is not at the default location (`$HOME/Android/Sdk`). Connect an authorized USB-debugging phone, or create an Android Virtual Device in Android Studio. The mobile launcher looks for an emulator named `WASL_API_34` by default; set `ANDROID_AVD` to use another AVD name.

To start the web/API services and build/install/launch the app:

```bash
./start-all.sh --mobile
```

To run the Android unit tests:

```bash
cd android
./gradlew testDebugUnitTest
```

Emulators cannot exercise BLE advertising. Physical BLE testing requires real phones; the steps and current test status are documented in [MESH_TESTING.md](MESH_TESTING.md). For mesh-to-backend testing, configure the backend public keys and URL in `android/local.properties` as described there. Do not use throwaway debug keys for requests that need to be decrypted by the backend.
