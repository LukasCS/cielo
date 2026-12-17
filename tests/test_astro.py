"""The low-precision formulas against the ephem library (a full ephemeris)."""
import math
from datetime import date, datetime, timedelta, timezone

import ephem
import pytest

from cielo import astro

PLACES = [(-20.214, -70.152), (-22.911, -68.2), (-24.627, -70.404)]


def _obs(lat, lon, t):
    o = ephem.Observer()
    o.lat, o.lon, o.elevation, o.pressure = str(lat), str(lon), 0, 0
    o.date = ephem.Date(t.astimezone(timezone.utc).replace(tzinfo=None))
    return o


def times():
    t = datetime(2024, 1, 3, 1, 17, tzinfo=timezone.utc)
    for k in range(120):
        yield t + timedelta(hours=k * 61.3)


@pytest.mark.parametrize("lat,lon", PLACES)
def test_sun_altitude_within_0_05_degree(lat, lon):
    worst = max(abs(astro.sun_altitude(t, lat, lon) - math.degrees(ephem.Sun(_obs(lat, lon, t)).alt))
                for t in times())
    assert worst < 0.05


@pytest.mark.parametrize("lat,lon", PLACES)
def test_moon_altitude_within_0_5_degree(lat, lon):
    worst = max(abs(astro.moon_altitude(t, lat, lon) - math.degrees(ephem.Moon(_obs(lat, lon, t)).alt))
                for t in times())
    assert worst < 0.5


def test_moon_illumination_within_one_percent():
    worst = max(abs(astro.moon_illumination(t) - ephem.Moon(_obs(0, 0, t)).phase / 100) for t in times())
    assert worst < 0.01


def test_dark_hours_match_ephem_twilight():
    lat, lon = -22.911, -68.2
    # 2026-04-04 and 2026-09-05 are the nights the clocks change in Chile.
    for d in (date(2026, 6, 21), date(2026, 12, 17), date(2027, 3, 20), date(2026, 4, 4), date(2026, 9, 5)):
        n = astro.night("x", lat, lon, d, step_min=2)
        o = _obs(lat, lon, datetime(d.year, d.month, d.day, 16, 0, tzinfo=timezone.utc))
        o.horizon = "-18"
        start = o.next_setting(ephem.Sun(), use_center=True).datetime()
        end = o.next_rising(ephem.Sun(), use_center=True).datetime()
        hours = (end - start).total_seconds() / 3600
        assert abs(n.dark_hours - hours) < 0.1


def test_winter_nights_are_longer_than_summer_nights():
    w = astro.night("x", -22.9, -68.2, date(2026, 6, 21))
    s = astro.night("x", -22.9, -68.2, date(2026, 12, 21))
    assert w.dark_hours > s.dark_hours + 2
