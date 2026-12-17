"""The Open-Meteo reader on a small hand-made response in Open-Meteo's format."""
from datetime import datetime, timedelta

from fetch_weather import nights_from_hourly


def test_one_night_from_hourly():
    start = datetime(2025, 3, 1, 0, 0)
    times = [(start + timedelta(hours=k)).strftime("%Y-%m-%dT%H:%M") for k in range(72)]
    cloud = [10.0] * 72
    for k in range(24 + 21, 24 + 30):  # 2025-03-02 21:00 to 2025-03-03 05:00
        cloud[k] = 40.0
    hum = [30.0] * 72
    pres = [760.0 + 0.1 * k for k in range(72)]
    out = nights_from_hourly("calama", {"hourly": {"time": times, "cloud_cover": cloud,
                                                   "relative_humidity_2m": hum, "surface_pressure": pres}})
    night = {r["date"]: r for r in out}["2025-03-02"]
    assert night["cloud"] == 40.0
    assert night["humidity"] == 30.0
    assert night["pressure_change"] == 2.4
