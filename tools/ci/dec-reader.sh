#!/usr/bin/env bash
set -euo pipefail
mkdir -p reader-out
#!/usr/bin/env bash
set -euo pipefail
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1
adb root
adb wait-for-device
mkdir -p ci-out checks
adb shell iptables -P OUTPUT DROP
adb shell iptables -A OUTPUT -o lo -j ACCEPT
adb shell ip6tables -P OUTPUT DROP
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

cp ci-out/net-default.txt reader-out/
adb install -g app/build/outputs/apk/debug/app-debug.apk
adb install -g app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk
adb shell settings put secure immersive_mode_confirmations confirmed
adb shell settings put secure show_ime_with_hard_keyboard 0
adb shell wm size 1080x2340
adb shell wm density 400
adb shell svc data disable
adb shell svc wifi disable
adb shell logcat -c
set +e
timeout 540 adb shell am instrument -w -r -e class com.zikrtime.app.DecReaderTest com.zikrtime.app.test/androidx.test.runner.AndroidJUnitRunner | tee reader-out/unit.log
adb exec-out screencap -p > reader-out/stopped.png
adb shell dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'
set -e
adb shell logcat -d -b crash > reader-out/crash.log
adb shell logcat -d -s DecReader:I AndroidRuntime:E | tee reader-out/reader.log
adb pull /sdcard/Android/data/com.zikrtime.app/files/audit reader-out/
cat reader-out/audit/observed.tsv || true
python3 tools/ci/dec-wall-clock.py
grep -q 'INTERACTIVE' reader-out/audit/observed.tsv
grep -q 'GESTURES' reader-out/audit/observed.tsv
grep -q 'EDGE' reader-out/audit/observed.tsv
grep -q 'OK (' reader-out/unit.log
