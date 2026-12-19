#!/bin/bash
set -euo pipefail
bt="$(find "$ANDROID_HOME/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | grep -E '/[0-9]+\.[0-9]+\.[0-9]+$' | tail -1)"
sdk="$(find "$ANDROID_HOME/platforms" -name android.jar | sort -V | tail -1)"
# Disposable signing credential for the three local test apps. No online identities.
keytool -genkeypair -alias mock -keyalg RSA -keysize 2048 -validity 2 -dname CN=Test -keystore "$RUNNER_TEMP/fixture.jks" -storepass testonly -keypass testonly
for name in blue green control; do
  cat > AndroidManifest.xml <<EOF
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="dev.zikraudit.$name">
  <uses-sdk android:minSdkVersion="26" android:targetSdkVersion="35"/>
  <application android:hasCode="false" android:label="Fixture $name" android:theme="@android:style/Theme.Material.Light">
    <activity android:name="android.app.Activity" android:exported="true">
     <intent-filter>
       <action android:name="android.intent.action.MAIN"/>
       <category android:name="android.intent.category.LAUNCHER"/>
     </intent-filter>
    </activity>
  </application>
</manifest>
EOF
 "$bt/aapt2" link -I "$sdk" --manifest AndroidManifest.xml -o unsigned.apk
 "$bt/apksigner" sign --ks "$RUNNER_TEMP/fixture.jks" --ks-pass pass:testonly --out "$name.apk" unsigned.apk
done
