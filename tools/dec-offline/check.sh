#!/usr/bin/env bash
set -euo pipefail
mkdir -p ci-out/screens
adb wait-for-device
adb root
adb wait-for-device
test "$(adb shell id -u | tr -d '\r')" = 0
adb shell cmd connectivity airplane-mode enable
adb shell svc wifi disable
adb shell svc data disable
adb shell 'for x in /sys/class/net/*; do n=$(basename "$x"); case "$n" in lo|dummy0) continue;; esac; ip link set "$n" down 2>/dev/null || true; done'
for command in iptables ip6tables; do
  adb shell "$command -w -P OUTPUT DROP"
  adb shell "$command -w -I OUTPUT 1 -o lo -j ACCEPT"
  adb shell "$command -w -I OUTPUT 2 -j DROP"
done
verify_isolated() {
  for command in iptables ip6tables; do
    adb shell "$command -w -S OUTPUT" | tr -d '\r' > "ci-out/$command.txt"
    head -n 3 "ci-out/$command.txt"
    grep -qx -- '-P OUTPUT DROP' "ci-out/$command.txt"
    test "$(grep '^-A OUTPUT' "ci-out/$command.txt" | sed -n 1p)" = '-A OUTPUT -o lo -j ACCEPT'
    test "$(grep '^-A OUTPUT' "ci-out/$command.txt" | sed -n 2p)" = '-A OUTPUT -j DROP'
  done
  { adb shell ip -4 route show table all; adb shell ip -6 route show table all; } > ci-out/routes.txt
  if grep '^default' ci-out/routes.txt | grep -v 'dev dummy0'; then echo 'Unexpected route'; exit 1; fi
  adb shell dumpsys connectivity | grep -F 'Active default network: none' | tee ci-out/isolated.txt
}
sleep 4
verify_isolated
adb shell svc power stayon true
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb logcat -c
cleanup() {
  adb logcat -d -s FajrAlarm AlarmService AlarmManager NotificationService AndroidRuntime > ci-out/signal-logs.txt || true
  adb logcat -d -b crash > ci-out/crashes.txt || true
  adb logcat -d -s ZikrWidgets > ci-out/widget-errors.txt || true
  adb shell dumpsys appwidget > ci-out/widget-host.txt || true
  adb shell dumpsys alarm > ci-out/alarms.txt || true
}
trap cleanup EXIT
adb shell wm size 1080x1920
adb shell wm density 420
adb install -r fixtures/current.apk
adb install -r fixtures/widget-ui.apk
adb install -r fixtures/mini.apk
verify_isolated
python3 -u tools/dec-offline/check.py
verify_isolated
