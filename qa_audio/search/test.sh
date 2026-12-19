#!/usr/bin/env bash
set -euo pipefail
qemu="$(adb shell getprop ro.kernel.qemu | tr -d '\r')"
echo "ro.kernel.qemu=$qemu"
test "$qemu" = 1
adb root
adb wait-for-device
uid="$(adb shell id -u | tr -d '\r')"
echo "isolated debug AVD user=$uid"
test "$uid" = 0
for rules in iptables ip6tables; do
  adb shell "$rules" -P OUTPUT DROP
  adb shell "$rules" -F OUTPUT
  adb shell "$rules" -A OUTPUT -o lo -j ACCEPT
done
adb shell svc wifi disable
adb shell svc data disable
adb shell ip link set eth0 down || true
adb shell ip link set dummy0 down || true
adb shell cmd connectivity airplane-mode enable
verify_offline() {
  for retry in $(seq 1 36); do
    adb shell dumpsys connectivity > checks/connectivity.txt
    adb shell ip route show table all > checks/routes.txt
    adb shell ip -6 route show table all >> checks/routes.txt
    if grep -Eiq 'Active default network: (none|null)' checks/connectivity.txt && ! grep -Eq '^default ' checks/routes.txt; then break; fi
    sleep 1
  done
  grep -Ei 'Active default network: (none|null)' checks/connectivity.txt
  if grep -E '^default ' checks/routes.txt; then echo 'Unisolated route, stopping'; exit 1; fi
  echo 'No IPv4 or IPv6 default route'
  test "$(adb shell settings get global airplane_mode_on | tr -d '\r')" = 1
  echo 'Airplane mode enabled'
  for rules in iptables ip6tables; do
    entries="$(adb shell "$rules" -S OUTPUT | tr -d '\r')"
    printf "%s\n%s\n" "$rules" "$entries"
    test "$entries" = $'-P OUTPUT DROP\n-A OUTPUT -o lo -j ACCEPT'
  done
}
mkdir -p checks
adb shell settings put system screen_off_timeout 1800000
adb shell settings put secure show_ime_with_hard_keyboard 0
adb shell wm size 1080x2340
adb shell wm density 330
adb shell getprop ro.build.fingerprint
# Let Launcher and PackageManager settle while still offline before installation.
sleep 16
verify_offline
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb install -r app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
adb shell pm grant com.zikrtime.app android.permission.POST_NOTIFICATIONS
adb shell cmd locale set-app-locales com.zikrtime.app --user 0 --locales ru
adb shell dumpsys package com.zikrtime.app | grep 'versionCode=\|versionName='
adb shell am wait-for-broadcast-idle || true
verify_offline
adb logcat -c
adb shell am instrument -w -r -e class com.zikrtime.app.audio.AudioSearchOnly com.zikrtime.app.test/androidx.test.runner.AndroidJUnitRunner | tee checks/instrumentation.txt
adb logcat -d -v threadtime -s SearchCheck > checks/results.log
cat checks/results.log
verify_offline
grep -F 'OK (1 test)' checks/instrumentation.txt
test "$(grep -c 'SEARCH|PASS|' checks/results.log)" = 6
if grep -F 'SEARCH|FAIL|' checks/results.log; then exit 1; fi
