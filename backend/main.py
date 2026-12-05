"""API FastAPI – Smart Cold Chain."""
import os
import time
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import config
from .alerts import AlertEngine
from .storage import Storage

app = FastAPI(title="Smart Cold Chain", version="1.0")
engine = AlertEngine()
store = Storage()


class Reading(BaseModel):
    transport_id: str = Field(default="TRUCK-01", min_length=1, max_length=40)
    temperature: float
    humidity: Optional[float] = Field(default=None, ge=0, le=100)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    ts: Optional[float] = None  # epoch (s) ; si absent = heure du serveur

    @field_validator("temperature")
    @classmethod
    def check_temp(cls, v):
        if v == -127.0:
            raise ValueError("capteur DS18B20 déconnecté (-127 °C)")
        if not (config.SENSOR_MIN <= v <= config.SENSOR_MAX):
            raise ValueError("température hors des limites physiques du capteur")
        return v


class Batch(BaseModel):
    readings: List[Reading]


def _ingest(r: Reading) -> dict:
    ts = r.ts if r.ts is not None else time.time()
    result = engine.process(r.transport_id, ts, r.temperature)
    rec = {"transport_id": r.transport_id, "temperature": r.temperature,
           "humidity": r.humidity, "lat": r.lat, "lon": r.lon, "ts": ts,
           "status": result["status"]}
    store.save_reading(rec)
    for a in result["alerts"]:
        store.save_alert(a)
    return result


@app.post("/api/readings")
def post_reading(r: Reading):
    """Reçoit une mesure de l'ESP32. La réponse indique si le buzzer doit sonner."""
    res = _ingest(r)
    return {"ok": True, **res}


@app.post("/api/readings/batch")
def post_batch(b: Batch):
    """Rejeu des mesures mises en mémoire pendant une coupure réseau (ordre chronologique)."""
    items = sorted(b.readings, key=lambda x: x.ts or 0)
    last = None
    for r in items:
        last = _ingest(r)
    return {"ok": True, "count": len(items), "last": last}


@app.get("/api/transports")
def transports():
    out = []
    for t in store.transports():
        out.append(store.get_latest(t))
    return out


@app.get("/api/latest/{transport_id}")
def latest(transport_id: str):
    rec = store.get_latest(transport_id)
    if not rec:
        raise HTTPException(404, "transport inconnu")
    st = engine.states.get(transport_id)
    return {**rec, "limits": {"min": config.TEMP_MIN, "max": config.TEMP_MAX},
            "excursion_seconds": round(rec["ts"] - st.excursion_start, 1)
            if st and st.excursion_start else 0}


@app.get("/api/history/{transport_id}")
def history(transport_id: str, limit: int = Query(200, ge=1, le=5000)):
    return store.get_history(transport_id, limit)


@app.get("/api/alerts")
def alerts(transport_id: Optional[str] = None, limit: int = Query(100, ge=1, le=1000)):
    return store.get_alerts(transport_id, limit)


@app.get("/api/status")
def status():
    return {"ok": True, "limits": {"min": config.TEMP_MIN, "max": config.TEMP_MAX,
                                   "max_excursion_s": config.MAX_EXCURSION_SECONDS},
            "storage": store.info()}


@app.post("/api/reset")
def reset():
    """Vide l'état (utile avant une démo)."""
    engine.reset(); store.clear()
    try:
        os.remove(store._file)
    except OSError:
        pass
    return {"ok": True}


FRONT = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
app.mount("/static", StaticFiles(directory=FRONT), name="static")


@app.get("/")
def index():
    return FileResponse(os.path.join(FRONT, "index.html"))
