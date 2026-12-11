#!/usr/bin/env bash
set -euo pipefail

root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Android/Sdk}}"
adb="$sdk/platform-tools/adb"
emulator="$sdk/emulator/emulator"
avd="${ANDROID_AVD:-WASL_API_34}"

if [[ ! -x "$adb" ]]; then
    echo "ADB was not found. Set ANDROID_HOME to your Android SDK directory." >&2
    exit 1
fi

"$adb" start-server
serial="${ANDROID_SERIAL:-}"
if [[ -z "$serial" ]]; then
    if ! serial="$("$adb" get-serialno 2>/dev/null)"; then
        devices="$("$adb" devices)"
        if [[ -n "$(awk 'NR > 1 && NF { print $1 }' <<< "$devices")" ]]; then
            echo "Select a device with ANDROID_SERIAL, or authorize it if prompted." >&2
            echo "$devices" >&2
            exit 1
        fi

        if [[ ! -x "$emulator" ]] || ! "$emulator" -list-avds | grep -Fx "$avd" >/dev/null; then
            echo "Create the $avd emulator in Android Studio or connect a phone with USB debugging enabled." >&2
            exit 1
        fi

        emulator_log="$(mktemp "${TMPDIR:-/tmp}/wasl-emulator.XXXXXX")"
        echo "Starting $avd. Emulator log is at $emulator_log"
        nohup "$emulator" -avd "$avd" -no-snapshot-load -gpu "${ANDROID_GPU:-software}" </dev/null >"$emulator_log" 2>&1 &
        emulator_pid=$!
        for ((second = 0; second < 180; second++)); do
            if serial="$("$adb" -e get-serialno 2>/dev/null)"; then
                break
            fi
            if ! kill -0 "$emulator_pid" 2>/dev/null; then
                echo "The emulator exited. See $emulator_log" >&2
                exit 1
            fi
            sleep 1
        done
    fi
fi

if [[ -z "$serial" || "$serial" == unknown ]]; then
    echo "No Android device became available." >&2
    exit 1
fi

device=("$adb" -s "$serial")
echo "Waiting for Android on $serial"
for ((second = 0; second < 180; second++)); do
    boot_completed="$("${device[@]}" shell getprop sys.boot_completed 2>/dev/null || true)"
    if [[ "${boot_completed//$'\r'/}" == 1 ]]; then
        break
    fi
    sleep 1
done
if [[ "${boot_completed//$'\r'/}" != 1 ]]; then
    echo "Android did not finish booting on $serial. Check adb devices and authorize USB debugging if prompted." >&2
    exit 1
fi

cd "$root/android"
export ANDROID_HOME="$sdk"
./gradlew :app:assembleDebug
if [[ "$serial" == emulator-* ]]; then
    drawing_enabled="$("${device[@]}" shell getprop debug.hwui.drawing_enabled)"
    if [[ "${drawing_enabled//$'\r'/}" == 0 ]]; then
        echo "Enabling screen rendering on $serial"
        "${device[@]}" shell setprop debug.hwui.drawing_enabled 1
    fi
fi
"${device[@]}" install -r app/build/outputs/apk/debug/app-debug.apk
"${device[@]}" shell am start -W -S -n dz.pleiades.wasl/.MainActivity
