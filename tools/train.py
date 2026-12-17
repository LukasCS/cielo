"""Train the cloud model, measure it against two baselines and save it.

    python tools/train.py                              # simulated data (default)
    python tools/train.py --data data/openmeteo.csv    # real Open-Meteo history

Writes models/cloud.pkl and models/metrics.json.
"""
import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cielo import model as m  # noqa: E402
from cielo.weather import read_csv  # noqa: E402

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", default=str(ROOT / "data" / "weather_sim.csv"))
    p.add_argument("--train", default="2016-01-01:2024-12-31")
    p.add_argument("--test", default="2025-01-01:2026-12-07")
    p.add_argument("--out", default=str(ROOT / "models"))
    a = p.parse_args()
    span = lambda s: tuple(date.fromisoformat(x) for x in s.split(":"))  # noqa: E731
    rows = read_csv(a.data)
    t0 = time.perf_counter()
    model = m.train(rows, *span(a.train))
    secs = time.perf_counter() - t0
    res = m.evaluate(model, rows, span(a.train), span(a.test))
    res.update({"data": Path(a.data).name, "train": a.train, "test": a.test,
                "train_seconds": round(secs, 1)})
    Path(a.out).mkdir(exist_ok=True)
    m.save(model, str(Path(a.out) / "cloud.pkl"))
    (Path(a.out) / "metrics.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print(f"data {res['data']}: {res['n']} test forecasts")
    print(f"mean absolute error, cloud % points: model {res['mae_model']:.2f}, "
          f"persistence {res['mae_persistence']:.2f}, climatology {res['mae_climatology']:.2f}")
    print(f"trained in {secs:.1f} s")
