import base64
import json
from datetime import date

import pytest

from cielo import model as m
from cielo.app import create_app
from cielo.store import MemoryPublisher, MemoryStore
from cielo.weather import simulate

HEADERS = {"X-CloudScheduler": "true", "X-CloudScheduler-JobName": "test"}


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setenv("REQUIRE_SCHEDULER_HEADER", "1")
    rows = simulate(date(2025, 1, 1), date(2026, 12, 17), seed=5)
    model = m.train(rows, date(2025, 1, 1), date(2026, 11, 30))
    store, pub = MemoryStore(), MemoryPublisher()
    for r in rows:
        if r["date"] >= "2026-12-15":
            store.put("observations", f"{r['site']}_{r['date']}", r)
    return create_app(store, pub, model).test_client(), store, pub


def test_refresh_needs_the_scheduler_header(setup):
    client, _, pub = setup
    assert client.post("/tasks/refresh").status_code == 403
    assert pub.sent == []


def test_refresh_writes_35_forecasts_and_publishes(setup):
    client, store, pub = setup
    r = client.post("/tasks/refresh", headers=HEADERS)
    assert r.status_code == 200 and r.json["forecasts"] == 35
    assert len(store.all("forecasts")) == 35
    assert pub.sent[0][0]["run_id"] == r.json["run_id"]


def test_push_writes_alerts_for_good_nights(setup):
    client, store, pub = setup
    run_id = client.post("/tasks/refresh", headers=HEADERS).json["run_id"]
    body = {"message": {"data": base64.b64encode(json.dumps({"run_id": run_id}).encode()).decode(),
                        "messageId": "42"}, "subscription": "projects/p/subscriptions/s"}
    assert client.post("/pubsub/push", json=body).status_code == 204
    want = {f"{f['site']}_{f['night_of']}" for f in store.all("forecasts") if f["score"] >= 50}
    got = {f"{a['site']}_{a['night_of']}" for a in store.all("alerts")}
    assert got == want
    assert store.get("deliveries", "42")["alerts"] == len(want)


def test_push_rejects_bad_message(setup):
    client, _, _ = setup
    assert client.post("/pubsub/push", json={"message": {"data": "bm90IGpzb24="}}).status_code == 400


def test_forecast_endpoint(setup):
    client, _, _ = setup
    client.post("/tasks/refresh", headers=HEADERS)
    nights = client.get("/forecast?site=iquique").json["nights"]
    assert [n["night_of"] for n in nights] == [f"2026-12-{d}" for d in range(18, 25)]
    assert client.get("/forecast?site=nowhere").status_code == 404
