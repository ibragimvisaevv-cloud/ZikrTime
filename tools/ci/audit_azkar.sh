#!/usr/bin/env bash
set -euo pipefail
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
