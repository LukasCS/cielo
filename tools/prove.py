"""Re-measure every number the README states and compare.

    python tools/prove.py            # all of it (needs Docker)
    python tools/prove.py --no-docker

Exit code 0 when every measured number matches the README's.
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
results = []


def claim(name, measured, expected, tol=0.0):
    ok = abs(measured - expected) <= tol if isinstance(expected, (int, float)) else measured == expected
    results.append(ok)
    print(f"[{'OK' if ok else 'DIFFERS'}] {name}: measured {measured}, README says {expected}")


def py(*args):
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--no-docker", action="store_true")
    a = p.parse_args()

    r = py("-m", "pytest", "-q")
    m = re.search(r"(\d+) passed", r.stdout)
    claim("tests passed", int(m.group(1)) if m else 0, 25)

    py("tools/simulate_weather.py")
    r = py("tools/train.py")
    met = json.loads((ROOT / "models" / "metrics.json").read_text(encoding="utf-8"))
    claim("held-out forecasts", met["n"], 24710)
    claim("model error (cloud % points)", round(met["mae_model"], 2), 13.95, 0.05)
    claim("persistence error", round(met["mae_persistence"], 2), 16.37, 0.005)
    claim("climatology error", round(met["mae_climatology"], 2), 15.42, 0.005)

    import ephem
    from cielo import astro
    worst_sun = worst_moon = worst_ill = 0.0
    t = datetime(2024, 1, 3, 1, 17, tzinfo=timezone.utc)
    for k in range(2000):
        tt = t + timedelta(hours=k * 13.7)
        o = ephem.Observer()
        o.lat, o.lon, o.elevation, o.pressure = "-22.911", "-68.2", 0, 0
        o.date = ephem.Date(tt.replace(tzinfo=None))
        worst_sun = max(worst_sun, abs(astro.sun_altitude(tt, -22.911, -68.2) - math.degrees(ephem.Sun(o).alt)))
        worst_moon = max(worst_moon, abs(astro.moon_altitude(tt, -22.911, -68.2) - math.degrees(ephem.Moon(o).alt)))
        worst_ill = max(worst_ill, abs(astro.moon_illumination(tt) - ephem.Moon(o).phase / 100))
    claim("largest Sun altitude error vs ephem, degrees (2024-2027)", round(worst_sun, 2), 0.01, 0.01)
    claim("largest Moon altitude error vs ephem, degrees", round(worst_moon, 1), 0.4, 0.05)
    claim("largest Moon lit-fraction error vs ephem", round(worst_ill, 3), 0.002, 0.001)

    if not a.no_docker:
        r = subprocess.run([sys.executable, "tools/see_it_run.py", "--down"], cwd=ROOT, capture_output=True,
                           text=True, encoding="utf-8")
        m = re.search(r"(\d+) of (\d+) checks passed", r.stdout)
        claim("end-to-end checks passed", f"{m.group(1)} of {m.group(2)}" if m else r.stdout[-300:], "17 of 17")
    print(f"\n{sum(results)} of {len(results)} numbers match")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
