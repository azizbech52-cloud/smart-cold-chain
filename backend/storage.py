"""Stockage : Firebase (temps réel) + MongoDB (historique), avec repli local automatique.

- Sans configuration : tout est conservé en mémoire + fichier JSONL local (data/).
- Avec FIREBASE_DB_URL : le dernier état de chaque transport est écrit dans Firebase RTDB (REST).
- Avec MONGO_URI : l'historique des mesures et alertes est écrit dans MongoDB.
Si un service distant tombe, l'API continue de fonctionner (repli local).
"""
import json
import os
import threading
from collections import defaultdict, deque

from . import config


class Storage:
    def __init__(self):
        self.lock = threading.Lock()
        self.latest = {}                                   # temps réel (cache local)
        self.history = defaultdict(lambda: deque(maxlen=5000))
        self.alerts = deque(maxlen=1000)
        self.mongo = None
        self.mongo_error = None
        self.firebase_error = None
        os.makedirs(config.DATA_DIR, exist_ok=True)
        self._file = os.path.join(config.DATA_DIR, "history.jsonl")
        self._init_mongo()
        self._load_local()

    # ---------- init ----------
    def _init_mongo(self):
        if not config.MONGO_URI:
            return
        try:
            from pymongo import MongoClient
            client = MongoClient(config.MONGO_URI, serverSelectionTimeoutMS=1500)
            client.admin.command("ping")
            self.mongo = client[config.MONGO_DB]
        except Exception as e:  # noqa
            self.mongo_error = str(e)[:200]
            self.mongo = None

    def _load_local(self):
        if not os.path.exists(self._file):
            return
        try:
            with open(self._file, encoding="utf-8") as f:
                for line in f:
                    rec = json.loads(line)
                    if rec.get("kind") == "reading":
                        self.history[rec["transport_id"]].append(rec)
                        self.latest[rec["transport_id"]] = rec
                    elif rec.get("kind") == "alert":
                        self.alerts.append(rec)
        except Exception:
            pass

    # ---------- écriture ----------
    def save_reading(self, rec: dict):
        rec = {**rec, "kind": "reading"}
        with self.lock:
            self.history[rec["transport_id"]].append(rec)
            cur = self.latest.get(rec["transport_id"])
            if cur is None or rec["ts"] >= cur["ts"]:
                self.latest[rec["transport_id"]] = rec
            self._append_file(rec)
        self._mongo_insert("readings", rec)
        self._firebase_put(rec)

    def save_alert(self, alert: dict):
        rec = {**alert, "kind": "alert"}
        with self.lock:
            self.alerts.append(rec)
            self._append_file(rec)
        self._mongo_insert("alerts", rec)

    def _append_file(self, rec):
        try:
            with open(self._file, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, default=str) + "\n")
        except Exception:
            pass

    def _mongo_insert(self, coll, rec):
        if self.mongo is None:
            return
        try:
            self.mongo[coll].insert_one(dict(rec))
        except Exception as e:  # noqa
            self.mongo_error = str(e)[:200]

    def _firebase_put(self, rec):
        if not config.FIREBASE_DB_URL:
            return
        try:
            import httpx
            url = f"{config.FIREBASE_DB_URL.rstrip('/')}/transports/{rec['transport_id']}/latest.json"
            params = {"auth": config.FIREBASE_AUTH} if config.FIREBASE_AUTH else None
            r = httpx.put(url, json={k: v for k, v in rec.items() if k != "_id"},
                          params=params, timeout=2.0)
            self.firebase_error = None if r.status_code < 300 else f"HTTP {r.status_code}"
        except Exception as e:  # noqa
            self.firebase_error = str(e)[:200]

    # ---------- lecture ----------
    def get_latest(self, transport_id):
        return self.latest.get(transport_id)

    def get_history(self, transport_id, limit=200):
        with self.lock:
            data = sorted(self.history.get(transport_id, []), key=lambda r: r["ts"])
        return data[-limit:]

    def get_alerts(self, transport_id=None, limit=100):
        with self.lock:
            data = [a for a in self.alerts if transport_id in (None, a["transport_id"])]
        return data[-limit:][::-1]

    def transports(self):
        return sorted(self.latest.keys())

    def info(self):
        return {
            "realtime": "firebase" if config.FIREBASE_DB_URL else "local-memory",
            "history": "mongodb" if self.mongo is not None else "local-file",
            "firebase_error": self.firebase_error,
            "mongo_error": self.mongo_error,
        }

    def clear(self):
        with self.lock:
            self.latest.clear(); self.history.clear(); self.alerts.clear()
