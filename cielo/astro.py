"""Sun and Moon positions and the darkness of one night.

Low-precision formulas from the Astronomical Almanac (sections C and D, "low-precision
formulas for the Sun" and "for the Moon"), as also given in Jean Meeus, Astronomical
Algorithms, 2nd ed. (1998). Accuracy: about 0.01 degree for the Sun and about 0.3 degree
for the Moon between 1950 and 2050, which is enough to say when the sky is dark and how
bright the Moon is. tests/test_astro.py checks the numbers against the ephem library.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

RAD = math.pi / 180.0
J2000 = 2451545.0


def julian_day(t: datetime) -> float:
    """Julian day of an aware datetime."""
    t = t.astimezone(timezone.utc)
    unix = t.timestamp()
    return unix / 86400.0 + 2440587.5


def _norm(deg: float) -> float:
    return deg % 360.0


def sun_ecliptic(jd: float) -> tuple[float, float]:
    """Apparent ecliptic longitude of the Sun and obliquity, degrees."""
    n = jd - J2000
    mean_lon = _norm(280.460 + 0.9856474 * n)
    g = _norm(357.528 + 0.9856003 * n) * RAD
    lam = mean_lon + 1.915 * math.sin(g) + 0.020 * math.sin(2 * g)
    eps = 23.439 - 0.0000004 * n
    return _norm(lam), eps


def moon_ecliptic(jd: float) -> tuple[float, float, float]:
    """Geocentric ecliptic longitude, latitude and horizontal parallax of the Moon, degrees."""
    T = (jd - J2000) / 36525.0
    s = lambda a, b: math.sin((a + b * T) * RAD)  # noqa: E731
    c = lambda a, b: math.cos((a + b * T) * RAD)  # noqa: E731
    lam = (218.32 + 481267.881 * T
           + 6.29 * s(135.0, 477198.87) - 1.27 * s(259.3, -413335.36)
           + 0.66 * s(235.7, 890534.22) + 0.21 * s(269.9, 954397.74)
           - 0.19 * s(357.5, 35999.05) - 0.11 * s(186.5, 966404.03))
    beta = (5.13 * s(93.3, 483202.02) + 0.28 * s(228.2, 960400.89)
            - 0.28 * s(318.3, 6003.15) - 0.17 * s(217.6, -407332.21))
    parallax = (0.9508 + 0.0518 * c(135.0, 477198.87) + 0.0095 * c(259.3, -413335.36)
                + 0.0078 * c(235.7, 890534.22) + 0.0028 * c(269.9, 954397.74))
    return _norm(lam), beta, parallax


def ecliptic_to_equatorial(lam: float, beta: float, eps: float) -> tuple[float, float]:
    """Right ascension and declination, degrees."""
    l, b, e = lam * RAD, beta * RAD, eps * RAD
    ra = math.atan2(math.sin(l) * math.cos(e) - math.tan(b) * math.sin(e), math.cos(l))
    dec = math.asin(math.sin(b) * math.cos(e) + math.cos(b) * math.sin(e) * math.sin(l))
    return _norm(ra / RAD), dec / RAD


def sidereal_deg(jd: float, lon_east: float) -> float:
    """Local mean sidereal time in degrees."""
    n = jd - J2000
    T = n / 36525.0
    gmst = 280.46061837 + 360.98564736629 * n + 0.000387933 * T * T
    return _norm(gmst + lon_east)


def altitude(ra: float, dec: float, jd: float, lat: float, lon: float) -> float:
    ha = (sidereal_deg(jd, lon) - ra) * RAD
    phi, d = lat * RAD, dec * RAD
    return math.asin(math.sin(phi) * math.sin(d) + math.cos(phi) * math.cos(d) * math.cos(ha)) / RAD


def sun_altitude(t: datetime, lat: float, lon: float) -> float:
    jd = julian_day(t)
    lam, eps = sun_ecliptic(jd)
    ra, dec = ecliptic_to_equatorial(lam, 0.0, eps)
    return altitude(ra, dec, jd, lat, lon)


def moon_altitude(t: datetime, lat: float, lon: float) -> float:
    """Topocentric altitude of the Moon's centre (parallax applied, no refraction)."""
    jd = julian_day(t)
    lam, beta, par = moon_ecliptic(jd)
    _, eps = sun_ecliptic(jd)
    ra, dec = ecliptic_to_equatorial(lam, beta, eps)
    h = altitude(ra, dec, jd, lat, lon)
    return h - par * math.cos(h * RAD)


def moon_illumination(t: datetime) -> float:
    """Illuminated fraction of the Moon's disk, 0 to 1."""
    jd = julian_day(t)
    ls, _ = sun_ecliptic(jd)
    lm, bm, _ = moon_ecliptic(jd)
    cos_psi = math.cos(bm * RAD) * math.cos((lm - ls) * RAD)
    psi = math.acos(max(-1.0, min(1.0, cos_psi)))
    phase_angle = math.pi - psi  # good to about 0.5 percent of the disk
    return (1 + math.cos(phase_angle)) / 2


@dataclass(frozen=True)
class Night:
    site: str
    night_of: str           # local date on which the night starts
    dark_hours: float       # Sun more than 18 degrees below the horizon
    moonless_dark_hours: float  # dark and the Moon below the horizon
    moon_illumination: float    # at local midnight, 0 to 1
    dark_start: str | None      # local time HH:MM
    dark_end: str | None


def night(site: str, lat: float, lon: float, night_of: date, tz: str = "America/Santiago",
          step_min: int = 5) -> Night:
    """Darkness of the night that starts on `night_of` (local noon to next local noon)."""
    zone = ZoneInfo(tz)
    # Work in UTC: on the nights the clocks change, local noon to local noon is 23 or 25 hours.
    start = datetime.combine(night_of, time(12, 0), tzinfo=zone).astimezone(timezone.utc)
    end = datetime.combine(night_of + timedelta(days=1), time(12, 0), tzinfo=zone).astimezone(timezone.utc)
    steps = round((end - start).total_seconds() / 60) // step_min
    dark = moonless = 0
    first = last = None
    for i in range(steps):
        t = start + timedelta(minutes=i * step_min + step_min / 2)
        if sun_altitude(t, lat, lon) < -18.0:
            dark += 1
            first = first or t
            last = t
            if moon_altitude(t, lat, lon) < -0.833:
                moonless += 1
    midnight = datetime.combine(night_of + timedelta(days=1), time(0, 0), tzinfo=zone).astimezone(timezone.utc)
    h = step_min / 60.0
    fmt = lambda x: x.astimezone(zone).strftime("%H:%M") if x else None  # noqa: E731
    return Night(site, night_of.isoformat(), round(dark * h, 2), round(moonless * h, 2),
                 round(moon_illumination(midnight), 3),
                 fmt(first - timedelta(minutes=step_min / 2)) if first else None,
                 fmt(last + timedelta(minutes=step_min / 2)) if last else None)
