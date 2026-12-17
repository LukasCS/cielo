"""Start Cielo on the local Google Cloud emulators and check that it really works.

    python tools/see_it_run.py            # exit code 0 means every check passed
    python tools/see_it_run.py --down     # the same, then stop and remove the containers
    python tools/see_it_run.py --record   # also write site/run.json (the Pages replay)

Needs Docker with Compose. No Google account and no login: the Firestore and Pub/Sub
emulators come from the public Google Cloud CLI image, and the client libraries talk to
them through FIRESTORE_EMULATOR_HOST and PUBSUB_EMULATOR_HOST.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FIRESTORE = "localhost:8780"
PUBSUB = "localhost:8785"
SERVICE = "http://localhost:8781"
PROJECT = "cielo-local"

checks: list[tuple[str, bool, str]] = []
events: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    checks.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""), flush=True)
    return ok


def event(kind: str, text: str) -> None:
    events.append({"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "kind": kind, "text": text})


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=ROOT, text=True, encoding="utf-8", errors="replace",
                          capture_output=True, **kw)


def http(method: str, url: str, headers: dict | None = None, data: bytes | None = None):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except (urllib.error.URLError, ConnectionError, OSError) as e:
        return 0, str(e)


def wait_for(fn, timeout: float, every: float = 1.0):
    end = time.time() + timeout
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(every)
    return None


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--down", action="store_true")
    p.add_argument("--record", action="store_true")
    p.add_argument("--on", default="", help="forecast date; default: last date in the data file")
    p.add_argument("--data", default=str(ROOT / "data" / "weather_sim.csv"))
    a = p.parse_args()
    t_start = time.perf_counter()

    docker = shutil.which("docker")
    if not check("docker found", docker is not None, docker or "install Docker Desktop or Docker Engine"):
        return 1
    compose = [docker, "compose"]
    env = dict(os.environ, SCHEDULE_SECONDS="30", FIRST_AFTER="15")

    build = [docker, "build", "-t", "cielo-service:local"]
    if os.environ.get("PYTHON_IMAGE"):
        build += ["--build-arg", f"BASE={os.environ['PYTHON_IMAGE']}"]
    if os.environ.get("BUILD_CA_FILE"):
        build += ["--secret", f"id=ca,src={os.environ['BUILD_CA_FILE']}"]
    t0 = time.perf_counter()
    r = run(build + ["."], env=dict(env, DOCKER_BUILDKIT="1"))
    if not check("service image builds (the container Cloud Run would run)", r.returncode == 0,
                 f"{time.perf_counter() - t0:.1f} s" if r.returncode == 0 else r.stderr[-800:]):
        return 1

    run(compose + ["down", "-v", "--remove-orphans"], env=env)
    t0 = time.perf_counter()
    r = run(compose + ["up", "-d", "firestore", "pubsub", "cielo"], env=env)
    if not check("emulators and service start", r.returncode == 0, r.stderr[-800:] if r.returncode else ""):
        return 1
    ok_fs = wait_for(lambda: http("GET", f"http://{FIRESTORE}/")[0] == 200, 120)
    ok_ps = wait_for(lambda: http("GET", f"http://{PUBSUB}/")[0] == 200, 120)
    ok_sv = wait_for(lambda: http("GET", f"{SERVICE}/healthz")[0] == 200, 120)
    ready = time.perf_counter() - t0
    check("Firestore emulator answers", bool(ok_fs))
    check("Pub/Sub emulator answers", bool(ok_ps))
    if not check("service answers /healthz", bool(ok_sv), f"all up in {ready:.1f} s"):
        print(run(compose + ["logs", "--tail", "40"], env=env).stdout)
        return finish(a, compose, env, t_start)
    event("start", f"Firestore emulator, Pub/Sub emulator and the service container up in {ready:.1f} s")

    os.environ["FIRESTORE_EMULATOR_HOST"] = FIRESTORE
    os.environ["PUBSUB_EMULATOR_HOST"] = PUBSUB
    os.environ["GOOGLE_CLOUD_PROJECT"] = PROJECT
    from google.cloud import pubsub_v1
    from cielo.store import FirestoreStore
    from cielo.weather import read_csv
    from cielo.sites import SITES

    pub = pubsub_v1.PublisherClient()
    sub = pubsub_v1.SubscriberClient()
    topic = pub.topic_path(PROJECT, "forecast-ready")
    subscription = sub.subscription_path(PROJECT, "forecast-ready-push")
    pub.create_topic(request={"name": topic})
    sub.create_subscription(request={"name": subscription, "topic": topic,
                                     "push_config": {"push_endpoint": "http://cielo:8080/pubsub/push"},
                                     "ack_deadline_seconds": 30})
    check("Pub/Sub topic and push subscription created", True, "forecast-ready -> http://cielo:8080/pubsub/push")
    event("pubsub", "Topic forecast-ready created with a push subscription to the service's /pubsub/push")

    db = FirestoreStore(PROJECT)
    rows = read_csv(a.data)
    on = date.fromisoformat(a.on) if a.on else max(date.fromisoformat(r["date"]) for r in rows)
    keep = {(on - timedelta(days=k)).isoformat() for k in range(3)}
    seeded = 0
    for r in rows:
        if r["date"] in keep:
            db.put("observations", f"{r['site']}_{r['date']}", r)
            seeded += 1
    check("observations written to Firestore", seeded == 3 * len(SITES), f"{seeded} records, last night {on}")
    event("firestore", f"{seeded} night weather records written to Firestore (3 nights x {len(SITES)} sites, last {on})")

    status, _ = http("POST", f"{SERVICE}/tasks/refresh")
    check("refresh without Cloud Scheduler's header is refused", status == 403, f"HTTP {status}")

    run(compose + ["up", "-d", "scheduler"], env=env)
    event("scheduler", "Local scheduler started: POST /tasks/refresh every 30 s with Cloud Scheduler's headers")
    t0 = time.perf_counter()
    first = wait_for(lambda: [x for x in db.all("runs") if x.get("scheduler")], 120)
    if not check("the scheduler ran the refresh by itself", bool(first),
                 f"after {time.perf_counter() - t0:.1f} s" if first else "no run within 120 s"):
        print(run(compose + ["logs", "--tail", "40", "scheduler", "cielo"], env=env).stdout)
        return finish(a, compose, env, t_start)
    run1 = first[0]
    event("refresh", f"Scheduler call 1: {run1['forecasts']} night forecasts written in {run1['ms']} ms (run {run1['run_id']})")
    fcs = db.where("forecasts", "run_id", run1["run_id"])
    good = all(0 <= f["score"] <= 100 and f["dark_hours"] > 0 and 0 <= f["cloud"] <= 100 for f in fcs)
    check("35 forecasts in Firestore (5 sites x 7 nights), all in range", len(fcs) == 35 and good, f"{len(fcs)} documents")

    worth = sorted(f"{f['site']}_{f['night_of']}" for f in fcs if f["score"] >= 50)
    delivered = wait_for(lambda: [d for d in db.all("deliveries") if d["run_id"] == run1["run_id"]], 60)
    check("Pub/Sub pushed forecast-ready to the service", bool(delivered),
          f"{delivered[0]['alerts']} alerts" if delivered else "no push within 60 s")
    if delivered:
        event("push", f"Pub/Sub push delivered forecast-ready; the service wrote {delivered[0]['alerts']} alerts for nights scoring 50 or more")
    alerts = sorted(f"{x['site']}_{x['night_of']}" for x in db.all("alerts") if x["run_id"] == run1["run_id"])
    check("one alert per night scoring 50 or more", alerts == worth and len(alerts) > 0,
          f"{len(alerts)} alerts, {len(worth)} such nights")

    status, body = http("GET", f"{SERVICE}/forecast?site=san-pedro")
    nights = json.loads(body)["nights"] if status == 200 else []
    check("GET /forecast returns 7 nights for San Pedro", len(nights) == 7, f"HTTP {status}")

    second = wait_for(lambda: [x for x in db.all("runs") if x.get("scheduler") and x["run_id"] != run1["run_id"]], 90)
    if check("the scheduler ran a second time", bool(second)):
        run2 = second[0]
        event("refresh", f"Scheduler call 2: {run2['forecasts']} forecasts in {run2['ms']} ms; same documents updated")
        total = len(db.all("forecasts"))
        check("second run updated the same documents (no duplicates)", total == 35, f"{total} forecast documents")
        d2 = wait_for(lambda: [d for d in db.all("deliveries") if d["run_id"] == run2["run_id"]], 60)
        check("second push delivered", bool(d2))

    if a.record:
        record(fcs, db, run1, on)
    return finish(a, compose, env, t_start)


def record(fcs: list[dict], db, run1: dict, on: date) -> None:
    import sklearn
    metrics = json.loads((ROOT / "models" / "metrics.json").read_text(encoding="utf-8"))
    out = {
        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "issued_on": on.isoformat(),
        "weather_data": "simulated (data/weather_sim.csv, seed 7)",
        "run_id": run1["run_id"],
        "events": events,
        "forecasts": sorted(fcs, key=lambda f: (f["site"], f["night_of"])),
        "alerts": sorted(db.all("alerts"), key=lambda x: (x["night_of"], x["site"])),
        "model": {k: metrics[k] for k in ("mae_model", "mae_persistence", "mae_climatology", "n", "data")},
        "checks": [{"name": n, "ok": ok, "detail": d} for n, ok, d in checks],
        "versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__},
    }
    (ROOT / "site" / "run.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote site/run.json")


def finish(a, compose, env, t_start) -> int:
    if a.down:
        run(compose + ["down", "-v", "--remove-orphans"], env=env)
    passed = sum(ok for _, ok, _ in checks)
    print(f"\n{passed} of {len(checks)} checks passed in {time.perf_counter() - t_start:.1f} s")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
