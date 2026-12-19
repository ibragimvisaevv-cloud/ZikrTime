#!/usr/bin/env python3
"""Independent offline solar check for ZikrTime 58, using only Python 3.9+ and tzdata.

Usage: python3 compare.py daily.csv checks.csv [--refine]
Method: NOAA solar calculator / Meeus, ch. 25. Solar coordinates and equation of
time use one uniform model at all latitudes. Prayer-rule parameters, iteration
budget and the high-latitude policy match the documented app configuration.
CALC rows are checked independently of the observed times. Other rows belong
to calendar publishers and deliberately receive empty model fields.
"""
import csv
import json
import sys
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from math import acos, asin, atan, copysign, cos, degrees, floor, radians, sin, tan
from pathlib import Path
from zoneinfo import ZoneInfo

NAMES = "fajr sunrise dhuhr asr maghrib isha".split()
HEADER = ["id", "date", *["model_" + key for key in NAMES], "max_abs_model", "notes"]
ANGLES = {
    "MOSCOW_CATHEDRAL": (18, 15), "RUSSIA": (16, 15), "MWL": (18, 17),
    "TURKEY": (18, 17), "MAKKAH": (18.5, None), "EGYPT": (19.5, 17.5),
    "KARACHI": (18, 18), "ISNA": (15, 15)
}
SHADOWS = {"STANDARD": 1, "HANAFI": 2}
UTC = timezone.utc
EPOCH = date(2000, 1, 1)
DAY = 1440


def minute(x):
    return floor(x + 0.5)


def solar(day_fraction):
    """Apparent solar declination in radians, equation of time in minutes.
    Input is elapsed UTC days since noon on 2000-01-01. NOAA equations:
    https://gml.noaa.gov/grad/solcalc/calcdetails.html
    """
    t = day_fraction / 36525
    mean_lon = radians((280.46646 + t * (36000.76983 + t * 0.0003032)) % 360)
    anomaly = radians((357.52911 + t * (35999.05029 - t * 0.0001537)) % 360)
    eccentricity = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
    node = radians(125.04 - 1934.136 * t)
    obliquity = radians(23 + 26/60 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 3600
                         + 0.00256 * cos(node))
    center = ((1.914602 - t * (0.004817 + t * 0.000014)) * sin(anomaly)
              + (0.019993 - t * 0.000101) * sin(2 * anomaly)
              + 0.000289 * sin(3 * anomaly))
    apparent_lon = mean_lon + radians(center - 0.00569 - 0.00478 * sin(node))
    declination = asin(sin(obliquity) * sin(apparent_lon))
    y = tan(obliquity / 2) ** 2
    eq = (y * sin(2 * mean_lon) - 2 * eccentricity * sin(anomaly)
          + 4 * eccentricity * y * sin(anomaly) * cos(2 * mean_lon)
          - 0.5 * y**2 * sin(4 * mean_lon)
          - 1.25 * eccentricity**2 * sin(2 * anomaly))
    return declination, 4 * degrees(eq)


def solve(day, lat, lon, settings, high, converge=False):
    """Each event is solved in UTC minutes, from a mean-solar-time seed."""
    dawn, dusk, shadow, offsets = settings
    phi = radians(lat)
    sin_phi, cos_phi = sin(phi), cos(phi)
    noon = 720 - 4 * lon
    days = (day - EPOCH).days - 0.5
    iterations = 15 if converge else (5 if high else 2)

    def event(seed, role, direction, altitude=0):
        trial = noon + (seed - 12) * 60
        for step in range(iterations):
            before = trial
            dec, equation = solar(days + trial / DAY)
            transit = noon - equation
            if direction == 0:
                trial = transit
                if converge and abs(trial - before) < 1e-6:
                    break
                continue
            if role == "asr":
                elevation = atan(1 / (shadow + tan(abs(phi - dec))))
            else:
                elevation = radians(altitude)
            value = (sin(elevation) - sin_phi * sin(dec)) / (cos_phi * cos(dec))
            # At polar boundaries retain the correct half of the day during
            # iteration. Only accept a final crossing if altitude is attainable.
            if abs(value) > 1:
                if step + 1 == iterations:
                    return None
                if high or converge:
                    value = copysign(1, value)
                else:
                    trial = -4 * lon
                    continue
            trial = transit + direction * 4 * degrees(acos(value))
            if converge and abs(trial - before) < 1e-6 and abs(value) < 1:
                break
        return trial

    rise = event(6, "rise", -1, -0.833)
    sunset = event(18, "set", 1, -0.833)
    if rise is None or sunset is None or rise >= sunset:
        return None
    transit = event(12, "transit", 0)
    asr = event(13, "asr", 1)
    if asr is None:
        return None
    night = (rise - sunset) % DAY
    fajr = event(5, "dawn", -1, -dawn)
    if fajr is None or (rise - fajr) % DAY > night * dawn / 60:
        fajr = rise - night * dawn / 60
    if dusk is None:
        isha = sunset + 90
    else:
        isha = event(18, "dusk", 1, -dusk)
        if isha is None or (isha - sunset) % DAY > night * dusk / 60:
            isha = sunset + night * dusk / 60
    values = [v + delta for v, delta in zip((fajr, rise, transit, asr, sunset, isha), offsets)]
    if not all(minute(x) < minute(y) for x, y in zip(values, values[1:])):
        return None
    return tuple(values)


@lru_cache(maxsize=256)
def nearest(day, start, lon, settings, high, converge=False):
    """First admissible latitude on a 0.5 degree mesh toward the equator."""
    lat = start
    while True:
        values = solve(day, lat, lon, settings, high, converge)
        if values is not None:
            return lat, values
        if abs(lat) <= 45:
            raise ValueError(f"No valid crossing on {day} at {start}, {lon}")
        lat -= copysign(0.5, lat)


def schedule(day, lat, lon, zone, method, madhab, converge=False):
    if not (-90 < lat < 90 and -180 <= lon <= 180):
        raise ValueError("Invalid coordinates")
    dawn, dusk = ANGLES[method]
    offsets = (0.5, -5, 5, -0.5, 4, -0.5) if method == "MOSCOW_CATHEDRAL" else (0,) * 6
    settings = (dawn, dusk, SHADOWS[madhab], offsets)
    local_noon = datetime.combine(day, time(12), zone)
    solar_day = (local_noon.astimezone(UTC) + timedelta(seconds=minute(lon * 240))).date()
    high = abs(lat) >= 60
    selected, values = nearest(solar_day, lat, lon, settings, high, converge)
    adjusted_night = False
    if high and values[4] - values[1] > 1080:
        _, tomorrow = nearest(solar_day + timedelta(days=1), lat, lon, settings, high, converge)
        next_fajr = DAY + minute(tomorrow[0])
        while minute(values[-1]) >= next_fajr:
            adjusted_night = True
            if dusk is not None:
                night_start = values[4] - offsets[4]
                night_end = DAY + tomorrow[1] - offsets[1]
                late = night_start + (night_end - night_start) * dusk / 60 + offsets[-1]
                if minute(values[4]) < minute(late) < next_fajr:
                    values = (*values[:5], late)
                    break
            if abs(selected) <= 45:
                raise ValueError("No ordered overnight interval")
            selected, values = nearest(solar_day, selected - copysign(0.5, selected), lon, settings, high, converge)
    anchor = datetime.combine(solar_day, time(), UTC)
    times = [(anchor + timedelta(minutes=minute(v))).astimezone(zone) for v in values]
    return times, selected, adjusted_night


def wall(hhmm):
    parsed = time.fromisoformat(hhmm)
    if parsed.second or parsed.microsecond:
        raise ValueError("Expected times rounded to minutes")
    return parsed.hour * 60 + parsed.minute


def check(row, converge=False):
    city, day = row["id"], date.fromisoformat(row["date"])
    if not city or not row["source"]:
        raise ValueError(f"Missing city or source on {day}")
    if row["source"] != "CALC":
        return [city, day.isoformat()] + [""] * (len(HEADER) - 2)
    lat, lon = float(row["lat"]), float(row["lon"])
    zone = ZoneInfo(row["zone"])
    times, chosen, cross = schedule(day, lat, lon, zone, row["method"], row["madhab"], converge=converge)
    output = [t.strftime("%H:%M") for t in times]
    diff = [(wall(row[k]) - wall(t) + 720) % DAY - 720 for k, t in zip(NAMES, output)]
    worst = max(abs(n) for n in diff)
    notes = []
    if chosen != lat:
        notes.append(f"широта оценки {chosen:.6f}°")
    if cross:
        notes.append("Иша с проверкой следующего Фаджра")
    polar = row["polar"].strip().lower()
    if polar not in {"true", "1", "false", "0"}:
        raise ValueError(f"Unknown polar flag {polar!r}")
    if (polar in {"true", "1"}) != (chosen != lat or cross):
        notes.append("различается полярная оценка")
    for k, t in zip(NAMES, times):
        shift = row.get(k + "_shift")
        if shift not in ("", None) and int(shift) != (t.date() - day).days:
            notes.append(f"различается дата {k}")
    if worst > 1:
        notes.append("проверить разницу свыше 1 мин")
    return [city, day.isoformat(), *output, worst, " | ".join(notes)]


def compare(src, dst, converge=False):
    if src.resolve() == dst.resolve():
        raise ValueError("Input and output must be separate files")
    seen, cities, hist = set(), set(), Counter()
    flagged, polar, checked = 0, 0, 0
    dst.parent.mkdir(exist_ok=True, parents=True)
    tmp = dst.with_name(dst.name + ".part")
    with src.open(encoding="utf-8-sig", newline="") as stream, tmp.open("w", encoding="utf-8-sig", newline="") as target:
        reader = csv.DictReader(stream)
        writer = csv.writer(target)
        writer.writerow(HEADER)
        for row in reader:
            key = row["id"], row["date"]
            if key in seen:
                raise ValueError(f"Duplicate row {key}")
            seen.add(key)
            cities.add(row["id"])
            try:
                line = check(row, converge=converge)
            except Exception as exc:
                raise ValueError(f"{key} line {reader.line_num}: {exc}") from exc
            writer.writerow(line)
            if row["source"] == "CALC":
                checked += 1
                hist[line[-2]] += 1
                polar += int(row["polar"].strip().lower() in {"true", "1"})
                if line[-2] > 1 or "различается" in line[-1]:
                    flagged += 1
                    if flagged <= 40:
                        print("CHECK", *key, row["zone"], [row[k] for k in NAMES], line[2:])
        if not seen:
            raise ValueError("No rows")
    tmp.replace(dst)
    result = dict(cities=len(cities), rows=len(seen), computed=checked, calendar_skipped=len(seen)-checked,
                  polar=polar, max_abs_minute_hist=dict(sorted(hist.items())), flagged=flagged)
    print("NOAA", json.dumps(result, ensure_ascii=False))
    return result


if __name__ == "__main__":
    if len(sys.argv) not in (3, 4) or (len(sys.argv) == 4 and sys.argv[3] != "--refine"):
        raise SystemExit("usage: compare.py daily.csv checks.csv [--refine]")
    compare(Path(sys.argv[1]), Path(sys.argv[2]), converge=len(sys.argv) == 4)
