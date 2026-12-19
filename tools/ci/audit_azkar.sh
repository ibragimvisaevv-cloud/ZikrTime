#!/usr/bin/env bash
set -euo pipefail
mkdir -p ci-out/screens
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1 || adb shell getprop ro.boot.qemu | grep -qw 1
adb shell cmd connectivity airplane-mode enable
adb shell svc wifi disable
adb shell svc data disable
adb shell wm size 1080x2160
adb shell wm density 420
adb shell settings put system font_scale 1
adb shell settings put system accelerometer_rotation 0
adb shell wm dismiss-keyguard || true
wait_offline() {
  for i in $(seq 1 24); do
    adb shell dumpsys connectivity | grep -i 'Active default network' | head -1 > ci-out/network.txt || true
    adb shell ip route show table all > ci-out/routes.txt
    adb shell ip -6 route show table all >> ci-out/routes.txt
    if grep -Eiq 'none|null|no default' ci-out/network.txt && ! grep -Eq '^default .*dev (eth|wlan|rmnet|radio)' ci-out/routes.txt; then break; fi
    sleep 1
  done
  cat ci-out/network.txt
  if ! grep -Eiq 'none|null|no default' ci-out/network.txt || grep -Eq '^default .*dev (eth|wlan|rmnet|radio)' ci-out/routes.txt; then
    echo 'Active network, aborting'
    grep -E '^default' ci-out/routes.txt || true
    exit 1
  fi
}
wait_offline
adb install azkar.apk
adb logcat -c
adb shell dumpsys package com.zikrtime.app | grep 'versionCode='
python3 -u tools/ci/audit_azkar.py
adb logcat -d -b crash > ci-out/crash.txt
! grep -q 'Process: com.zikrtime.app' ci-out/crash.txt
wait_offline
