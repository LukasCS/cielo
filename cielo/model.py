"""Night cloud cover forecast, 1 to 7 nights ahead, with scikit-learn.

One HistGradientBoostingRegressor for all sites and lead times: the inputs are the
last three nights at the site, the day of the year, whether the site is on the coast
and the lead time. It is compared with two plain baselines: persistence (tomorrow
looks like tonight) and climatology (the average for that site and month).
"""
from __future__ import annotations

import math
import pickle
from collections import defaultdict
from datetime import date, timedelta

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

from .sites import SITES

LEADS = range(1, 8)
FEATURES = ["cloud_0", "cloud_1", "cloud_2", "humidity_0", "pressure_0",
            "doy_sin", "doy_cos", "coastal", "lead"]


def _index(rows):
    by = defaultdict(dict)
    for r in rows:
        by[r["site"]][r["date"]] = r
    return by


def features(history: list[dict], site: str, on: date, lead: int) -> list[float] | None:
    """Inputs for the forecast made on the evening of `on` for night `on + lead`.

    `history` holds that site's records for `on`, `on - 1` and `on - 2`.
    """
    by = {r["date"]: r for r in history if r["site"] == site}
    days = [by.get((on - timedelta(days=k)).isoformat()) for k in range(3)]
    if any(x is None for x in days):
        return None
    target_doy = (on + timedelta(days=lead)).timetuple().tm_yday
    a = 2 * math.pi * target_doy / 365.25
    return [days[0]["cloud"], days[1]["cloud"], days[2]["cloud"], days[0]["humidity"],
            days[0]["pressure_change"], math.sin(a), math.cos(a),
            1.0 if SITES[site]["coastal"] else 0.0, float(lead)]


def dataset(rows: list[dict], start: date, end: date):
    """Feature matrix and targets for forecasts made between start and end."""
    by = _index(rows)
    X, y, meta = [], [], []
    for site, recs in by.items():
        d = start
        while d <= end:
            hist = [recs[k] for k in ((d - timedelta(days=i)).isoformat() for i in range(3)) if k in recs]
            for lead in LEADS:
                tgt = recs.get((d + timedelta(days=lead)).isoformat())
                f = features(hist, site, d, lead) if tgt else None
                if f:
                    X.append(f)
                    y.append(tgt["cloud"])
                    meta.append((site, d, lead))
            d += timedelta(days=1)
    return np.array(X), np.array(y), meta


def train(rows: list[dict], start: date, end: date, seed: int = 0) -> HistGradientBoostingRegressor:
    X, y, _ = dataset(rows, start, end)
    model = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_leaf_nodes=31,
                                          random_state=seed)
    model.fit(X, y)
    return model


def climatology(rows: list[dict], start: date, end: date) -> dict:
    sums = defaultdict(lambda: [0.0, 0])
    for r in rows:
        d = date.fromisoformat(r["date"])
        if start <= d <= end:
            s = sums[(r["site"], d.month)]
            s[0] += r["cloud"]
            s[1] += 1
    return {k: v[0] / v[1] for k, v in sums.items()}


def evaluate(model, rows: list[dict], train_span: tuple[date, date], test_span: tuple[date, date]) -> dict:
    """Mean absolute error in cloud percentage points: model, persistence, climatology."""
    X, y, meta = dataset(rows, *test_span)
    clim = climatology(rows, *train_span)
    pred = np.clip(model.predict(X), 0, 100)
    persist = X[:, 0]
    climo = np.array([clim[(s, (d + timedelta(days=lead)).month)] for s, d, lead in meta])
    leads = np.array([m[2] for m in meta])
    out = {"n": int(len(y)),
           "mae_model": float(np.mean(np.abs(pred - y))),
           "mae_persistence": float(np.mean(np.abs(persist - y))),
           "mae_climatology": float(np.mean(np.abs(climo - y))),
           "by_lead": {}}
    for lead in LEADS:
        m = leads == lead
        out["by_lead"][lead] = {"model": float(np.mean(np.abs(pred[m] - y[m]))),
                                "persistence": float(np.mean(np.abs(persist[m] - y[m])))}
    return out


def save(model, path: str) -> None:
    with open(path, "wb") as f:
        pickle.dump(model, f)


def load(path: str):
    with open(path, "rb") as f:
        return pickle.load(f)


def predict(model, history: list[dict], site: str, on: date) -> list[dict]:
    """Cloud cover for the next seven nights after `on`."""
    out = []
    for lead in LEADS:
        f = features(history, site, on, lead)
        if f is None:
            raise ValueError(f"need three nights of records for {site} ending {on}")
        cloud = float(np.clip(model.predict(np.array([f]))[0], 0, 100))
        out.append({"night_of": (on + timedelta(days=lead)).isoformat(), "lead": lead,
                    "cloud": round(cloud, 1)})
    return out
