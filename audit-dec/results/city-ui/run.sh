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
bash "$D/network.sh"
cp ci-out/net-default.txt evidence/
adb shell wm size 540x2450
adb shell wm density 160
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb install -g app/build/outputs/apk/debug/app-debug.apk
adb shell cmd locale set-app-locales com.zikrtime.app --user 0 --locales ru
apk="$(adb shell pm path com.zikrtime.app | tr -d '\r' | head -1 | cut -d: -f2-)"
adb shell sha256sum "$apk" | tee evidence/ondevice.txt
test "$(awk 'NR==1 {print $1}' evidence/ondevice.txt)" = "$(awk 'NR==1 {print $1}' evidence/SHA256SUMS)"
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
