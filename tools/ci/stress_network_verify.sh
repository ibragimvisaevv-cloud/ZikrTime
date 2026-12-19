#!/usr/bin/env bash
set -euo pipefail
stage="$1"
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1
test "$(adb shell settings get global airplane_mode_on | tr -d '\r')" = 1
adb shell dumpsys connectivity | grep -i 'Active default network' | head -1 > "ci-out/net-$stage.txt"
grep -Eiq 'none|null|no default' "ci-out/net-$stage.txt"
adb shell ip route show table all > "ci-out/routes-$stage.txt"
adb shell ip -6 route show table all >> "ci-out/routes-$stage.txt"
if grep -Eq '^default .*dev (eth|wlan|rmnet|radio)' "ci-out/routes-$stage.txt"; then exit 1; fi
for t in iptables ip6tables; do
  adb shell "$t" -S OUTPUT > "ci-out/$t-$stage.txt"
  grep -q '^\-P OUTPUT DROP' "ci-out/$t-$stage.txt"
  adb shell "$t -C OUTPUT ! -o lo -j DROP"
done
printf 'Isolation confirmed at %s\n' "$stage"
