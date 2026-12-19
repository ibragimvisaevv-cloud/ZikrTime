#!/usr/bin/env bash
# Runner only. All data belongs to disposable virtual Android devices.
set -euo pipefail
mkdir -p ci-out/screens
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1 || adb shell getprop ro.boot.qemu | grep -qw 1
adb shell getprop ro.build.fingerprint | tee ci-out/avd.txt
adb wait-for-device
adb shell svc power stayon true
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard || true
# Disable the guest's mobile and Wi-Fi adapters before any random interaction.
#!/usr/bin/env bash
set -euo pipefail
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1
adb root
adb wait-for-device
mkdir -p ci-out checks
adb shell iptables -P OUTPUT DROP
adb shell iptables -A OUTPUT -o lo -j ACCEPT
adb shell ip6tables -P OUTPUT DROP
adb shell ip6tables -A OUTPUT -o lo -j ACCEPT
adb shell svc wifi disable
adb shell svc data disable
adb shell ip link set eth0 down || true
adb shell ip link set dummy0 down || true
adb shell cmd connectivity airplane-mode enable
# An Android emulator may also have an Ethernet adapter. Reject any default Internet route.
for retry in $(seq 1 24); do
  adb shell dumpsys connectivity | grep -i 'Active default network' | head -1 > ci-out/net-default.txt || true
  adb shell ip route show table all > ci-out/routes.txt
  adb shell ip -6 route show table all >> ci-out/routes.txt
  if grep -Eiq 'none|null|no default' ci-out/net-default.txt && ! grep -Eq '^default .*dev (eth|wlan|rmnet|radio)' ci-out/routes.txt; then break; fi
  sleep 1
done
cat ci-out/net-default.txt
if ! grep -Eiq 'none|null|no default' ci-out/net-default.txt || grep -Eq '^default .*dev (eth|wlan|rmnet|radio)' ci-out/routes.txt; then
  echo 'No isolated network state available, no app installation performed'
  grep -E '^default' ci-out/routes.txt || true
  exit 1
fi
cp -f ci-out/*.txt checks/
adb shell iptables -S OUTPUT | head -2 | grep -- '-P OUTPUT DROP'
adb shell ip6tables -S OUTPUT | head -2 | grep -- '-P OUTPUT DROP'

adb shell svc wifi disable
adb shell svc data disable
adb shell settings put global airplane_mode_on 1
adb shell am broadcast -a android.intent.action.AIRPLANE_MODE --ez state true || true
adb shell cmd connectivity airplane-mode enable
# An Android emulator may also have an Ethernet adapter. Reject any default Internet route.
for retry in $(seq 1 24); do
  adb shell dumpsys connectivity | grep -i 'Active default network' | head -1 > ci-out/net-default.txt || true
  adb shell ip route show table all > ci-out/routes.txt
  adb shell ip -6 route show table all >> ci-out/routes.txt
  if grep -Eiq 'none|null|no default' ci-out/net-default.txt && ! grep -Eq '^default .*dev (eth|wlan|rmnet|radio)' ci-out/routes.txt; then break; fi
  sleep 1
done
cat ci-out/net-default.txt
if ! grep -Eiq 'none|null|no default' ci-out/net-default.txt || grep -Eq '^default .*dev (eth|wlan|rmnet|radio)' ci-out/routes.txt; then
  echo 'No isolated network state available, no app installation performed'
  grep -E '^default' ci-out/routes.txt || true
  exit 1
fi
adb shell wm size 1080x2160
adb shell wm density 420
adb shell settings put system font_scale 1
adb logcat -c
adb logcat -v threadtime -b main -b system -b crash -b events > ci-out/logcat.txt 2>&1 &
logpid=$!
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
adb install images/58.apk
adb shell cmd locale set-app-locales com.zikrtime.app --user 0 --locales ru
python3 -u tools/ci/audit_dec_"$1".py
