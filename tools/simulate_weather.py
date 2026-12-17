"""Write data/weather_sim.csv: simulated night weather, 2016-01-01 to 2026-12-17, seed 7."""
import argparse
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cielo.weather import simulate, write_csv  # noqa: E402

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--start", default="2016-01-01")
    p.add_argument("--end", default="2026-12-17")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--out", default="data/weather_sim.csv")
    a = p.parse_args()
    rows = simulate(date.fromisoformat(a.start), date.fromisoformat(a.end), a.seed)
    write_csv(rows, a.out)
    print(f"wrote {len(rows)} rows to {a.out}")
