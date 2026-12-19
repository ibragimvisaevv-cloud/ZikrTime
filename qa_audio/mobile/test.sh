#!/usr/bin/env bash
set -euo pipefail
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1
adb root
adb wait-for-device
mkdir -p ci-out checks
adb shell iptables -P OUTPUT DROP
adb shell iptables -F OUTPUT
adb shell iptables -A OUTPUT -o lo -j ACCEPT
adb shell ip6tables -P OUTPUT DROP
adb shell ip6tables -F OUTPUT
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

adb install -r app/build/outputs/apk/debug/app-debug.apk
adb install -r app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
adb shell pm grant com.zikrtime.app android.permission.POST_NOTIFICATIONS
adb shell settings put system screen_off_timeout 1800000
adb shell settings put secure show_ime_with_hard_keyboard 0
adb shell wm size 900x1800
adb shell wm density 345
adb shell cmd locale set-app-locales com.zikrtime.app --user 0 --locales ru
adb shell getprop ro.build.fingerprint | tee checks/fingerprint
adb shell dumpsys package com.zikrtime.app | grep 'versionCode=\|versionName='
adb shell am wait-for-broadcast-idle || true
adb logcat -c
adb logcat -v threadtime -s AudioProbe AndroidRuntime ExoPlayerImpl ExoPlayerImplInternal MediaCodec AudioFocus MediaSessionService AudioManager > checks/player.log &
L=$!
(
  for attempt in $(seq 1 800); do
    if grep -q 'SIGNAL_HEADSET' checks/player.log; then
      adb shell dumpsys audio > checks/before.txt
      adb emu event send 5:2:1 0:0:0 || true
      sleep 2.5
      adb shell dumpsys audio > checks/inserted.txt
      adb emu event send 5:2:0 0:0:0 || true
      sleep 1
      adb shell dumpsys audio > checks/removed.txt
      for attempt in $(seq 1 70); do
        if grep -q 'SIGNAL_BROADCAST' checks/player.log; then
          adb shell am broadcast -a android.media.AUDIO_BECOMING_NOISY -p com.zikrtime.app --receiver-registered-only | tee checks/broadcast.txt
          break
        fi
        if grep -q 'HEADSET|paused' checks/player.log; then break; fi
        sleep .22
      done
      break
    fi
    sleep .25
  done
) &
EVENTS=$!
trap 'kill "$EVENTS" "$L" 2>/dev/null || true' EXIT
for test in seed controls searchOnly loss timing continuation; do
  adb shell am force-stop com.zikrtime.app
  adb shell am instrument -w -r -e class "com.zikrtime.app.audio.AudioDeviceTest#$test" com.zikrtime.app.test/androidx.test.runner.AndroidJUnitRunner | tee "checks/$test.txt"
  if [[ "$test" == seed ]]; then grep 'OK (' checks/seed.txt; fi
done
adb shell dumpsys media_session > checks/media-session.txt
adb shell dumpsys meminfo com.zikrtime.app > checks/memory.txt
adb shell dumpsys audio > checks/focus.txt
adb logcat -d -b crash > checks/crash.txt
adb pull /sdcard/Android/data/com.zikrtime.app/files/proofs checks/ || true
adb shell dumpsys connectivity | grep -i 'Active default network' | head -1
adb shell iptables -S OUTPUT
adb shell ip6tables -S OUTPUT
grep AudioProbe checks/player.log | tee checks/events.log
python3 qa_audio/mobile/compare.py .
for test in controls searchOnly loss timing continuation; do grep 'OK (' "checks/$test.txt"; done
! grep 'PROBE|.*|FAIL|' checks/player.log
