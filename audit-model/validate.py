"""Verify key sets, paired ordering, control dates, six cell-level differences."""
import csv, json, sys
from collections import Counter, defaultdict
from zoneinfo import ZoneInfo
from datetime import date, datetime, time, timedelta
from pathlib import Path
from compare import NAMES, wall

src, dst, tag = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
dates = set((date(2026,1,1) + timedelta(days=i)).isoformat() for i in range(730))
dates.update(("2028-02-28","2028-02-29","2028-03-01"))
seen, ids = set(), set()
biro = Counter()
by_city = defaultdict(Counter)
zones = {}
zone_offsets = defaultdict(set)
zone_errors = []
def zone_offset(zone, day):
    t = datetime.combine(date.fromisoformat(day), time(12), ZoneInfo(zone)).utcoffset()
    minutes = round(t.total_seconds()/60)
    if minutes == 0:
        return "Z"
    return ("+" if minutes > 0 else "-") + f"{abs(minutes)//60:02}:{abs(minutes)%60:02}"
maximum, fields, outliers, flags = Counter(), Counter(), [], Counter()
cell_hist, source_count = Counter(), Counter()
with src.open(encoding="utf-8-sig", newline="") as s, dst.open(encoding="utf-8-sig", newline="") as d:
    for row, model in zip(csv.DictReader(s), csv.DictReader(d), strict=True):
        key = (row["id"], row["date"])
        if row["id"] == "birobidzhan":
            biro[(row["method"], row["madhab"], row["zone"], row["source"],row["lat"],row["lon"])] += 1
        assert key == (model["id"], model["date"]) and key not in seen, key
        ids.add(row["id"])
        seen.add(key)
        city = row["id"]
        assert zones.setdefault(city, row["zone"]) == row["zone"]
        z = zone_offset(row["zone"], row["date"])
        zone_offsets[city].add(z)
        st = by_city[city]
        st["rows"] += 1
        if z != row["utc_offset_at_noon"]:
            st["zone_errors"] += 1
            flags["zone_discrepancies"] += 1
            zone_errors.append(dict(id=city, date=key[1], zone=row["zone"], model=z, app=row["utc_offset_at_noon"]))
        if row["source"] != "CALC":
            assert not any(list(model.values())[2:]), key
            source_count["calendar"] += 1
            st["calendar"] += 1
            continue
        source_count["calculated"] += 1
        st["calculated"] += 1
        if row["polar"].strip().lower() in {"true","1"}:
            source_count["polar"] += 1
            st["polar"] += 1
        deltas = {key: (wall(row[key]) - wall(model["model_"+key]) + 720) % 1440 - 720 for key in NAMES}
        worst = max(abs(n) for n in deltas.values())
        assert worst == int(model["max_abs_model"])
        maximum[worst] += 1
        st["exact_days" if worst == 0 else "one_minute_days" if worst == 1 else "above_one_minute_days"] += 1
        st["exact_observations"] += sum(d == 0 for d in deltas.values())
        st["observations"] += len(deltas)
        st["max_abs_minutes"] = max(st["max_abs_minutes"], worst)
        cell_hist.update(deltas.values())
        for k, v in deltas.items():
            if v:
                fields[k] += 1
        if "различается" in model["notes"]:
            flags["polar_or_date"] += 1
            st["polar_or_date_discrepancies"] += 1
        if worst > 1:
            flags["over_1min"] += 1
        if worst > 1 or "различается" in model["notes"]:
            outliers.append(dict(id=key[0], date=key[1], deltas=deltas, notes=model["notes"]))
assert len(ids)==146, len(ids)
assert seen == {(city, dt) for city in ids for dt in dates}
dst.with_name("zone-discrepancies.json").write_text(json.dumps(zone_errors,ensure_ascii=False,indent=2),encoding="utf-8")
with dst.with_name("city-summary.csv").open("w",encoding="utf-8-sig",newline="") as stream:
    writer = csv.writer(stream)
    keys = "rows calendar calculated polar exact_days one_minute_days above_one_minute_days observations exact_observations max_abs_minutes zone_errors polar_or_date_discrepancies".split()
    writer.writerow(["id","zone","utc_offsets",*keys])
    for city, record in sorted(by_city.items()):
        assert record["rows"] == record["calendar"] + record["calculated"] == 733
        assert record["calculated"] == sum(record[k] for k in ("exact_days","one_minute_days","above_one_minute_days"))
        writer.writerow([city, zones[city], " / ".join(sorted(zone_offsets[city])), *[record[x] for x in keys]])
summary = dict(build=tag, zone_count=len(set(zones.values())), cities_with_dst=sum(len(z)>1 for z in zone_offsets.values()), ids=sorted(ids), count=len(ids), rows=len(seen), days_per_city=len(dates),
               categories=source_count, daily_max_minutes=dict(sorted(maximum.items())),
               observed_minus_model_minutes=dict(sorted(cell_hist.items())), fields_with_differences=fields,
               flags=flags)
print("BIROBIDZHAN", biro)
print("VALIDATED",json.dumps({k:v for k,v in summary.items() if k != "ids"}, ensure_ascii=False))
dst.with_name("summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
dst.with_name("outliers.json").write_text(json.dumps(outliers,ensure_ascii=False,indent=2), encoding="utf-8")
