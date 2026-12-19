#!/usr/bin/env bash
set -euo pipefail
mkdir -p evidence
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1 || adb shell getprop ro.boot.qemu | grep -qw 1
for n in 1 2 3; do
  adb wait-for-device
  adb root || true
  sleep 2
  adb wait-for-device
  if [ "$(adb shell id -u | tr -d '\r')" = 0 ]; then break; fi
done
test "$(adb shell id -u | tr -d '\r')" = 0
adb shell iptables -P OUTPUT DROP
adb shell iptables -A OUTPUT -o lo -j ACCEPT
adb shell ip6tables -P OUTPUT DROP
adb shell ip6tables -A OUTPUT -o lo -j ACCEPT
adb shell cmd connectivity airplane-mode enable
adb shell svc wifi disable
adb shell svc data disable
adb shell ip link set eth0 down || true
adb shell ip link set dummy0 down || true
assert_offline() {
  for i in $(seq 1 24); do
    adb shell dumpsys connectivity | grep -i 'Active default network' | head -1 > evidence/network.txt || true
    adb shell ip route show table all > evidence/routes.txt
    adb shell ip -6 route show table all >> evidence/routes.txt
    if grep -Eiq 'none|null|no default' evidence/network.txt && ! grep '^default' evidence/routes.txt | grep -vE 'dev dummy0|dev lo '; then break; fi
    sleep 1
  done
  cat evidence/network.txt
  if ! grep -Eiq 'none|null|no default' evidence/network.txt || grep '^default' evidence/routes.txt | grep -vE 'dev dummy0|dev lo '; then
    echo 'Active network, aborting'
    grep -E '^default' evidence/routes.txt || true
    exit 1
  fi
  adb shell iptables -S OUTPUT | head -2 | grep -- '-P OUTPUT DROP'
  adb shell ip6tables -S OUTPUT | head -2 | grep -- '-P OUTPUT DROP'
}
assert_offline
adb shell settings put secure show_ime_with_hard_keyboard 1
adb shell settings put secure location_mode 0
adb shell settings put global animator_duration_scale 0.0
adb shell settings put global transition_animation_scale 0.0
adb shell wm density 320
if [ "$PROFILE" = compact ];then
    adb shell wm size 640x1280
    adb shell settings put system font_scale 1.4
    adb shell cmd uimode night yes
else
    adb shell wm size 720x1560
    adb shell settings put system font_scale 1.0
    adb shell cmd uimode night no
fi
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb shell pm list packages | grep -i -e talkback -e marvin -e accessibility > evidence/talkback.txt || true
cat evidence/talkback.txt
adb shell dumpsys package com.google.android.marvin.talkback | grep -i -E 'TalkBackService|versionName=' | head -10 || true
adb shell settings get global animator_duration_scale
adb install app/build/outputs/apk/debug/app-debug.apk
adb install tmp/city.apk
adb forward tcp:18187 localabstract:city-audit
adb logcat -c
adb shell cmd overlay list | grep -e 'display.cutout' -e 'navbar.gestural' > evidence/overlays.txt
cat evidence/overlays.txt
adb shell cmd overlay enable-exclusive --category com.android.internal.display.cutout.emulation.tall
adb shell cmd overlay enable-exclusive --category com.android.internal.systemui.navbar.gestural
adb shell settings put system font_scale 1.4
adb shell settings put system accelerometer_rotation 0
adb shell settings put system user_rotation 0
sleep 1
adb shell dumpsys display | grep -m1 'DisplayCutout' || true
python3 -u tools/rotation/run.py | tee evidence/run.log
assert_offline
adb logcat -d -b crash >evidence/crash.txt
! grep -q 'Process: com.zikrtime.app,' evidence/crash.txt
