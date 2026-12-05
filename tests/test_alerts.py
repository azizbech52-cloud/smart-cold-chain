from backend.alerts import AlertEngine
from backend.prediction import predict_breach


def run(engine, temps, start=1000.0, step=2.0, tid="T1"):
    res = None
    for i, t in enumerate(temps):
        res = engine.process(tid, start + i * step, t)
    return res


def test_normal_range_is_ok():
    assert run(AlertEngine(), [5.0] * 10)["status"] == "NORMAL"


def test_short_excursion_is_warning_only():
    res = run(AlertEngine(), [5, 5, 9, 9, 9])          # 4 s hors plage
    assert res["status"] == "WARNING" and res["buzzer"] is False


def test_prolonged_excursion_is_critical_with_buzzer():
    e = AlertEngine()
    res = run(e, [5, 9.5] + [9.5] * 20)                # > 30 s
    assert res["status"] == "CRITICAL" and res["buzzer"] is True


def test_critical_alert_raised_once():
    e = AlertEngine()
    kinds = []
    for i in range(30):
        kinds += [a["type"] for a in e.process("T1", 1000 + i * 2, 10)["alerts"]]
    assert kinds.count("COLD_CHAIN_BREACH") == 1 and kinds.count("OUT_OF_RANGE") == 1


def test_recovery_resets_state():
    e = AlertEngine()
    run(e, [10] * 25)
    res = e.process("T1", 1000 + 25 * 2, 5.0)
    assert res["status"] == "NORMAL" and any(a["type"] == "RECOVERED" for a in res["alerts"])


def test_too_cold_also_detected():
    assert run(AlertEngine(), [1.0, 0.5, 0.0])["status"] == "WARNING"


def test_prediction_detects_rising_trend():
    window = [(i * 2.0, 5.0 + i * 0.3) for i in range(8)]     # +9 °C/min
    r = predict_breach(window)
    assert r["will_breach"] and r["predicted_temp"] > 8


def test_prediction_stable_no_risk():
    window = [(i * 2.0, 5.0) for i in range(8)]
    assert predict_breach(window)["will_breach"] is False


def test_out_of_order_arrival_is_tolerated():
    e = AlertEngine()
    e.process("T1", 1010, 10)
    e.process("T1", 1000, 5)          # arrive en retard
    assert e.states["T1"].last_ts == 1010


def test_prediction_no_false_alarm_far_from_limit():
    # tendance montante forte mais encore loin de la limite (5 °C) : pas d'alerte
    window = [(i * 2.0, 3.0 + i * 0.1) for i in range(8)]
    assert predict_breach(window)["will_breach"] is False


def test_prediction_no_false_alarm_when_cooling_down():
    window = [(i * 2.0, 10.0 - i * 0.6) for i in range(8)]
    assert predict_breach(window)["will_breach"] is False
