"""Firestore and Pub/Sub access.

The same code talks to the real services on Google Cloud and to the local emulators:
the client libraries switch to an emulator when FIRESTORE_EMULATOR_HOST or
PUBSUB_EMULATOR_HOST is set, and then need no credentials.
"""
from __future__ import annotations

import json
import os


class FirestoreStore:
    def __init__(self, project: str | None = None):
        from google.cloud import firestore
        self.db = firestore.Client(project=project or os.environ.get("GOOGLE_CLOUD_PROJECT", "cielo-local"))

    def put(self, collection: str, doc_id: str, data: dict) -> None:
        self.db.collection(collection).document(doc_id).set(data)

    def get(self, collection: str, doc_id: str) -> dict | None:
        snap = self.db.collection(collection).document(doc_id).get()
        return snap.to_dict() if snap.exists else None

    def where(self, collection: str, field: str, value) -> list[dict]:
        from google.cloud.firestore_v1.base_query import FieldFilter
        q = self.db.collection(collection).where(filter=FieldFilter(field, "==", value))
        return [d.to_dict() for d in q.stream()]

    def all(self, collection: str) -> list[dict]:
        return [d.to_dict() for d in self.db.collection(collection).stream()]


class PubSubPublisher:
    def __init__(self, project: str | None = None, topic: str = "forecast-ready"):
        from google.cloud import pubsub_v1
        self.client = pubsub_v1.PublisherClient()
        self.path = self.client.topic_path(project or os.environ.get("GOOGLE_CLOUD_PROJECT", "cielo-local"), topic)

    def publish(self, payload: dict, **attributes: str) -> str:
        future = self.client.publish(self.path, json.dumps(payload).encode("utf-8"), **attributes)
        return future.result(timeout=30)


class MemoryStore:
    """In-memory stand-in with the same methods, for the unit tests."""

    def __init__(self):
        self.data: dict[str, dict[str, dict]] = {}

    def put(self, collection, doc_id, data):
        self.data.setdefault(collection, {})[doc_id] = dict(data)

    def get(self, collection, doc_id):
        return self.data.get(collection, {}).get(doc_id)

    def where(self, collection, field, value):
        return [d for d in self.data.get(collection, {}).values() if d.get(field) == value]

    def all(self, collection):
        return list(self.data.get(collection, {}).values())


class MemoryPublisher:
    def __init__(self):
        self.sent: list[tuple[dict, dict]] = []

    def publish(self, payload, **attributes):
        self.sent.append((payload, attributes))
        return str(len(self.sent))
