#!/usr/bin/env bash
set -euo pipefail
case "$VERSION" in
  58) expected=fc1c65dec3d69679f89a8a351f3c7ce95bb09407bda861cd1e9c1adcb9b69bc5 ;;
  59) expected=3be320f44c65be0d6c14ff8a3d900366b454d9ba197d6005b2d153e5926c6483 ;;
  *) exit 2;;
esac
apk="signed/ZikrTime-0.8.28-$VERSION.apk"
mkdir -p evidence
bt="$(find "$ANDROID_HOME/build-tools" -mindepth 1 -maxdepth 1 -type d | sort -V | tail -1)"
test -f "$apk"
printf '%s  %s\n' "$expected" "$apk" | tee evidence/apk-sha256.txt | sha256sum --check
"$bt/apksigner" verify --verbose --print-certs "$apk" > evidence/certificate.txt
grep -F 'certificate SHA-256 digest: 7ae126783c9417f9feeb15e05498eec466f97705f8b1831b4393754108502ccf' evidence/certificate.txt
test "$(sed -n 's/^.*certificate SHA-256 digest: //p' evidence/certificate.txt | sort -u)" = '7ae126783c9417f9feeb15e05498eec466f97705f8b1831b4393754108502ccf'
"$bt/aapt" dump badging "$apk" > evidence/badging.txt
grep -F "package: name='com.zikrtime.app' versionCode='$VERSION' versionName='0.8.28'" evidence/badging.txt
if grep -F 'application-debuggable' evidence/badging.txt;then exit 1;fi
"$bt/aapt" dump permissions "$apk" > evidence/permissions.txt
echo "ZT_APK $VERSION $expected"
