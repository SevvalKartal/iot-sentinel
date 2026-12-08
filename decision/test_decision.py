import pytest

from decision import build_event, decide, process_window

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
