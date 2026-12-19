#!/bin/bash
set -euo pipefail
export PATH="$ANDROID_HOME/build-tools/35.0.0:$PATH"
JAR="$ANDROID_HOME/platforms/android-35/android.jar"
mkdir -p tmp/classes tmp/dex
cat >tmp/AndroidManifest.xml <<'END'
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="com.zikrtime.audit.taps">
<uses-sdk android:minSdkVersion="26" android:targetSdkVersion="35"/>
<application android:label="Tap QA" android:debuggable="true"/>
<instrumentation android:name=".TapRunner" android:targetPackage="com.zikrtime.audit.taps"/>
</manifest>
END
javac --release 11 -cp "$JAR" -d tmp/classes tools/tasbih/TapRunner.java
d8 --lib "$JAR" --output tmp/dex --min-api 26 tmp/classes/com/zikrtime/audit/taps/*.class
aapt2 link -I "$JAR" -o tmp/taps.apk --manifest tmp/AndroidManifest.xml
(cd tmp/dex && zip -q ../taps.apk classes.dex)
keytool -genkeypair -keystore tmp/test.jks -alias disposable -storepass disposable -keypass disposable -dname "CN=Disposable" -keyalg RSA -validity 1
apksigner sign --ks tmp/test.jks --ks-pass pass:disposable tmp/taps.apk
