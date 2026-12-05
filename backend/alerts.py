"""Détection des ruptures de la chaîne du froid (règles) + état par transport."""
from dataclasses import dataclass, field
from typing import List, Optional

from . import config
from .prediction import predict_breach


@dataclass
class TransportState:
    transport_id: str
    excursion_start: Optional[float] = None
    critical_raised: bool = False
    risk_raised: bool = False
    last_ts: float = 0.0
    window: List[tuple] = field(default_factory=list)  # (ts, temp)


class AlertEngine:
    """Garde un état par transport et produit statut + alertes pour chaque mesure."""

    def __init__(self):
        self.states = {}

    def reset(self):
        self.states.clear()

    def process(self, transport_id: str, ts: float, temp: float) -> dict:
        st = self.states.setdefault(transport_id, TransportState(transport_id))
        alerts = []
        lo, hi = config.TEMP_MIN, config.TEMP_MAX

        st.last_ts = max(st.last_ts, ts)
        st.window.append((ts, temp))
        st.window.sort(key=lambda p: p[0])          # tolère l'arrivée en désordre
        st.window = st.window[-config.PREDICTION_WINDOW:]

        out_of_range = temp < lo or temp > hi
        duration = 0.0
        risk = {"will_breach": False, "predicted_temp": None, "risk": 0.0}

        if out_of_range:
            if st.excursion_start is None:
                st.excursion_start = ts
                alerts.append(self._alert("OUT_OF_RANGE", "warning", transport_id, ts, temp,
                    f"Température hors plage ({temp:.1f} °C, limites {lo}-{hi} °C)"))
            duration = max(0.0, ts - st.excursion_start)
            if duration >= config.MAX_EXCURSION_SECONDS and not st.critical_raised:
                st.critical_raised = True
                alerts.append(self._alert("COLD_CHAIN_BREACH", "critical", transport_id, ts, temp,
                    f"RUPTURE de la chaîne du froid : hors plage depuis {duration:.0f} s"))
            status = "CRITICAL" if st.critical_raised else "WARNING"
        else:
            if st.excursion_start is not None:
                alerts.append(self._alert("RECOVERED", "info", transport_id, ts, temp,
                    f"Température revenue dans la plage ({temp:.1f} °C)"))
                st.excursion_start = None
                st.critical_raised = False
                st.window = [(ts, temp)]   # repart à zéro : l'ancienne tendance n'est plus pertinente
            risk = predict_breach(st.window)
            if risk["will_breach"]:
                status = "AT_RISK"
                if not st.risk_raised:
                    st.risk_raised = True
                    alerts.append(self._alert("PREDICTED_BREACH", "warning", transport_id, ts, temp,
                        f"Risque de rupture : {risk['predicted_temp']:.1f} °C prévus dans "
                        f"{int(config.PREDICTION_HORIZON_S)} s"))
            else:
                status = "NORMAL"
                st.risk_raised = False

        return {
            "status": status,
            "buzzer": status in ("CRITICAL",),
            "excursion_seconds": round(duration, 1),
            "prediction": risk,
            "alerts": alerts,
        }

    @staticmethod
    def _alert(kind, severity, transport_id, ts, temp, message):
        return {"type": kind, "severity": severity, "transport_id": transport_id,
                "ts": ts, "temperature": temp, "message": message}
