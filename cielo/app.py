"""Cielo web service, ready for Cloud Run (listens on $PORT).

POST /tasks/refresh   called by Cloud Scheduler: forecasts the next 7 nights for every
                      site, writes them to Firestore and publishes "forecast-ready".
POST /pubsub/push     Pub/Sub push endpoint: writes an alert for each night that scores
                      ALERT_MIN_SCORE or more (default 50, "good" or better).
GET  /forecast        ?site=san-pedro  the stored forecast for one site.
GET  /alerts          the stored alerts.
GET  /healthz
"""
from __future__ import annotations

import base64
import json
import os
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from flask import Flask, abort, jsonify, request

from . import forecast as fc
from . import model as cloud_model
from .sites import SITES

ROOT = Path(__file__).resolve().parents[1]


def create_app(store=None, publisher=None, model=None) -> Flask:
    app = Flask(__name__)
    state = {"store": store, "publisher": publisher, "model": model}

    def st():
        if state["store"] is None:
            from .store import FirestoreStore
            state["store"] = FirestoreStore()
        return state["store"]

    def pub():
        if state["publisher"] is None:
            from .store import PubSubPublisher
            state["publisher"] = PubSubPublisher(topic=os.environ.get("FORECAST_TOPIC", "forecast-ready"))
        return state["publisher"]

    def mdl():
        if state["model"] is None:
            state["model"] = cloud_model.load(os.environ.get("MODEL_PATH", str(ROOT / "models" / "cloud.pkl")))
        return state["model"]

    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    @app.post("/tasks/refresh")
    def refresh():
        # On Cloud Run the job sends an OIDC token and Cloud Run's IAM rejects other callers
        # before this code runs. The local copy checks the header Cloud Scheduler adds.
        if os.environ.get("REQUIRE_SCHEDULER_HEADER") == "1" and request.headers.get("X-CloudScheduler") != "true":
            abort(403)
        t0 = time.perf_counter()
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:6]
        written = 0
        for site in SITES:
            history = st().where("observations", "site", site)
            if not history:
                continue
            on = max(date.fromisoformat(h["date"]) for h in history)
            recent = [h for h in history if date.fromisoformat(h["date"]) > on - timedelta(days=3)]
            nights = fc.nights(site, cloud_model.predict(mdl(), recent, site, on))
            for n in nights:
                n.update({"issued_on": on.isoformat(), "run_id": run_id})
                st().put("forecasts", f"{site}_{n['night_of']}", n)
                written += 1
        ms = round((time.perf_counter() - t0) * 1000, 1)
        run = {"run_id": run_id, "at": datetime.now(timezone.utc).isoformat(), "forecasts": written,
               "ms": ms, "scheduler": request.headers.get("X-CloudScheduler") == "true",
               "job": request.headers.get("X-CloudScheduler-JobName", "")}
        st().put("runs", run_id, run)
        message_id = pub().publish({"run_id": run_id, "forecasts": written}, run_id=run_id)
        run["message_id"] = message_id
        return jsonify(run)

    @app.post("/pubsub/push")
    def push():
        envelope = request.get_json(silent=True) or {}
        msg = envelope.get("message") or {}
        try:
            payload = json.loads(base64.b64decode(msg.get("data", "")).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            abort(400)
        run_id = payload.get("run_id")
        if not run_id:
            abort(400)
        alerts = 0
        for n in st().where("forecasts", "run_id", run_id):
            if n["score"] >= int(os.environ.get("ALERT_MIN_SCORE", "50")):
                st().put("alerts", f"{n['site']}_{n['night_of']}",
                         {"site": n["site"], "site_name": n["site_name"], "night_of": n["night_of"],
                          "score": n["score"], "label": n["label"], "run_id": run_id, "message_id": msg.get("messageId", ""),
                          "received_at": datetime.now(timezone.utc).isoformat()})
                alerts += 1
        st().put("deliveries", msg.get("messageId") or run_id,
                 {"run_id": run_id, "alerts": alerts, "subscription": envelope.get("subscription", ""),
                  "received_at": datetime.now(timezone.utc).isoformat()})
        return ("", 204)

    @app.get("/forecast")
    def get_forecast():
        site = request.args.get("site", "")
        if site not in SITES:
            abort(404)
        rows = sorted(st().where("forecasts", "site", site), key=lambda r: r["night_of"])
        if rows:
            latest = max(r["run_id"] for r in rows)
            rows = [r for r in rows if r["run_id"] == latest]
        return jsonify({"site": site, "nights": rows})

    @app.get("/alerts")
    def get_alerts():
        return jsonify(sorted(st().all("alerts"), key=lambda r: (r["night_of"], r["site"])))

    return app


app = create_app()
