#!/usr/bin/env bash
set -euo pipefail
case "$PROFILE" in allow) exact=allow;; deny|reopen) exact=deny;; *) exit 2;; esac
export PROFILE
mkdir -p evidence
dump_probe_failure() {
    adb logcat -d -b crash | tail -65 || true
    if [ -n "${phase-}" ] && [ -f "evidence/$phase/probe.log" ]; then tail -20 "evidence/$phase/probe.log";fi
}
trap dump_probe_failure ERR
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1 || adb shell getprop ro.boot.qemu | grep -qw 1
package=com.zikrtime.app
apk=app/build/outputs/apk/debug/app-debug.apk
aapt="$(find "$ANDROID_HOME/build-tools" -type f -name aapt | sort -V | tail -1)"
"$aapt" dump permissions "$apk" > evidence/permissions.txt
"$aapt" dump xmltree "$apk" AndroidManifest.xml > evidence/manifest.txt
if grep -F 'android.permission.INTERNET' evidence/{manifest,permissions}.txt; then exit 1;fi
grep -F 'android.permission.RECEIVE_BOOT_COMPLETED' evidence/permissions.txt
grep -E 'action.BOOT_COMPLETED|BootReceiver' evidence/manifest.txt
sha256sum "$apk" | tee evidence/apk-sha256.txt
echo 'APK checked, NO INTERNET permission'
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
root_and_isolate() {
for n in 1 2 3; do
  adb wait-for-device
  adb root || true
  sleep 2
  adb wait-for-device
  if [ "$(adb shell id -u | tr -d '\r')" = 0 ]; then break; fi
done
test "$(adb shell id -u | tr -d '\r')" = 0
  adb shell iptables -P OUTPUT DROP
  adb shell ip6tables -P OUTPUT DROP
  adb shell iptables -A OUTPUT -o lo -j ACCEPT
  adb shell ip6tables -A OUTPUT -o lo -j ACCEPT
  adb shell ip link set eth0 down || true
  adb shell ip link set dummy0 down || true
}
ensure_offline(){
  adb shell cmd connectivity airplane-mode enable
  adb shell svc wifi disable
  adb shell svc data disable
  adb shell ip link set eth0 down || true
  adb shell ip link set dummy0 down || true
  assert_offline
  test "$(adb shell settings get global airplane_mode_on | tr -d '\r')" = 1
}
root_and_isolate
ensure_offline
adb shell settings put secure show_ime_with_hard_keyboard 1
adb shell settings put secure location_mode 0
adb shell wm density 320
adb shell wm size 900x1900
adb shell input keyevent KEYCODE_WAKEUP
adb shell wm dismiss-keyguard
adb install tmp/city.apk
adb install "$apk"
adb shell cmd appops set "$package" SCHEDULE_EXACT_ALARM "$exact"
adb shell cmd appops get "$package" SCHEDULE_EXACT_ALARM | tee evidence/exact-before.txt
grep -i "$exact" evidence/exact-before.txt
adb shell dumpsys package "$package" | grep -E 'version(Code|Name)|android.permission.(INTERNET|RECEIVE_BOOT_COMPLETED|POST_NOTIFICATIONS|USE_EXACT_ALARM)' | tee evidence/package.txt
if grep 'android.permission.INTERNET' evidence/package.txt;then exit 1;fi
adb logcat -c
for phase in enabled; do
  ensure_offline
  adb forward tcp:18187 localabstract:city-audit
  PHASE=$phase python3 -u tools/clock12/configure.py | tee "evidence/$phase-ui.txt"
  ensure_offline
  python3 -u tools/clock12/capture.py "$phase" before | tee "evidence/$phase-before.txt"
  old_boot=$(adb shell cat /proc/sys/kernel/random/boot_id | tr -d '\r')
  old_n=$(adb shell settings get global boot_count | tr -d '\r')
  echo "ZT_REBOOT $phase boot ID $old_boot boot count $old_n"
  adb reboot
  timeout 110 adb wait-for-device
  root_and_isolate
  for i in $(seq 1 150); do
    if [ "$(adb shell getprop sys.boot_completed | tr -d '\r')" = 1 ]; then break; fi
    sleep 1
  done
  test "$(adb shell getprop sys.boot_completed | tr -d '\r')" = 1
  adb shell input keyevent KEYCODE_WAKEUP
  adb shell wm dismiss-keyguard
  ensure_offline
  new_boot=$(adb shell cat /proc/sys/kernel/random/boot_id | tr -d '\r')
  new_n=$(adb shell settings get global boot_count | tr -d '\r')
  echo "ZT_REBOOT $phase boot ID $new_boot boot count $new_n"
  test -n "$new_boot" && test "$old_boot" != "$new_boot" && test "$new_n" -gt "$old_n"
  # No target activity, instrumentation or broadcast is started in this interval.
  adb shell cmd appops get "$package" SCHEDULE_EXACT_ALARM | tee "evidence/$phase-exact-after.txt"
  grep -i "$exact" "evidence/$phase-exact-after.txt"
  python3 -u tools/clock12/capture.py "$phase" after | tee "evidence/$phase-after.txt"
  ensure_offline
  adb logcat -d -b crash >"evidence/$phase-crash.txt"
  if grep -q 'Process: com.zikrtime.app,' "evidence/$phase-crash.txt"; then exit 1;fi
done
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1 || adb shell getprop ro.boot.qemu | grep -qw 1
adb shell settings put global auto_time 0
adb shell settings put global auto_time_zone 0
python3 -u tools/fallback/clock.py | tee evidence/clock.txt
ensure_offline
adb logcat -d -b crash >evidence/final-crash.txt
if grep -q 'Process: com.zikrtime.app,' evidence/final-crash.txt; then exit 1;fi