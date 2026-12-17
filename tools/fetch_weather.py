"""Download real night weather for the five sites from Open-Meteo's historical API.

    python tools/fetch_weather.py --start 2016-01-01 --end 2026-12-16 --out data/openmeteo.csv
    python tools/train.py --data data/openmeteo.csv

Open-Meteo needs no key and no account (free for non-commercial use, data under
CC BY 4.0, https://open-meteo.com/en/terms). The output has the same columns as the
simulated file:
  cloud            mean cloud cover from 21:00 to 05:00 local time, percent
  humidity         mean relative humidity at 2 m over the same hours, percent
  pressure_change  surface pressure at 05:00 after the night minus 24 hours earlier, hPa
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cielo.sites import SITES  # noqa: E402
from cielo.weather import FIELDS  # noqa: E402

API = "https://archive-api.open-meteo.com/v1/archive"


def nights_from_hourly(site: str, payload: dict) -> list[dict]:
    """Turn one Open-Meteo hourly response into one record per night."""
    h = payload["hourly"]
    at = {datetime.fromisoformat(t): i for i, t in enumerate(h["time"])}
    by_night = defaultdict(list)
    for t, i in at.items():
        if t.hour >= 21:
            by_night[t.date()].append(i)
        elif t.hour <= 5:
            by_night[t.date() - timedelta(days=1)].append(i)
    out = []
    for night_of in sorted(by_night):
        idx = by_night[night_of]
        clouds = [h["cloud_cover"][i] for i in idx if h["cloud_cover"][i] is not None]
        hums = [h["relative_humidity_2m"][i] for i in idx if h["relative_humidity_2m"][i] is not None]
        end = datetime.combine(night_of + timedelta(days=1), datetime.min.time()).replace(hour=5)
        p1, p0 = at.get(end), at.get(end - timedelta(days=1))
        if len(idx) < 9 or len(clouds) < 9 or not hums or p1 is None or p0 is None:
            continue
        sp = h["surface_pressure"]
        if sp[p1] is None or sp[p0] is None:
            continue
        out.append({"site": site, "date": night_of.isoformat(),
                    "cloud": round(sum(clouds) / len(clouds), 1),
                    "humidity": round(sum(hums) / len(hums), 1),
                    "pressure_change": round(sp[p1] - sp[p0], 2)})
    return out


def fetch(site: str, start: date, end: date) -> dict:
    s = SITES[site]
    q = urllib.parse.urlencode({
        "latitude": s["lat"], "longitude": s["lon"], "start_date": start.isoformat(),
        "end_date": (end + timedelta(days=1)).isoformat(),
        "hourly": "cloud_cover,relative_humidity_2m,surface_pressure", "timezone": "America/Santiago"})
    with urllib.request.urlopen(f"{API}?{q}", timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--start", default="2016-01-01")
    p.add_argument("--end", default=(date.today() - timedelta(days=6)).isoformat())
    p.add_argument("--out", default="data/openmeteo.csv")
    a = p.parse_args()
    rows = []
    for site in SITES:
        rows += nights_from_hourly(site, fetch(site, date.fromisoformat(a.start), date.fromisoformat(a.end)))
        print(f"{site}: {sum(r['site'] == site for r in rows)} nights", flush=True)
        time.sleep(1)
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} rows to {a.out}")
