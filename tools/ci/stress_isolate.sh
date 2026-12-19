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
adb shell 'iptables -I OUTPUT 1 ! -o lo -j DROP'
adb shell 'ip6tables -I OUTPUT 1 ! -o lo -j DROP'
adb shell svc wifi disable
adb shell svc data disable || true
adb shell ip link set eth0 down || true
adb shell ip link set dummy0 down || true
if [ "$(adb shell getprop ro.build.version.sdk | tr -d '\r')" -lt 31 ]; then
  adb shell settings put global airplane_mode_on 1
  adb shell am broadcast -a android.intent.action.AIRPLANE_MODE --ez state true || true
else
  adb shell cmd connectivity airplane-mode enable
fi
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
