#!/bin/bash
set -euo pipefail
cd checked
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb install -r app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
adb shell pm grant com.zikrtime.app android.permission.POST_NOTIFICATIONS
adb shell settings put system screen_off_timeout 1800000
adb shell wm size 900x1800
adb shell wm density 345
adb shell getprop ro.build.fingerprint | tee checks/fingerprint
adb shell am wait-for-broadcast-idle || true
adb shell getprop sys.boot_completed
adb logcat -c
adb logcat -v threadtime -s AudioProbe AndroidRuntime ExoPlayerImpl ExoPlayerImplInternal MediaCodec AudioFocus MediaSessionService AudioManager > checks/player.log &
L=$!
adb shell cmd locale set-app-locales com.zikrtime.app --user 0 --locales ru
adb shell am instrument -w -r -e class 'com.zikrtime.app.audio.AudioDeviceTest#controls' com.zikrtime.app.test/androidx.test.runner.AndroidJUnitRunner | tee checks/runner.txt
adb shell am force-stop com.zikrtime.app
adb shell am instrument -w -r -e class 'com.zikrtime.app.audio.AudioDeviceTest#timing' com.zikrtime.app.test/androidx.test.runner.AndroidJUnitRunner | tee checks/timing.txt
adb logcat -d -b events -s am_anr am_crash | tee checks/stability.txt
adb shell dumpsys media_session > checks/media-session.txt
adb shell dumpsys meminfo com.zikrtime.app > checks/memory.txt
adb shell dumpsys audio > checks/focus.txt
adb logcat -d -b crash > checks/crash.txt
adb pull /sdcard/Android/data/com.zikrtime.app/files/proofs checks/ || true
kill $L || true
grep AudioProbe checks/player.log || true
grep 'OK (' checks/runner.txt
grep 'OK (' checks/timing.txt
