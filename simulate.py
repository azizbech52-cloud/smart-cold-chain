"""Simulateur de l'ESP32 (DS18B20 + GPS + buzzer) pour tester tout le système sans Wokwi.

Scénario de démonstration (1 mesure toutes les 2 s) :
  mesures 0-14   : transport normal (~5 °C)
  mesures 15-30  : panne de froid, la température monte jusqu'à ~11 °C
  mesures 31-45  : panne réseau -> mesures mises en mémoire puis rejouées en lot
  mesures 46-60  : le froid revient, retour dans la plage
Usage :  python simulate.py                 (temps réel)
         python simulate.py --speed 10      (10x plus vite)
"""
import argparse
import math
import random
import time

import requests

ROUTE = [(48.8566, 2.3522), (47.9, 3.5), (47.3, 4.8), (46.2, 4.8), (45.764, 4.8357)]  # Paris -> Lyon


def position(frac):
    seg = min(len(ROUTE) - 2, int(frac * (len(ROUTE) - 1)))
    f = frac * (len(ROUTE) - 1) - seg
    (a, b), (c, d) = ROUTE[seg], ROUTE[seg + 1]
    return a + (c - a) * f, b + (d - b) * f


def temperature(i):
    noise = random.uniform(-0.15, 0.15)
    if i < 15:
        return 5.0 + 0.4 * math.sin(i / 3) + noise
    if i < 31:
        return 5.0 + (i - 14) * 0.38 + noise           # montée jusqu'à ~11 °C
    if i < 46:
        return 11.0 + noise                             # reste chaud
    return max(4.5, 11.0 - (i - 45) * 0.6) + noise      # le froid revient


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8000")
    p.add_argument("--id", default="TRUCK-01")
    p.add_argument("--interval", type=float, default=2.0, help="secondes entre deux mesures")
    p.add_argument("--speed", type=float, default=1.0, help="accélération de la démo")
    p.add_argument("--count", type=int, default=61)
    p.add_argument("--outage", default="31-45", help="plage de mesures sans réseau, ex 31-45 ou none")
    a = p.parse_args()

    out_lo, out_hi = (-1, -1) if a.outage == "none" else map(int, a.outage.split("-"))
    start = time.time()
    buffer = []
    requests.post(a.url + "/api/reset", timeout=5)

    for i in range(a.count):
        ts = start + i * a.interval                     # temps virtuel cohérent même en --speed
        lat, lon = position(i / max(1, a.count - 1))
        reading = {"transport_id": a.id, "temperature": round(temperature(i), 2),
                   "humidity": round(random.uniform(55, 65), 1), "lat": round(lat, 5),
                   "lon": round(lon, 5), "ts": ts}
        offline = out_lo <= i <= out_hi
        try:
            if offline:
                raise ConnectionError("coupure réseau simulée")
            if buffer:
                r = requests.post(a.url + "/api/readings/batch", json={"readings": buffer}, timeout=5)
                print(f"   >> réseau revenu : {len(buffer)} mesures rejouées ({r.status_code})")
                buffer.clear()
            r = requests.post(a.url + "/api/readings", json=reading, timeout=5).json()
            buzz = "BUZZER ON " if r["buzzer"] else "buzzer off"
            print(f"[{i:02d}] {reading['temperature']:5.2f} °C  {r['status']:<9} {buzz} "
                  f"hors-plage={r['excursion_seconds']}s")
            for al in r["alerts"]:
                print(f"     ! {al['severity'].upper()}: {al['message']}")
        except (ConnectionError, requests.RequestException) as e:
            if offline:
                buffer.append(reading)
                print(f"[{i:02d}] {reading['temperature']:5.2f} °C  (hors-ligne, mis en mémoire: {len(buffer)})")
            else:
                print("Serveur injoignable :", e)
                buffer.append(reading)
        time.sleep(a.interval / a.speed)
    print("Simulation terminée.")


if __name__ == "__main__":
    main()
