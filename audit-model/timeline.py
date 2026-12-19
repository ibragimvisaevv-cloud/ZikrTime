"""Independent check of UTC ordering, nearby civil dates and DST gaps."""
import csv, json, sys
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from compare import NAMES

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
previous = {}
counts = Counter()
issues = []
def issue(kind, row, detail):
    counts[kind] += 1
    issues.append({"id": row["id"], "date": row["date"], "source": row["source"],
                   "kind":kind, "detail":detail})

with src.open(encoding="utf-8-sig", newline="") as stream:
    for row in csv.DictReader(stream):
        city = row["id"]
        zone = ZoneInfo(row["zone"])
        day = date.fromisoformat(row["date"])
        stamps = []
        for field in NAMES:
            clock = time.fromisoformat(row[field])
            shift = int(row[field + "_shift"])
            local = datetime.combine(day + timedelta(days=shift), clock, zone)
            moment = local.astimezone(timezone.utc)
            if moment.astimezone(zone) != local:
                issue("nonexistent_civil_time", row, [field,local.isoformat()])
            if shift:
                counts["shifted_"+field] += 1
            if stamps and moment <= stamps[-1]:
                issue("daily_order", row, [field,stamps[-1].isoformat(),moment.isoformat()])
            stamps.append(moment)
        counts["days"] += 1
        counts["events"] += len(stamps)
        if city in previous:
            prev_day, last, source = previous[city]
            if day - prev_day == timedelta(days=1):
                counts["overnight_pairs"] += 1
                if last >= stamps[0]:
                    issue("isha_not_before_fajr", row, [prev_day.isoformat(),source,last.isoformat(),stamps[0].isoformat()])
            else:
                assert prev_day == date(2027,12,31) and day == date(2028,2,28), (city,prev_day,day)
                counts["intentional_gaps"] += 1
        previous[city] = (day, stamps[-1], row["source"])
assert counts["days"] == 146 * 733 and counts["events"] == 146 * 733 * 6
assert counts["intentional_gaps"] == 146 and counts["overnight_pairs"] == 146*731
print("TIMELINE",json.dumps(counts,ensure_ascii=False))
for problem in issues[:8]:
    print("ORDER", json.dumps(problem,ensure_ascii=False))
dst.write_text(json.dumps({"coverage":counts,"issues":issues},indent=2,ensure_ascii=False),encoding="utf-8")
