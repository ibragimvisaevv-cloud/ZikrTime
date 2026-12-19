#!/bin/bash
set -euo pipefail
mkdir -p evidence
adb root
adb wait-for-device
test "$(adb shell id -u | tr -d '\r')" = 0
adb shell cmd connectivity airplane-mode enable
adb shell svc wifi disable
adb shell svc data disable
adb shell settings put global mobile_data 0
adb shell settings put global wifi_on 0
adb shell settings put global airplane_mode_on 1
adb shell settings put secure show_ime_with_hard_keyboard 0
sleep 3
for intf in $(adb shell ls /sys/class/net | tr -d '\r'); do
  if [[ "$intf" =~ ^[a-zA-Z0-9._-]+$ && "$intf" != lo ]]; then
    adb shell ip link set dev "$intf" down || true
  fi
done
sleep 3
proof() {
  local f=evidence/route-proof-$1.txt
  adb shell dumpsys connectivity > evidence/connectivity-$1.txt
  { adb shell id
    adb shell cmd connectivity airplane-mode
    adb shell ip -br link || adb shell ip link
    for v in -4 -6; do
      printf '\nIP %s\n' "$v"
      adb shell ip "$v" route show table all | tr -d '\r' | tee evidence/routes-$1"$v".txt
    done
    grep -i 'Active default network' evidence/connectivity-$1.txt
  } | tee "$f"
  test "$(adb shell settings get global airplane_mode_on | tr -d '\r')" = 1
  grep -Eiq 'Active default network:[[:space:]]*none' evidence/connectivity-$1.txt
  ! grep -E '^[[:space:]]*(default|0\.0\.0\.0/0|::/0)( |$)' evidence/routes-$1-4.txt evidence/routes-$1-6.txt || return 1
  if adb shell ip link show eth0 2>/dev/null | grep -Eq '<([^>]*,)?UP(,|>)'; then return 1; fi
}
proof preinstall
adb install -t app/build/outputs/apk/debug/app-debug.apk
adb install -t app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
proof prelaunch
adb logcat -c
adb shell am instrument -w -r -e quiz_locale "$QUIZ_LANG" -e class com.zikrtime.audit.QuizUiTest com.zikrtime.app.test/androidx.test.runner.AndroidJUnitRunner | tee evidence/instrument.txt
proof after
adb pull /data/data/com.zikrtime.app/files/quizproof evidence/quizproof || true
adb shell dumpsys meminfo com.zikrtime.app > evidence/memory.txt || true
adb logcat -d -b crash > evidence/crash.log
adb logcat -d -s QuizProof AndroidRuntime TestRunner > evidence/runner.log
grep -F 'OK (' evidence/instrument.txt
test -s evidence/quizproof/items.tsv
