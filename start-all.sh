#!/usr/bin/env bash
# Start everything: FastAPI backend (migrations + demo data) + web app. Accounts: see test.md.
# Usage: ./start-all.sh            backend + web (API listens on the LAN)
#        ./start-all.sh --mobile   also build/install/launch the Android app on one emulator/phone
#        ./start-all.sh --phones   mesh test: pin backend keys + LAN URL into android/local.properties,
#                                  build once and install on EVERY connected phone (adb devices)
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
api_port="${API_PORT:-8000}"

start_dev() {
    cleanup() { kill "${dev_pid:-}" 2>/dev/null || true; wait || true; }
    trap cleanup EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    "$root/run-dev.sh" &
    dev_pid=$!
}

wait_api() {
    for ((i = 0; i < 120; i++)); do
        curl -fs "http://127.0.0.1:$api_port/docs" >/dev/null 2>&1 && return 0
        kill -0 "$dev_pid" 2>/dev/null || { echo "run-dev.sh exited early." >&2; exit 1; }
        sleep 1
    done
    echo "API did not come up." >&2; exit 1
}

case "${1:-}" in
    --mobile)
        start_dev
        sleep 5
        "$root/run-mobile.sh" || echo "Mobile launch failed; web + API keep running." >&2
        wait "$dev_pid"
        ;;
    --phones)
        sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}"
        adb="$sdk/platform-tools/adb"
        [[ -x "$adb" ]] || { echo "adb not found; set ANDROID_HOME." >&2; exit 1; }
        lan_ip="${LAN_IP:-$(hostname -I | awk '{print $1}')}"
        [[ -n "$lan_ip" ]] || { echo "Could not detect LAN IP; set LAN_IP=..." >&2; exit 1; }
        start_dev
        wait_api
        props="$root/android/local.properties"
        touch "$props"
        sed -i '/^wasl\./d' "$props"
        "$root/mesh-keys.sh" | grep -E '^wasl\.(backendBoxPk|backendSignPk)=' >> "$props"
        echo "wasl.backendUrl=http://$lan_ip:$api_port/api/v1" >> "$props"
        echo "Wrote mesh keys + backend URL http://$lan_ip:$api_port/api/v1 to android/local.properties"
        (cd "$root/android" && ANDROID_HOME="$sdk" ./gradlew :app:assembleDebug)
        apk="$root/android/app/build/outputs/apk/debug/app-debug.apk"
        mapfile -t serials < <("$adb" devices | awk 'NR>1 && $2=="device" {print $1}')
        [[ ${#serials[@]} -gt 0 ]] || echo "No authorized devices found (adb devices)." >&2
        for s in "${serials[@]}"; do
            [[ "$s" == emulator-* ]] && { echo "Skipping emulator $s (no BLE)"; continue; }
            echo "Installing on $s"
            "$adb" -s "$s" install -r "$apk" || echo "Install failed on $s" >&2
        done
        echo "Done. On each phone: More -> Mesh debug (BLE) -> Start mesh. Phone C needs Wi-Fi on the same network as this PC."
        wait "$dev_pid"
        ;;
    "")
        exec "$root/run-dev.sh"
        ;;
    *)
        echo "Unknown option: $1 (use --mobile or --phones)" >&2
        exit 2
        ;;
esac
