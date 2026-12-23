import pytest

from decision import build_event, decide, process_window
from decision.core import MlConfirmer

HIT = {"hit": True, "attack_type": "flood", "score": 0.9}
NO_HIT = {"hit": False, "attack_type": None, "score": 0.0}
ANOM = {"anomaly": True, "score": 0.8}
NORMAL = {"anomaly": False, "score": 0.1}
WINDOW = {"device_id": "temp-01", "msg_rate": 40.0}


def test_both_silent_is_low():
    assert decide(NO_HIT, NORMAL) == {"risk_level": "low", "attack_type": None}


def test_rule_only_is_medium_with_type():
    assert decide(HIT, NORMAL) == {"risk_level": "medium", "attack_type": "flood"}


def test_ml_only_is_medium_without_type():
    assert decide(NO_HIT, ANOM) == {"risk_level": "medium", "attack_type": None}


def test_both_is_high_with_type():
    assert decide(HIT, ANOM) == {"risk_level": "high", "attack_type": "flood"}


def test_missing_keys_are_treated_as_silent():
    assert decide({}, {})["risk_level"] == "low"


def test_event_matches_events_table_columns():
    result = decide(HIT, ANOM)
    event = build_event(WINDOW, HIT, ANOM, result)
    assert set(event) == {"ts", "device_id", "attack_type", "rule_score",
                          "ml_score", "risk_level", "message"}
    assert event["risk_level"] == "high" and event["device_id"] == "temp-01"


def test_low_events_not_sent_by_default():
    sent = []
    process_window(WINDOW, lambda w: NO_HIT, lambda w: NORMAL, sent.append)
    assert sent == []
    process_window(WINDOW, lambda w: NO_HIT, lambda w: NORMAL, sent.append, emit_low=True)
    assert len(sent) == 1


def test_medium_and_high_are_sent():
    sent = []
    process_window(WINDOW, lambda w: HIT, lambda w: ANOM, sent.append)
    assert sent[0]["risk_level"] == "high"



def feed(conf, dev, anomalous, rule=NO_HIT, start=None, sent=None):
    window = {"device_id": dev, "msg_rate": 0.2}
    if start is not None:
        window["window_start"] = start
    ml = ANOM if anomalous else NORMAL
    sink = sent.append if sent is not None else (lambda e: None)
    return process_window(window, lambda w: rule, lambda w: ml, sink, confirmer=conf)


def test_confirm_1_keeps_old_behaviour():
    assert feed(MlConfirmer(1), "temp-10", True)["risk_level"] == "medium"


def test_ml_only_needs_k_consecutive_windows():
    conf, sent = MlConfirmer(3), []
    levels = [feed(conf, "temp-10", True, sent=sent)["risk_level"] for _ in range(3)]
    assert levels == ["low", "low", "medium"]
    assert len(sent) == 1 and "bilinmeyen (ML)" in sent[0]["message"]


def test_streak_resets_when_ml_is_silent():
    conf = MlConfirmer(2)
    feed(conf, "temp-10", True)
    feed(conf, "temp-10", False)
    assert feed(conf, "temp-10", True)["risk_level"] == "low"


def test_rule_hit_is_not_delayed():
    ev = feed(MlConfirmer(3), "temp-01", True, rule=HIT)
    assert ev["risk_level"] == "high" and ev["attack_type"] == "flood"
    assert feed(MlConfirmer(3), "temp-01", False, rule=HIT)["risk_level"] == "medium"


def test_ml_after_rule_windows_counts_toward_streak():
    conf = MlConfirmer(2)
    assert feed(conf, "temp-01", True, rule=HIT)["risk_level"] == "high"
    assert feed(conf, "temp-01", True)["risk_level"] == "medium"


def test_devices_are_counted_separately():
    conf = MlConfirmer(2)
    feed(conf, "temp-01", True)
    assert feed(conf, "temp-02", True)["risk_level"] == "low"
    assert feed(conf, "temp-01", True)["risk_level"] == "medium"


def test_gap_between_windows_resets_streak():
    conf = MlConfirmer(2, max_gap=7.5)
    feed(conf, "lock-01", True, start=100.0)
    assert feed(conf, "lock-01", True, start=160.0)["risk_level"] == "low"
    assert feed(conf, "lock-01", True, start=165.0)["risk_level"] == "medium"


def test_suppressed_event_message_shows_progress():
    ev = feed(MlConfirmer(3), "temp-10", True)
    assert ev["risk_level"] == "low" and "1/3" in ev["message"]

