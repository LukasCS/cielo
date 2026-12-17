"""Turn cloud cover and darkness into one stargazing score per night."""
from __future__ import annotations

from datetime import date

from . import astro
from .sites import SITES

LABELS = [(75, "excellent"), (50, "good"), (25, "fair"), (0, "poor")]


def score(cloud: float, dark_hours: float, moonless_dark_hours: float, illumination: float) -> int:
    """0 to 100. Clear sky counts most; moonlight lowers the dark hours it covers."""
    if dark_hours <= 0:
        return 0
    moonlit = dark_hours - moonless_dark_hours
    sky = (moonless_dark_hours + moonlit * (1.0 - illumination)) / dark_hours
    clear = max(0.0, 1.0 - cloud / 100.0)
    return int(round(100 * clear ** 1.5 * (0.4 + 0.6 * sky)))


def label(value: int) -> str:
    for limit, name in LABELS:
        if value >= limit:
            return name
    return "poor"


def nights(site: str, clouds: list[dict]) -> list[dict]:
    """Combine the model's cloud cover with the computed darkness for each night."""
    s = SITES[site]
    out = []
    for c in clouds:
        n = astro.night(site, s["lat"], s["lon"], date.fromisoformat(c["night_of"]))
        v = score(c["cloud"], n.dark_hours, n.moonless_dark_hours, n.moon_illumination)
        out.append({"site": site, "site_name": s["name"], "night_of": c["night_of"], "lead": c["lead"],
                    "cloud": c["cloud"], "dark_hours": n.dark_hours,
                    "moonless_dark_hours": n.moonless_dark_hours,
                    "moon_illumination": n.moon_illumination, "dark_start": n.dark_start,
                    "dark_end": n.dark_end, "score": v, "label": label(v)})
    return out
