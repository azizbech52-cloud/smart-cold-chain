"""Configuration (variables d'environnement, valeurs par défaut pour la démo)."""
import os

# Plage autorisée (médicaments / vaccins : 2 à 8 °C)
TEMP_MIN = float(os.getenv("TEMP_MIN", "2.0"))
TEMP_MAX = float(os.getenv("TEMP_MAX", "8.0"))

# Durée (secondes) hors plage avant déclarer une RUPTURE de chaîne du froid.
# 30 s pour la démo ; en réel : 15 à 30 minutes selon le produit.
MAX_EXCURSION_SECONDS = float(os.getenv("MAX_EXCURSION_SECONDS", "30"))

# Prédiction : horizon (s) et nombre de points utilisés
PREDICTION_HORIZON_S = float(os.getenv("PREDICTION_HORIZON_S", "60"))
PREDICTION_MARGIN = float(os.getenv("PREDICTION_MARGIN", "2.0"))        # °C avant la limite
PREDICTION_MIN_SLOPE = float(os.getenv("PREDICTION_MIN_SLOPE", "0.5"))  # °C/min minimum
PREDICTION_WINDOW = int(os.getenv("PREDICTION_WINDOW", "8"))

# Bornes physiques du DS18B20 (-55 à +125 °C). -127 = capteur déconnecté.
SENSOR_MIN = -55.0
SENSOR_MAX = 125.0

# Bases de données (optionnelles : repli local automatique si absentes)
MONGO_URI = os.getenv("MONGO_URI", "")              # ex: mongodb://localhost:27017
MONGO_DB = os.getenv("MONGO_DB", "coldchain")
FIREBASE_DB_URL = os.getenv("FIREBASE_DB_URL", "")  # ex: https://xxx-default-rtdb.firebaseio.com
FIREBASE_AUTH = os.getenv("FIREBASE_AUTH", "")      # secret / token (optionnel)

DATA_DIR = os.getenv("DATA_DIR", os.path.join(os.path.dirname(os.path.dirname(__file__)), "data"))
