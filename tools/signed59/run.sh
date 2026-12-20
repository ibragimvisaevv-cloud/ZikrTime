#!/usr/bin/env bash
set -euo pipefail
export VERSION PROFILE
case "$PROFILE" in allow) exact=allow;; reopen) exact=deny;; *) exit 2;; esac
package=com.zikrtime.app
apk="signed/ZikrTime-0.8.28-$VERSION.apk"
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1 || adb shell getprop ro.boot.qemu | grep -qw 1
kernel="$(adb shell cat /proc/sys/kernel/random/boot_id | tr -d '\r')"
test -n "$kernel"
bash tools/signed59/cert.sh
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
  test "$(adb shell cat /proc/sys/kernel/random/boot_id | tr -d '\r')" = "$kernel"
  for tool in iptables ip6tables; do
    adb shell "$tool" -S OUTPUT | tr -d '\r' > "evidence/$tool.txt"
    test "$(sed -n '2p' "evidence/$tool.txt")" = '-A OUTPUT -o lo -j ACCEPT'
    test "$(sed -n '3p' "evidence/$tool.txt")" = '-A OUTPUT -j DROP'
  done
  printf "ZT_ISOLATED %s %s\n" "$kernel" "$(cat evidence/network.txt)" | tee -a evidence/network-history.txt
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
  for tool in iptables ip6tables;do
    adb shell "$tool" -I OUTPUT 1 -o lo -j ACCEPT
    adb shell "$tool" -I OUTPUT 2 -j DROP
  done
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

# All three checks (firewall, no route, no connected default network) precede either install.
assert_offline
adb install tmp/city.apk
assert_offline
sha256sum --check evidence/apk-sha256.txt
adb install "$apk"
assert_offline
verify_install(){
  path="$(adb shell pm path "$package" | tr -d '\r' | sed -n 's/^package://p')"
  [[ "$path" == /data/app/*/base.apk ]]
  adb shell sha256sum "$path" | tr -d '\r' | tee evidence/on-device.txt
  test "$(cut -d' ' -f1 evidence/on-device.txt)" = "$(cut -d' ' -f1 evidence/apk-sha256.txt)"
}
verify_install
adb shell cmd appops set "$package" SCHEDULE_EXACT_ALARM "$exact"
adb shell cmd appops get "$package" SCHEDULE_EXACT_ALARM | tee evidence/access.txt
grep -i "$exact" evidence/access.txt
adb shell dumpsys package "$package" | grep -E 'version(Code|Name)|android.permission.(INTERNET|RECEIVE_BOOT_COMPLETED|POST_NOTIFICATIONS|USE_EXACT_ALARM)' > evidence/package.txt
grep -F "versionCode=$VERSION" evidence/package.txt
adb logcat -c
adb forward tcp:18187 localabstract:city-audit
PHASE=enabled python3 -u tools/signed59/ui.py | tee evidence/ui.txt
assert_offline
adb shell settings put global auto_time 0
adb shell settings put global auto_time_zone 0
python3 -u tools/signed59/check.py | tee evidence/clock.txt
assert_offline
verify_install
adb logcat -d -b crash >evidence/final-crash.txt
if grep -q 'Process: com.zikrtime.app,' evidence/final-crash.txt; then exit 1;fi
