#!/usr/bin/env bash
set -euo pipefail
mkdir -p reader-out
adb wait-for-device
adb install -g app/build/outputs/apk/debug/app-debug.apk
adb install -g app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
adb shell settings put secure immersive_mode_confirmations confirmed
adb shell settings put secure show_ime_with_hard_keyboard 0
adb shell wm size 1080x2340
adb shell wm density 400
adb shell svc data disable
adb shell svc wifi disable
adb shell logcat -c
adb shell logcat -s DecReader:I AndroidRuntime:E > reader-out/record.log &
watchdog=$!
adb shell am instrument -w -r -e class com.zikrtime.app.DecReaderTest com.zikrtime.app.test/androidx.test.runner.AndroidJUnitRunner | tee reader-out/unit.log
kill "$watchdog" || true
adb shell logcat -d -b crash > reader-out/crash.log
adb shell logcat -d -s DecReader:I AndroidRuntime:E | tee reader-out/reader.log
adb pull /sdcard/Android/data/com.zikrtime.app/files/audit reader-out/
cat reader-out/audit/observed.tsv
grep -q 'COMPLETE' reader-out/audit/observed.tsv
grep -q 'OK (' reader-out/unit.log
