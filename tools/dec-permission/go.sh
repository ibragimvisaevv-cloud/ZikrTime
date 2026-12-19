#!/usr/bin/env bash
set -euo pipefail
mkdir -p ci-out/screens
adb wait-for-device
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
python3 -u tools/dec-permission/check.py
