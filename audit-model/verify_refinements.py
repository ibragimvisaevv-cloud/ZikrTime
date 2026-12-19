"""Verify independent recomputation against the prior sensitivity run without altering results."""
import csv, json, sys
from pathlib import Path
from collections import Counter
from compare import NAMES

src, dst, version = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
def read(fp):
    with fp.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)
events, changes = Counter(), Counter()
out = []
for ordinary, refined in zip(read(src / "checks.csv"), read(dst / "refined.csv"), strict=True):
    assert (ordinary["id"],ordinary["date"]) == (refined["id"],refined["date"])
    if not ordinary["max_abs_model"]:
        assert ordinary == refined
        continue
    for field in NAMES:
        a,b = ordinary["model_" + field],refined["model_" + field]
        if a != b:
            events[field] += 1
            out.append((ordinary["id"], ordinary["date"], field, a, b))
    changes[(ordinary["max_abs_model"],refined["max_abs_model"])] += 1
with (dst / "model-changes.csv").open("w",encoding="utf-8-sig",newline="") as stream:
    writer = csv.writer(stream)
    writer.writerow(["id","date","event","standard","refined"])
    writer.writerows(out)
if version == "58":
    prior = [(r["id"],r["date"],r["event"],r["model"],r["refined"]) for r in read(src / "iteration-changes.csv")]
    assert out == prior, (len(out),len(prior))
    expected = json.loads((src / "iterations.json").read_text())["app_vs_refined"]
    current = json.loads((dst / "summary.json").read_text())["daily_max_minutes"]
    assert current == expected, (current,expected)
    print("SENSITIVITY_MATCH",len(prior),len(out),current)
print("REFINED",len(out),events,changes)
