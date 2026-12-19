#!/usr/bin/env bash
# Export a synthetic evidence subset on the test branch. Raw logs, full PNGs and APKs remain in Actions.
set -euo pipefail
job="$1"
source="$2"
mkdir -p "$RUNNER_TEMP/fixture/$job" "$RUNNER_TEMP/selected/$job"
gh run download "$job" -n "$source" -D "$RUNNER_TEMP/fixture/$job"
in="$RUNNER_TEMP/fixture/$job"
out="$RUNNER_TEMP/selected/$job"
# Scope is allowlisted: no device dumps, preferences, account records, logs, credentials or binaries.
find "$in" -maxdepth 1 -type f \( -name '*checks.json' -o -name '*bound.json' -o -name '*states.json' -o -name 'adjustment.json' -o -name 'independent-instances.json' -o -name 'boundary-state.json' -o -name 'completed.txt' -o -name 'events-completed.txt' \) -exec cp {} "$out/" \;
for f in "$in"/pin-*.xml "$in"/failed-*.xml; do
  [ -s "$f" ] || continue
  grep -Eo '(resource-id|content-desc|text|package)="[^"]+"' "$f" | grep -v '=""' | sort -u >"$out/$(basename "$f").labels.txt" || true
done
grep -hE '(ZikrWidgets|FATAL EXCEPTION|Exception: |E AndroidRuntime:)' "$in"/{crashes,widget-errors}.txt | head -80 > "$out/problems.txt" || true
if [ -s "$in/prayer-boundary.mp4" ]; then
  # The Android screenrecord command records this synthetic launcher surface without audio.
  cp "$in/prayer-boundary.mp4" "$out/"
fi
if [ -s "$in/source-states.json" ]; then cp "$in/source-states.json" "$out/"; fi
if [ "$job" = 50543962486 ]; then
  mkdir -p "$in/screens"
  find "$in" -type f -name '*.png' -not -path "$in/screens/*" -exec cp {} "$in/screens/" \;
fi
if [ "$job" = 50546180257 ]; then
  for f in "$in"/friday-*-disabled.txt; do
    [ -s "$f" ] || continue
    awk '/^  [A-Z][A-Za-z ]+[: ]/ || /FridayReceiver/ || /RTC_WAKEUP #[0-9]+: Alarm/ {print NR " " substr($0,1,190)}' "$f" > "$out/$(basename "$f").sections"
  done
  { head -n 3 "$in/iptables.txt"; head -n 3 "$in/ip6tables.txt"; cat "$in/isolated.txt"; grep '^default' "$in/routes.txt" || true; } > "$out/isolation.txt"
fi
if [ "$job" = 50540251469 ]; then
  for f in "$in"/notification-friday*.txt; do
    [ -s "$f" ] || continue
    grep 'NotificationRecord(' "$f" | grep 'pkg=com.zikrtime.app ' | cut -c1-240 > "$out/$(basename "$f").summary" || true
  done
fi
if [ -d "$in/screens" ]; then
  mkdir -p "$out/screens"
  for image in "$in"/screens/*.png; do
    [ -s "$image" ] || continue
    base="$(basename "$image" .png)"
    if [ "$job" = 50540251417 ]; then
      case "$base" in
        round-*|shared-counter-*|failed-round-*|grid-*|before-prayer-boundary|after-prayer-boundary|after-midnight|widgets-after-reboot|upgraded-widgets|wide-next-day|square-next-day|today-next-day) ;;
        *) continue ;;
      esac
    fi
    case "$base" in
      *-after-confirm|*-default|pin-*|resize-ui-*|resize-handles-*|resize-drag-*|font-200-*|small-phone-*|long-city-*|wallpaper-*|small-*|large-*|mixed-themes-*|system-theme-*|wall-*|drag-*|handle-*|grid-*|tap-*|remove-drag-*) sz=420 ;;
      *) sz=760 ;;
    esac
    convert "$image" -resize "$sz"x -strip -quality 87 "$out/screens/$base.jpg" || true
  done
fi
root="audit-artifacts/$job"
mkdir -p "$root"
(cd "$out" && zip -q -r "$RUNNER_TEMP/$job.zip" .)
base64 -w 0 "$RUNNER_TEMP/$job.zip" | split -b 350000 -d -a 3 - "$root/chunk."
printf '%s %d\n' "$(sha256sum "$RUNNER_TEMP/$job.zip" | cut -d' ' -f1)" "$(ls "$root"/chunk.* | wc -l)" | tee "$root/index.txt"
git add -f "$root"
