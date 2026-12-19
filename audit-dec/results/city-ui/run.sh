#!/usr/bin/env bash
set -euo pipefail
D=audit-dec/results/city-ui
mkdir -p evidence/screens evidence/dumps
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1
adb root
adb wait-for-device
adb shell id
adb shell settings put global auto_time 0
adb shell settings put global auto_time_zone 0
adb shell settings put system time_12_24 24
adb shell cmd connectivity airplane-mode enable
adb shell svc wifi disable
adb shell svc data disable
adb shell ip link set eth0 down || true
mkdir -p ci-out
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
cp ci-out/net-default.txt evidence/
adb shell wm size 540x2450
adb shell wm density 160
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb install -g app/build/outputs/apk/debug/app-debug.apk
adb install tmp/city.apk
adb shell appwidget grantbind --package com.zikrtime.cityprobe || true
adb shell cmd appops set com.zikrtime.app SCHEDULE_EXACT_ALARM allow || true
adb shell dumpsys connectivity > evidence/connectivity.txt
adb shell dumpsys package com.zikrtime.app | grep 'versionCode\|versionName' > evidence/build.txt
adb shell getprop ro.build.fingerprint >> evidence/build.txt
adb shell wm size >> evidence/build.txt
adb shell wm density >> evidence/build.txt
adb shell getprop persist.sys.timezone >> evidence/build.txt
adb logcat -c
adb forward tcp:18187 localabstract:city-audit
python3 -u "$D/journey.py" "$PART" 2>&1 | tee evidence/log.txt
