#!/usr/bin/env python3
"""Compare actual six-text UI markers to the Android-verified Swift sweep.

The simulator runs with the phone's clock format. In these tests the logged
moment is UTC, while the schedule date is the civil day of the selected city.
"""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from collections import Counter
import csv, json, re

out = Path("ci-out")
fixture = Path("ios/Tests/CalendarScreenExamples.json")
rows = json.loads(fixture.read_text()) if fixture.exists() else []
for name in ("Calendar.log", "Cities.log"):
    path = out / name
    if not path.exists(): continue
    for line in path.read_text(errors="replace").splitlines():
        if "IOS_CITY_OK|" not in line: continue
        line = line[line.index("IOS_CITY_OK|"):].strip()
        _, uid, place, source, times, stamp = line.split("|")
        rows.append(dict(id=uid, name=place, source=source, times=times, observed_utc=stamp,
                         stage="fresh-"+name.split(".")[0]))
assert rows, "No UI selections"
dates = {datetime.fromisoformat(r["observed_utc"][:19]).date() for r in rows}
schedule, ids = {}, set()
with (out/"ios-sweep.csv").open() as f:
    for r in csv.DictReader(f):
        ids.add(r["city_id"])
        day = datetime.fromisoformat(r["date"]).date()
        if any(abs((day - t).days) < 2 for t in dates):
            schedule[r["city_id"],r["date"]]=r
assert len(ids)==146
assets=Path("ios/CalendarAssets")
names={r["id"]:r["names"]["ru"] for r in json.loads((assets/"cities.json").read_text())["cities"]}
for row in (assets/"cities_ru_regions.tsv").read_text().splitlines():
    if not row or row.startswith("#"): continue
    fields=row.split("\t")
    names.setdefault(fields[0],fields[5])
assert ids==set(names)
zones={u:r["zone"] for (u,_),r in schedule.items()}
def time24(label):
    t = label.lower()
    h, m = map(int,re.search(r"(\d{1,2})[:.](\d{2})",t).groups())
    if "am" in t or "дп" in t: h%=12
    if "pm" in t or "пп" in t: h=h%12+12
    return f"{h:02d}:{m:02d}"
fields=["fajr","sunrise","dhuhr","asr","maghrib","isha"]
header=["id","displayed_name","stage","observed_utc","local_date","zone","displayed_source",*fields,"android_default_times","default_check"]
all_rows,latest=[],{}
for r in sorted(rows,key=lambda a:a["observed_utc"]):
    uid, source, stage = r["id"],r["source"],r["stage"]
    assert r["name"]==names[uid], (uid,r["name"],names[uid])
    utc=datetime.fromisoformat(r["observed_utc"][:19]+"+00:00")
    day=str(utc.astimezone(ZoneInfo(zones[uid])).date())
    event=schedule[uid,day]
    display=[time24(t) for t in r["times"].split(",")]
    expected=[event[k] for k in fields]
    status="match" if display==expected else "review"
    if uid=="london" and "Расчёт" in source and "Cities" not in stage and stage!="coverage":
        status="manual"
    # Only archived bundled rows and calculations on the phone are comparable.
    # Require fresh visits for the two changed cities and network-backed results.
    if stage=="coverage":
        if uid in {"grozny","gudermes"}: status="earlier_edition"
        elif "AlAdhan" in source or uid=="moscow": status="network_archive"
    else:
        assert "AlAdhan" not in source, ("Network data in offline test",uid)
    item=[uid,r["name"],stage,r["observed_utc"],day,zones[uid],source,*display,",".join(expected),status]
    all_rows.append(item)
    if status not in {"manual","earlier_edition","network_archive"}: latest[uid]=item
for name, data in [("events",all_rows),("cities",[latest[k] for k in sorted(latest)])]:
    with (out/("simulator-"+name+".csv")).open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(header)
        writer.writerows(data)
bad=[r for r in all_rows if r[-1]=="review"]
print("UI observations by run:",dict(Counter(r[2] for r in all_rows)))
print("UI local-day default check:",sum(r[-1]=="match" for r in latest.values()),"of",len(ids),
      "missing",sorted(ids-set(latest)),dict(Counter(r[-1] for r in all_rows)))
for r in bad:
    print("UI review:",r)
assert not bad, "Visible prayer times do not match the Android-verified daily table"

assert set(latest)==ids, 'Missing city on the simulator'
