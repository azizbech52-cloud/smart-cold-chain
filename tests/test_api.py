import time


def reading(t, ts=None, **kw):
    d = {"transport_id": "TRUCK-01", "temperature": t, "lat": 48.85, "lon": 2.35}
    if ts is not None:
        d["ts"] = ts
    d.update(kw)
    return d


def test_post_and_latest(client):
    r = client.post("/api/readings", json=reading(5.2))
    assert r.status_code == 200 and r.json()["status"] == "NORMAL"
    assert client.get("/api/latest/TRUCK-01").json()["temperature"] == 5.2


def test_unknown_transport_404(client):
    assert client.get("/api/latest/NOPE").status_code == 404


def test_validation_rejects_disconnected_sensor(client):
    assert client.post("/api/readings", json=reading(-127.0)).status_code == 422


def test_validation_rejects_absurd_values(client):
    assert client.post("/api/readings", json=reading(500)).status_code == 422
    assert client.post("/api/readings", json=reading(5, lat=123)).status_code == 422
    assert client.post("/api/readings", json={"temperature": "abc", "lat": 0, "lon": 0}).status_code == 422


def test_prolonged_excursion_triggers_buzzer_and_alert(client):
    t0 = time.time()
    last = None
    for i in range(25):
        last = client.post("/api/readings", json=reading(10.0, ts=t0 + i * 2)).json()
    assert last["status"] == "CRITICAL" and last["buzzer"] is True
    types = [a["type"] for a in client.get("/api/alerts").json()]
    assert "COLD_CHAIN_BREACH" in types


def test_history_is_stored_in_order(client):
    t0 = time.time()
    for i in range(5):
        client.post("/api/readings", json=reading(5 + i * 0.1, ts=t0 + i))
    h = client.get("/api/history/TRUCK-01").json()
    assert len(h) == 5 and [r["ts"] for r in h] == sorted(r["ts"] for r in h)


def test_network_outage_batch_replay(client):
    """Coupure réseau : l'ESP32 met en mémoire puis rejoue ; la rupture doit quand même être détectée."""
    t0 = time.time()
    client.post("/api/readings", json=reading(5.0, ts=t0))
    buffered = [reading(10.0, ts=t0 + 2 + i * 2) for i in range(20)]   # 40 s hors plage
    r = client.post("/api/readings/batch", json={"readings": buffered[::-1]})  # même en désordre
    assert r.status_code == 200 and r.json()["count"] == 20
    assert r.json()["last"]["status"] == "CRITICAL"
    assert len(client.get("/api/history/TRUCK-01").json()) == 21


def test_status_endpoint_reports_storage(client):
    s = client.get("/api/status").json()
    assert s["storage"]["history"] in ("local-file", "mongodb")
    assert s["limits"]["max"] == 8.0


def test_frontend_served(client):
    r = client.get("/")
    assert r.status_code == 200 and "Smart Cold Chain" in r.text
