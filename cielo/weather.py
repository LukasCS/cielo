"""Night weather records: a seeded simulator and a reader for Open-Meteo history.

The build machine could not reach Open-Meteo, so the records in data/ come from
`simulate()`, not from observations. `tools/fetch_weather.py` downloads the real
history from Open-Meteo (no key needed) in the same column layout, and
`tools/train.py --data data/openmeteo.csv` retrains on it.

Columns: site, date, cloud (night cloud cover, percent), humidity (percent),
pressure_change (hPa, change over the day).
"""
from __future__ import annotations

import csv
import math
import random
from datetime import date, timedelta

from .sites import SITES

FIELDS = ["site", "date", "cloud", "humidity", "pressure_change"]


def simulate(start: date, end: date, seed: int = 7) -> list[dict]:
    """Daily night weather for every site.

    The simulator has the two patterns that matter for stargazing in the north:
    the coastal low cloud (camanchaca), strongest from May to September near the
    sea, and the summer high-altitude storms (invierno altiplanico) inland from
    December to March. A shared regional state moves slowly (AR(1)), humidity
    rises a day before cloud does, and the pressure change falls before storms.
    """
    rng = random.Random(seed)
    rows: list[dict] = []
    regional = 0.0
    pending = {k: 0.0 for k in SITES}
    d = start
    while d <= end:
        regional = 0.8 * regional + rng.gauss(0, 1)
        doy = d.timetuple().tm_yday
        winter = max(0.0, math.cos(2 * math.pi * (doy - 196) / 365))  # peak mid-July
        summer = max(0.0, math.cos(2 * math.pi * (doy - 30) / 365))   # peak end of January
        for key, s in SITES.items():
            if s["coastal"]:
                base = 15 + 55 * winter
            else:
                base = 4 + 30 * summer ** 2
            push = pending[key]
            cloud = base + 9 * regional + 0.6 * push + rng.gauss(0, 8)
            cloud = min(100.0, max(0.0, cloud))
            nxt = 8 * regional + rng.gauss(0, 10) + (12 * summer if not s["coastal"] else 10 * winter)
            pending[key] = nxt
            humidity = min(100.0, max(2.0, (70 if s["coastal"] else 18) + 0.5 * cloud + 0.9 * nxt + rng.gauss(0, 5)))
            pressure = round(-0.08 * nxt + rng.gauss(0, 0.8), 2)
            rows.append({"site": key, "date": d.isoformat(), "cloud": round(cloud, 1),
                         "humidity": round(humidity, 1), "pressure_change": pressure})
        d += timedelta(days=1)
    return rows


def write_csv(rows: list[dict], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def read_csv(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        out = []
        for r in csv.DictReader(f):
            out.append({"site": r["site"], "date": r["date"], "cloud": float(r["cloud"]),
                        "humidity": float(r["humidity"]), "pressure_change": float(r["pressure_change"])})
        return out
