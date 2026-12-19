#!/bin/bash
set -euo pipefail
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb install -r app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
adb shell pm grant com.zikrtime.app android.permission.POST_NOTIFICATIONS
adb shell settings put system screen_off_timeout 1800000
adb shell wm size 900x1800
adb shell wm density 345
adb shell getprop ro.build.fingerprint | tee checks/fingerprint
adb logcat -c
adb logcat -v threadtime -s AudioProbe AndroidRuntime ExoPlayerImpl ExoPlayerImplInternal MediaCodec AudioFocus MediaSessionService AudioManager > checks/player.log &
L=$!
(
  while ! grep -q SIGNAL_HEADSET checks/player.log; do sleep .3; done
  {
    adb emu event send 5:2:1 0:0:0
    sleep 2.5
    adb shell dumpsys audio | grep -iE 'HEADSET|HEADPHONE|WIRED' | head -15
    adb emu event send 5:2:0 0:0:0
    sleep 1
    adb shell dumpsys audio | grep -iE 'HEADSET|HEADPHONE|WIRED' | head -15
  } > checks/wired.txt 2>&1 || true
  while ! grep -q SIGNAL_RING checks/player.log; do sleep .3; done
  {
    adb emu gsm call 5550101
    sleep 2
    adb emu gsm list
    sleep 1
    adb emu gsm cancel 5550101
    sleep 1
    adb emu gsm list
  } > checks/gsm.txt 2>&1 || true
) &
EVENTS=$!
adb shell am instrument -w -r -e class 'com.zikrtime.app.audio.AudioDeviceTest#exercise' com.zikrtime.app.test/androidx.test.runner.AndroidJUnitRunner | tee checks/runner.txt
kill $EVENTS || true
cat checks/wired.txt checks/gsm.txt || true
adb shell am force-stop com.zikrtime.app
adb shell am instrument -w -r -e class 'com.zikrtime.app.audio.AudioDeviceTest#restore' com.zikrtime.app.test/androidx.test.runner.AndroidJUnitRunner | tee checks/restore.txt
adb shell dumpsys media_session > checks/media-session.txt
adb shell dumpsys meminfo com.zikrtime.app > checks/memory.txt
adb shell dumpsys audio > checks/focus.txt
adb logcat -d -b crash > checks/crash.txt
adb pull /sdcard/Android/data/com.zikrtime.app/files/proofs checks/ || true
kill $L || true
grep AudioProbe checks/player.log || true
grep 'OK (' checks/runner.txt
grep 'OK (' checks/restore.txt
