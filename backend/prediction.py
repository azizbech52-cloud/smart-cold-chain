"""Prédiction du risque de rupture : régression linéaire sur les dernières mesures."""
from . import config


def linear_fit(points):
    """Moindres carrés (pente en °C/s, ordonnée). points = [(t, temp)]"""
    n = len(points)
    if n < 2:
        return 0.0, points[0][1] if points else 0.0
    t0 = points[0][0]
    xs = [p[0] - t0 for p in points]
    ys = [p[1] for p in points]
    mx, my = sum(xs) / n, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return 0.0, my
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
    return slope, my - slope * mx


def predict_breach(window):
    """Prévoit la température dans PREDICTION_HORIZON_S secondes.

    Retourne will_breach, predicted_temp, slope (°C/min) et un score de risque 0..1.
    """
    if len(window) < 4:
        return {"will_breach": False, "predicted_temp": None, "slope_per_min": 0.0, "risk": 0.0}
    t0 = window[0][0]
    slope, intercept = linear_fit(window)
    t_last = window[-1][0] - t0
    predicted = intercept + slope * (t_last + config.PREDICTION_HORIZON_S)
    span = config.TEMP_MAX - config.TEMP_MIN
    # risque : 0 au centre de la plage, 1 à la limite haute/basse (ou au-delà)
    if predicted > config.TEMP_MAX or predicted < config.TEMP_MIN:
        risk = 1.0
    else:
        mid = (config.TEMP_MAX + config.TEMP_MIN) / 2
        risk = min(1.0, abs(predicted - mid) / (span / 2))
    # Alerte seulement si la tendance est nette ET si on s'approche réellement d'une limite
    current = window[-1][1]
    slope_min = slope * 60
    margin = config.PREDICTION_MARGIN
    breach = (
        (predicted > config.TEMP_MAX and slope_min >= config.PREDICTION_MIN_SLOPE
         and current >= config.TEMP_MAX - margin)
        or (predicted < config.TEMP_MIN and slope_min <= -config.PREDICTION_MIN_SLOPE
            and current <= config.TEMP_MIN + margin)
    )
    return {
        "will_breach": bool(breach),
        "predicted_temp": round(predicted, 2),
        "slope_per_min": round(slope * 60, 2),
        "risk": round(risk, 2),
    }
