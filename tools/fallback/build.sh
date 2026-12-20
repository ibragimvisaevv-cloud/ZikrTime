#!/usr/bin/env bash
set -euo pipefail
D=tools/fallback
mkdir -p tmp/classes tmp/dex evidence
sed '/ua.clearCache();/d' tools/access/CityProbe.java > tmp/CityProbe.java
cp "$D"/FajrNotice.java tmp/
sdk="$ANDROID_HOME/platforms/android-35/android.jar"
bt="$(find "$ANDROID_HOME/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -1)"
javac -source 8 -target 8 -classpath "$sdk" -d tmp/classes tmp/CityProbe.java tmp/FajrNotice.java
"$bt/d8" --min-api 31 --lib "$sdk" --output tmp/dex tmp/classes/com/zikrtime/cityprobe/*.class
"$bt/aapt2" link -I "$sdk" --manifest "$D/AndroidManifest.xml" -o tmp/probe.apk
zip -j tmp/probe.apk tmp/dex/classes.dex
"$bt/zipalign" -p 4 tmp/probe.apk tmp/aligned.apk
keytool -genkeypair -alias probe -keyalg RSA -keysize 2048 -validity 365 -dname "CN=Isolated CI probe" -keystore tmp/test.jks -storepass android -keypass android
"$bt/apksigner" sign --ks tmp/test.jks --ks-key-alias probe --ks-pass pass:android --key-pass pass:android --out tmp/city.apk tmp/aligned.apk
"$bt/aapt" dump permissions tmp/city.apk > evidence/probe-permissions.txt
if grep -F 'android.permission.INTERNET' evidence/probe-permissions.txt; then exit 1;fi
sha256sum --check app/build/outputs/apk/debug/sha256.txt
cp app/build/outputs/apk/debug/source.txt evidence/source.txt
cat evidence/source.txt
test -s app/build/outputs/apk/debug/app-debug.apk
sha256sum app/build/outputs/apk/debug/app-debug.apk tmp/city.apk | tee evidence/SHA256SUMS
