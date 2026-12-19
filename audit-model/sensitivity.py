"""Non-gating check of how final minute rounding changes with extra solar iterations."""
import csv, json, sys
from collections import Counter
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo
from compare import NAMES, wall, schedule

src, dst = Path(sys.argv[1]), Path(sys.argv[2])
observed, model, changed, affected_rows, detail = Counter(), Counter(), Counter(), Counter(), Counter()
with src.open(encoding="utf-8-sig", newline="") as s, dst.open(encoding="utf-8-sig", newline="") as d, \
        dst.with_name("iteration-changes.csv").open("w", encoding="utf-8-sig", newline="") as out:
    writer = csv.writer(out)
    writer.writerow(["id","date","zone","event","app","model","refined","model_abs","refined_abs"])
    for row, base in zip(csv.DictReader(s), csv.DictReader(d), strict=True):
        assert (row["id"], row["date"]) == (base["id"], base["date"])
        if row["source"] != "CALC":
            continue
        lat, lon = float(row["lat"]), float(row["lon"])
        values, _, _ = schedule(date.fromisoformat(row["date"]), lat, lon, ZoneInfo(row["zone"]),
                                row["method"], row["madhab"], converge=True)
        first = int(base["max_abs_model"])
        worst, differs = 0, False
        for key, stamp in zip(NAMES, values):
            app, prediction, refined = row[key], base["model_"+key], stamp.strftime("%H:%M")
            diff = abs((wall(app) - wall(refined) + 720) % 1440 - 720)
            worst = max(worst, diff)
            if prediction != refined:
                differs = True
                before = abs((wall(app) - wall(prediction) + 720) % 1440 - 720)
                writer.writerow([row["id"],row["date"],row["zone"],key,app,prediction,refined,before,diff])
                changed[key] += 1
                detail[abs((wall(prediction)-wall(refined)+720)%1440-720)] += 1
        if differs:
            affected_rows[f"{first} → {worst}"] += 1
        observed[first] += 1
        model[worst] += 1
        if row["id"] == "birobidzhan" and row["date"] == "2027-03-27":
            print("CONTROL Birobidzhan Isha", row["isha"],base["model_isha"],values[-1].strftime("%H:%M"),row["lat"],row["lon"])
summary = dict(app_vs_default=observed,app_vs_refined=model,changed_fields=changed,changed_rows=affected_rows,
               difference_minutes=detail)
print("ITERATIONS", json.dumps(summary,ensure_ascii=False))
dst.with_name("iterations.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
