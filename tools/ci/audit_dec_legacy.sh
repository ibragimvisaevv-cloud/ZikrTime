#!/usr/bin/env bash
# Runner only. All data belongs to disposable virtual Android devices.
set -euo pipefail
mkdir -p ci-out/screens
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1 || adb shell getprop ro.boot.qemu | grep -qw 1
adb shell getprop ro.build.fingerprint | tee ci-out/avd.txt
adb wait-for-device
sleep 12
adb shell svc power stayon true || echo 'Will verify resulting state'
adb shell input keyevent KEYCODE_WAKEUP || echo 'Will verify resulting state'
adb shell wm dismiss-keyguard || true
# Disable the guest's mobile and Wi-Fi adapters before any random interaction.
adb shell svc wifi disable || echo 'Will verify resulting state'
adb shell svc data disable || echo 'Will verify resulting state'
adb shell settings put global airplane_mode_on 1 || echo 'Will verify resulting state'
adb shell am broadcast -a android.intent.action.AIRPLANE_MODE --ez state true || true
adb shell wm size 1080x2160 || echo 'Will verify resulting state'
adb shell wm density 420 || echo 'Will verify resulting state'
adb shell settings put system font_scale 1 || echo 'Will verify resulting state'
adb shell dumpsys connectivity > ci-out/network-start.txt
adb shell wm size
adb shell wm density
adb logcat -c || true
adb logcat -v threadtime -b main -b system -b crash -b events > ci-out/logcat.txt 2>&1 &
logpid=$!
set +x
cleanup() {
  set +e
  adb shell dumpsys meminfo com.zikrtime.app > ci-out/memory-final.txt
  adb shell dumpsys gfxinfo com.zikrtime.app framestats > ci-out/gfx-final.txt
  adb shell dumpsys activity exit-info com.zikrtime.app > ci-out/exits.txt
  adb logcat -b crash -d > ci-out/crashes.txt
  kill "$logpid" 2>/dev/null
  grep -Ei 'am_crash|am_anr|ANR in |FATAL EXCEPTION|Fatal signal|[Ee]xception|Skipped [0-9]+ frames|OutOfMemoryError' ci-out/logcat.txt > ci-out/diagnostics.txt
  grep -Ei '(am_crash|am_anr|ANR in ).*com\.zikrtime\.app|com\.zikrtime\.app.*Fatal signal' ci-out/diagnostics.txt > ci-out/event-failures.txt
  grep -E 'Process: com\.zikrtime\.app,|>>> com\.zikrtime\.app <<<' ci-out/crashes.txt >> ci-out/event-failures.txt
  printf '%s\n' "Diagnostic lines do not in themselves establish product defects"
  wc -l ci-out/{logcat,diagnostics,crashes,event-failures}.txt
  grep -E 'Total frames|Janky frames|percentile' ci-out/gfx-final.txt | head -15
  gzip -f ci-out/logcat.txt
  if test -s ci-out/event-failures.txt; then cat ci-out/event-failures.txt; exit 1; fi
}
trap cleanup EXIT
python3 -u tools/ci/audit_dec_"$1".py
