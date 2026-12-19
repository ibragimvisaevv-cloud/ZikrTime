#!/usr/bin/env bash
# A private macOS test bundle resolves the shipped resources through Bundle.main.
set -euo pipefail
cd "$(dirname "$0")/../.."
app=build-logic/CalendarCheck.app/Contents
mkdir -p "$app/MacOS" "$app/Resources"
assets=ios/CalendarAssets
cp "$assets"/cities{.json,_ru_regions.tsv} "$app/Resources/"
cp -R "$assets/prayer" "$app/Resources/"
cat > "$app/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>CalendarCheck</string>
<key>CFBundleIdentifier</key><string>com.zikrtime.audit.runtime</string>
<key>CFBundlePackageType</key><string>APPL</string>
</dict></plist>
PLIST
# Export the type used by Store without linking iOS audio or permissions APIs.
sed -n '/^struct AdhanVoice:/,/^}/p' ios/ZikrTime/Core/Adhan.swift > build-logic/AdhanVoice.swift
sed -n '/^enum PrayerMark:/,/^}/p' ios/ZikrTime/UI/PrayerJournalView.swift > build-logic/PrayerMark.swift
swiftc -O -o "$app/MacOS/CalendarCheck" \
  ios/ZikrTime/Core/{PrayerCalculator,Content,CityPrayerProfile,RegionalPrayerSource,RegionalPrayer,PrayerSchedule,Store,Dumrf,L10n}.swift \
  build-logic/AdhanVoice.swift build-logic/PrayerMark.swift ios/Tests/RuntimeCalendarCheck.swift
"$app/MacOS/CalendarCheck" "$(pwd)/ci-out/ios-sweep.csv"
