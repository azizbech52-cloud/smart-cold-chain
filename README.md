# ❄️ Smart Cold Chain – Chaîne du froid intelligente (Sujet 19)

Système IoT de surveillance de la température pendant le transport de produits sensibles
(médicaments 2–8 °C) avec détection automatique des ruptures de la chaîne du froid.

## Architecture (4 couches)
| Couche | Technologie | Dossier |
|---|---|---|
| IoT | Wokwi, ESP32, DS18B20, buzzer, GPS simulé | `iot/` |
| Serveur | Python, FastAPI, règles + prédiction (régression linéaire) | `backend/` |
| Données | Firebase (temps réel) + MongoDB (historique), repli local automatique | `backend/storage.py` |
| Interface | React + Leaflet (HTML/CSS) : carte, courbe, alertes, historique | `frontend/` |
| DevOps | Docker, GitHub Actions, PyTest | `Dockerfile`, `docker-compose.yml`, `tests/` |

## Lancer la démo (Windows, 2 minutes)
1. Installer Python 3.10+ (cocher « Add to PATH »).
2. Double-cliquer `run.bat` (ou : `pip install -r requirements.txt` puis `uvicorn backend.main:app --port 8000`).
3. Ouvrir http://localhost:8000
4. Dans un 2e terminal : `python simulate.py` (ou `python simulate.py --speed 5` pour aller plus vite).

Le simulateur rejoue le scénario : transport normal → panne de froid (risque prédit, hors plage, **RUPTURE + buzzer**)
→ **coupure réseau** (mesures mises en mémoire puis rejouées) → retour à la normale.

## Détection
- Hors plage (< 2 °C ou > 8 °C) → `WARNING` ; hors plage plus de 30 s (`MAX_EXCURSION_SECONDS`) → `CRITICAL` + buzzer.
- Prédiction : pente des dernières mesures → alerte `PREDICTED_BREACH` si la limite sera franchie dans 60 s.
- Validation : capteur déconnecté (-127 °C), valeurs absurdes, GPS invalide → rejet HTTP 422.
- Coupure réseau : l'ESP32 garde l'alerte locale (buzzer) ; l'API accepte le rejeu en lot, même en désordre.

## Tests
`python -m pytest -q` → 20 tests (règles, prédiction, API, validation, coupure réseau, interface servie).

## Wokwi
1. https://wokwi.com → New Project → ESP32.
2. Copier `iot/sketch.ino` et `iot/diagram.json`, ajouter les bibliothèques `OneWire` et `DallasTemperature`.
3. Start → le Serial Monitor affiche température et GPS. Cliquer sur le DS18B20 et monter la température > 8 °C
   → au bout de 30 s le buzzer sonne.
4. Pour envoyer au serveur : `ngrok http 8000`, puis mettre l'URL dans `SERVER_URL` du sketch
   (Wokwi ne voit pas `localhost`). Sans ça, `simulate.py` joue le rôle de l'ESP32.

## MongoDB + Firebase
- MongoDB : `docker compose up --build` (API + MongoDB), ou `MONGO_URI=mongodb://localhost:27017`.
- Firebase : créer une Realtime Database (mode test), puis `FIREBASE_DB_URL=https://xxx-default-rtdb.firebaseio.com`.
- `GET /api/status` indique les bases réellement utilisées. Sans configuration : mémoire + `data/history.jsonl`.

## API
`POST /api/readings` · `POST /api/readings/batch` · `GET /api/latest/{id}` · `GET /api/history/{id}` ·
`GET /api/alerts` · `GET /api/transports` · `GET /api/status` · docs interactives : `/docs`

## Limites connues
Seuils de démonstration (30 s) ; prédiction linéaire simple (non entraînée) ; GPS simulé ; le fond de carte
OpenStreetMap nécessite internet ; Firebase/MongoDB non testés contre de vrais comptes (repli local testé).
