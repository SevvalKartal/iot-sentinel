"""Collector -> Rules -> Decision entegrasyon testi (issue #9).

MQTT broker gerekmez: topic + payload ciftleri collector'in kendi
parse_message / WindowBuilder'ina verilir, uretilen pencere rules.evaluate'ten
ve decision.process_window'dan gecer. ML katmani burada sahte (sessiz ya da
anomali diyen) bir fonksiyonla temsil edilir; boylece test ml/ klasorune ve
model dosyasina bagimli degildir.

Calistirma:  python -m pytest tests/test_integration.py -q
"""
import json

from collector.windows import WindowBuilder, parse_message
from decision.core import process_window
from rules import evaluate

NOW = 1000.0  # sabit "simdi" (epoch sn); mesajlar son 10 sn icinde gelir


def silent_ml(window):
    return {"anomaly": False, "score": 0.0}


def anomaly_ml(window):
    return {"anomaly": True, "score": 1.0}


def feed(builder, topic, payload, t):
    parsed = parse_message(topic, json.dumps(payload).encode("utf-8"), t)
    assert parsed is not None, f"gecersiz topic: {topic}"
    builder.add(*parsed)


def run(messages, predict=silent_ml):
    """messages: [(topic, payload, t), ...] -> (olaylar: {cihaz: olay}, sink'e giden olaylar)."""
    builder = WindowBuilder(10)
    for topic, payload, t in messages:
        feed(builder, topic, payload, t)
    sunk = []
    events = {}
    for window in builder.flush(NOW):
        event = process_window(window, evaluate, predict, sunk.append, emit_low=False)
        events[window["device_id"]] = event
    return events, sunk


def telemetry(dev, values, start=991.0, step=2.0):
    kind = dev.split("-")[0]
    return [(f"factory/{kind}/{dev}/telemetry",
             {"device_id": dev, "type": kind, "value": v, "unit": "C"},
             start + i * step) for i, v in enumerate(values)]


def command(dev, client, t, cmd="unlock"):
    kind = dev.split("-")[0]
    return (f"factory/{kind}/{dev}/command",
            {"device_id": dev, "type": kind, "client_id": client, "cmd": cmd}, t)


def denied(dev, client, t):
    kind = dev.split("-")[0]
    return (f"factory/{kind}/{dev}/status",
            {"device_id": dev, "type": kind, "client_id": client, "result": "denied"}, t)


# ---- normal trafik -------------------------------------------------------

def test_normal_traffic_is_low_and_not_sent_to_sink():
    events, sunk = run(telemetry("temp-01", [23.5, 24.0, 24.5, 24.0, 23.8]))
    assert events["temp-01"]["risk_level"] == "low"
    assert events["temp-01"]["attack_type"] is None
    assert sunk == []


def test_normal_admin_command_is_low():
    msgs = [command("lock-01", "admin-1", 995.0)]
    events, sunk = run(msgs)
    assert events["lock-01"]["risk_level"] == "low"
    assert sunk == []


# ---- bes saldiri turu (yalniz kural -> medium) ----------------------------

def test_flood_detected_as_medium_flood():
    values = [22.0 + (i % 5) * 0.5 for i in range(200)]
    msgs = telemetry("temp-01", values, start=990.0, step=0.045)
    events, sunk = run(msgs)
    ev = events["temp-01"]
    assert ev["attack_type"] == "flood"
    assert ev["risk_level"] == "medium"
    assert len(sunk) == 1 and sunk[0]["device_id"] == "temp-01"


def test_value_spoof_detected():
    events, _ = run(telemetry("temp-02", [24.0, 24.2, 45.0, 24.1]))
    ev = events["temp-02"]
    assert ev["attack_type"] == "value_spoof"
    assert ev["risk_level"] == "medium"


def test_unauthorized_cmd_detected():
    msgs = [command("lock-01", "intruder-1", 995.0), denied("lock-01", "intruder-1", 995.1)]
    events, sunk = run(msgs)
    ev = events["lock-01"]
    assert ev["attack_type"] == "unauthorized_cmd"
    assert ev["risk_level"] == "medium"
    assert len(sunk) == 1


def test_brute_force_detected():
    msgs = []
    for i in range(5):
        msgs += [command("lock-01", "intruder-1", 992.0 + i), denied("lock-01", "intruder-1", 992.1 + i)]
    events, _ = run(msgs)
    ev = events["lock-01"]
    assert ev["attack_type"] == "brute_force"
    assert ev["risk_level"] == "medium"


def test_spoofed_id_detected():
    msgs = [command("hvac-01", "admin-1", 993.0), command("hvac-01", "hvac-02", 996.0)]
    events, _ = run(msgs)
    ev = events["hvac-01"]
    assert ev["attack_type"] == "spoofed_id"
    assert ev["risk_level"] == "medium"


# ---- hibrit karar --------------------------------------------------------

def test_rule_and_ml_together_is_high():
    events, sunk = run(telemetry("temp-02", [24.0, 24.2, 45.0, 24.1]), predict=anomaly_ml)
    assert events["temp-02"]["risk_level"] == "high"
    assert events["temp-02"]["attack_type"] == "value_spoof"
    assert len(sunk) == 1


def test_ml_only_is_medium_without_attack_type():
    events, sunk = run(telemetry("temp-03", [23.5, 24.0, 24.5, 24.0]), predict=anomaly_ml)
    ev = events["temp-03"]
    assert ev["risk_level"] == "medium"
    assert ev["attack_type"] is None
    assert "bilinmeyen" in ev["message"]
    assert len(sunk) == 1


# ---- cihaz izolasyonu ----------------------------------------------------

def test_attack_on_one_device_does_not_flag_others():
    msgs = telemetry("temp-01", [23.5, 24.0, 24.5, 24.0])
    msgs += telemetry("temp-02", [24.0, 24.2, 45.0, 24.1])
    events, sunk = run(msgs)
    assert events["temp-01"]["risk_level"] == "low"
    assert events["temp-02"]["risk_level"] == "medium"
    assert [e["device_id"] for e in sunk] == ["temp-02"]


# ---- bilinen sinirlama (tests/plan.md: iki mesru admin) ------------------

def test_two_legitimate_admins_known_false_positive():
    """Bilinen sinirlama: ayni cihaza iki farkli mesru admin komut verirse
    spoofed_id kurali yanlis alarm uretir. Davranisi belgeler; duzeltilirse bu
    test guncellenmelidir."""
    msgs = [command("lock-02", "admin-1", 994.0), command("lock-02", "admin-2", 996.0)]
    events, _ = run(msgs)
    ev = events["lock-02"]
    assert ev["attack_type"] == "spoofed_id"
    assert ev["risk_level"] == "medium"
