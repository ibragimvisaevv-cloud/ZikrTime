"""Sanity checks for the independent model. No application code is imported."""
import csv
import tempfile
import unittest
from datetime import date, timedelta
from math import degrees
from pathlib import Path
from zoneinfo import ZoneInfo
from compare import NAMES, ANGLES, UTC, compare, schedule, solar, wall


class SolarCheck(unittest.TestCase):
    def test_j2000_noon(self):
        declination, equation = solar(0)
        self.assertAlmostEqual(degrees(declination), -23.0325, places=3)
        self.assertAlmostEqual(equation, -3.30, places=2)

    def test_temporal_order(self):
        # Noon and the two limbs are independent of the chosen Asr shadow.
        for method in ANGLES:
            normal, *_ = schedule(date(2026, 12, 19), 43.317, 45.694, ZoneInfo("Europe/Moscow"), method, "STANDARD")
            hanafi, *_ = schedule(date(2026, 12, 19), 43.317, 45.694, ZoneInfo("Europe/Moscow"), method, "HANAFI")
            self.assertTrue(all(b > a for a, b in zip(normal, normal[1:])))
            self.assertTrue(all(a == b for j, (a, b) in enumerate(zip(normal, hanafi)) if j != 3))
            self.assertGreater(hanafi[3], normal[3])
            if method == "MAKKAH":
                self.assertEqual(normal[5] - normal[4], timedelta(minutes=90))

    def test_date_line_and_dst(self):
        day = date(2028, 2, 29)
        local, *_ = schedule(day, 1.87, -157.4, ZoneInfo("Pacific/Kiritimati"), "MWL", "STANDARD")
        self.assertTrue(all(x.date() == day for x in local))
        self.assertEqual(local[0].astimezone(UTC).date(), day - timedelta(days=1))
        for zone, lat, lon, before, after in [
            ("America/New_York", 40.71, -74.00, date(2026, 3, 7), date(2026, 3, 8)),
            ("Europe/London", 51.51, -0.13, date(2026, 3, 28), date(2026, 3, 29)),
            ("Africa/Cairo", 30.04, 31.24, date(2026, 4, 23), date(2026, 4, 24))
        ]:
            noon = [schedule(d, lat, lon, ZoneInfo(zone), "MWL", "STANDARD")[0][2] for d in (before, after)]
            self.assertEqual(noon[1].utcoffset() - noon[0].utcoffset(), timedelta(hours=1))
            self.assertLessEqual(abs((noon[1].astimezone(UTC) - noon[0].astimezone(UTC)).total_seconds()-86400), 60)

    def test_polar_sequence(self):
        for lat, lon, zone in [(68.97, 33.08, "Europe/Moscow"), (67.64, 53.0, "Europe/Moscow"),
                               (66.53, 66.60, "Asia/Yekaterinburg"), (-68.97, 33.08, "UTC")]:
            estimates = 0
            previous = None
            for i in range(730):
                day = date(2026, 1, 1) + timedelta(days=i)
                values, chosen, cross = schedule(day, lat, lon, ZoneInfo(zone), "RUSSIA", "STANDARD")
                estimates += int(chosen != lat or cross)
                self.assertTrue(all(a < b for a,b in zip(values, values[1:])), (day, lat, values))
                if previous is not None:
                    self.assertLess(previous, values[0], (lat, day, previous, values))
                previous = values[-1]
            self.assertGreater(estimates, 0)
            print("POLAR_TEST", lat, lon, zone, estimates)

    def test_csv_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            fields = ["id","date","zone","lat","lon","method","madhab","source","polar",*NAMES]
            data = ["test","2026-03-21","UTC",0,0,"MWL","STANDARD","CALC","false"]
            with (path / "example.csv").open("w", newline="") as fp:
                w = csv.writer(fp)
                w.writerow(fields)
                w.writerow(data + ["00:00"] * 6)
                w.writerow(["test","2026-03-22","UTC",0,0,"MWL","STANDARD","publisher","false"] + ["12:00"]*6)
            stats = compare(path / "example.csv", path / "out.csv")
            self.assertEqual((stats["rows"], stats["computed"], stats["calendar_skipped"], stats["flagged"]), (2,1,1,1))
            with (path / "out.csv").open(encoding="utf-8-sig") as fp:
                calc, pub = list(csv.DictReader(fp))
                self.assertLessEqual(abs(wall(calc["model_dhuhr"]) - 727), 1)
                self.assertFalse(any(list(pub.values())[2:]))


if __name__ == "__main__":
    unittest.main()
