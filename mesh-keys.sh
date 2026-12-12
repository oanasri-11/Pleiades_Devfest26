#!/usr/bin/env bash
# Print the backend mesh public keys as Gradle properties (add to android/local.properties).
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$root/backend"
"$root/.venv/bin/python" -c "from app.services.mesh import public_keys; [print(f'{k}={v}') for k,v in public_keys().items()]"
echo "wasl.backendUrl=http://10.0.2.2:8000/api/v1   # emulator -> host; use https:// for release"
