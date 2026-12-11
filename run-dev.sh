#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
venv="$root/.venv"
python="$venv/bin/python"
api_port="${API_PORT:-8000}"
web_port="${WEB_PORT:-5173}"
requirements="$root/backend/requirements.txt"

if [[ ! -x "$python" ]]; then
    "${PYTHON_BIN:-python3}" -m venv "$venv"
fi

if [[ ! -f "$venv/gaith-requirements.txt" ]] || ! cmp -s "$requirements" "$venv/gaith-requirements.txt"; then
    "$python" -m pip install -r "$requirements"
    cp "$requirements" "$venv/gaith-requirements.txt"
fi

cd "$root/web"
if [[ ! -x node_modules/.bin/vite || package-lock.json -nt node_modules/.package-lock.json ]]; then
    npm ci
fi

cd "$root/backend"
export PYTHONDONTWRITEBYTECODE=1
"$python" -c "from app.main import app"
"$python" -m alembic upgrade head

cleanup() {
    for pid in "${api_pid:-}" "${web_pid:-}"; do
        if [[ -n "$pid" ]]; then
            kill "$pid" 2>/dev/null || true
        fi
    done
    wait || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"$python" -m uvicorn app.main:app --host 127.0.0.1 --port "$api_port" --reload &
api_pid=$!
cd "$root/web"
VITE_USE_API=1 GAITH_API="http://127.0.0.1:$api_port" \
    node node_modules/vite/bin/vite.js --host 127.0.0.1 --port "$web_port" --strictPort --bypass-lock &
web_pid=$!

echo "Web: http://127.0.0.1:$web_port"
echo "API docs: http://127.0.0.1:$api_port/docs"
echo "Press Ctrl+C to stop both servers."
wait -n "$api_pid" "$web_pid"
