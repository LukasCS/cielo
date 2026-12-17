"""The browser copy of the formulas (site/astro.js) gives the same nights as cielo/astro.py."""
import json
import shutil
import subprocess
from dataclasses import asdict
from datetime import date
from pathlib import Path

import pytest

from cielo import astro

ROOT = Path(__file__).resolve().parents[1]
CASES = [(-22.911, -68.2, "2026-12-17"), (-20.214, -70.152, "2026-06-21"), (-24.627, -70.404, "2027-01-07"),
         (-23.65, -70.4, "2026-09-05"), (-22.456, -68.924, "2026-04-04")]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_matches_python():
    out = subprocess.run([shutil.which("node"), str(ROOT / "tools" / "astro_js_check.mjs"), json.dumps(CASES)],
                         capture_output=True, text=True, encoding="utf-8", check=True)
    js = json.loads(out.stdout)
    for (lat, lon, d), j in zip(CASES, js):
        py = asdict(astro.night("x", lat, lon, date.fromisoformat(d)))
        for k in ("dark_hours", "moonless_dark_hours", "moon_illumination", "dark_start", "dark_end"):
            assert j[k] == py[k], (d, k, j[k], py[k])
