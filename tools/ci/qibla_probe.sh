set -euo pipefail
test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1
# Compile only the disposable probe, run against the exact debug APK used in UI checks.
test -r "$ANDROID_HOME/platforms/android-35/android.jar"
sdk="$ANDROID_HOME/platforms/android-35/android.jar"
d8="$(find "$ANDROID_HOME/build-tools" -type f -name d8 | sort -V | tail -1)"
mkdir -p tmp-check
javac -source 8 -target 8 -classpath "$sdk" -d tmp-check tools/ci/DirectionProbe.java
"$d8" --min-api 26 --lib "$sdk" --output tmp-check/direction-check.jar tmp-check/*.class
adb shell run-as com.zikrtime.app id >/dev/null
apk="$(adb shell pm path com.zikrtime.app | sed -n 's/^package://p' | tr -d '\r' | head -1)"
test -n "$apk"
adb push tmp-check/direction-check.jar /data/local/tmp/direction-check.jar
adb shell chmod 444 /data/local/tmp/direction-check.jar
adb shell "CLASSPATH=/data/local/tmp/direction-check.jar:$apk app_process /system/bin DirectionProbe" | tee ci-out/probe.log
test "$(grep -c ^PROBE ci-out/probe.log)" -eq 3
