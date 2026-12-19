"""Compare the widget's real App Group data with the Swift timetable export."""
import csv, json, shutil, sys, time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

path = Path(sys.argv[1])
city = sys.argv[2]
names = {"grozny": "Грозный", "gudermes": "Гудермес", "moscow": "Москва"}
deadline = time.monotonic() + 70
data = {}
while time.monotonic() < deadline:
    if path.exists():
        data = json.loads(path.read_text())
        if data.get("city") == names[city]:
            break
    time.sleep(0.5)
print("Widget", city, data.get("city"), data.get("timeZone"), len(data.get("times",[])))
assert data.get("city") == names[city] and data["timeZone"] == "Europe/Moscow" and data["heading"]
shutil.copyfile(path, "ci-out/widget-" + city + ".json")
times = [event["time"] for event in data["times"]]
assert len(times)==320 and times==sorted(times)
epoch = datetime(2001,1,1,tzinfo=timezone.utc)
zone = ZoneInfo(data["timeZone"])
actual = [(epoch+timedelta(seconds=t)).astimezone(zone).strftime("%Y-%m-%d %H:%M") for t in times]
dates = {t[:10] for t in actual}
with open("ci-out/ios-sweep.csv") as f:
    rows = [r for r in csv.DictReader(f) if r["city_id"] == city and r["date"] in dates]
expected = [r["date"]+" "+r[k] for r in rows for k in ("fajr","dhuhr","asr","maghrib","isha")]
for i,(got,want) in enumerate(zip(actual,expected)):
    if got != want:
        print("First mismatch",i,got,want)
        break
assert actual==expected, (len(actual),len(expected),actual[:3],expected[:3])
print(f"{len(times)} ordered widget events exactly match the offline export for {data['city']}")
