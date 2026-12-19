#!/usr/bin/env bash
set -euo pipefail
sleep 5
adb wait-for-device
bash tools/verification/asset-network.sh
adb install -r -t apk/app-debug.apk
python3 -u tools/verification/asset-preview.py "$1"
adb shell dumpsys connectivity | grep -i 'Active default network' | head -1 | grep -Eiq 'none|null|no default'
