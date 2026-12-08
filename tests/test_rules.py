import math

import pytest

from rules import evaluate

TEMP_OK = {
    "device_id": "temp-01", "msg_count": 2, "msg_rate": 0.2,
    "value_mean": 24.5, "value_std": 0.5, "value_min": 24.0, "value_max": 25.0,
    "value_delta_max": 1.0, "interval_mean": 5.0, "interval_std": 0.1,
    "cmd_count": 0, "unique_clients": 0, "failed_cmd_count": 0,
}
LOCK_OK = {
    "device_id": "lock-01", "msg_count": 1, "msg_rate": 0.1,
    "cmd_count": 1, "unique_clients": 1, "failed_cmd_count": 0,
}
HVAC_OK = {
    "device_id": "hvac-01", "msg_count": 1, "msg_rate": 0.1,
    "cmd_count": 1, "unique_clients": 1, "failed_cmd_count": 0,
}


def make(base, **changes):
    return {**base, **changes}


# ---- normal pencereler: alarm çıkmamalı ----
@pytest.mark.parametrize("window", [TEMP_OK, LOCK_OK, HVAC_OK])
def test_normal_windows_do_not_hit(window):
    result = evaluate(window)
    assert result == {"hit": False, "attack_type": None, "score": 0.0}


# ---- her saldırı türü yakalanmalı ----
def test_flood_detected():
    result = evaluate(make(TEMP_OK, msg_rate=40.0, msg_count=400))
    assert result["hit"] and result["attack_type"] == "flood"


def test_value_spoof_out_of_range():
    result = evaluate(make(TEMP_OK, value_max=45.0))
    assert result["attack_type"] == "value_spoof"


def test_value_spoof_low_value():
    result = evaluate(make(TEMP_OK, value_min=5.0))
    assert result["attack_type"] == "value_spoof"


def test_value_spoof_sudden_jump():
    result = evaluate(make(TEMP_OK, value_delta_max=8.0))
    assert result["attack_type"] == "value_spoof"


def test_value_spoof_constant_value():
    result = evaluate(make(TEMP_OK, msg_count=6, value_std=0.0))
    assert result["attack_type"] == "value_spoof"


@pytest.mark.parametrize("base", [LOCK_OK, HVAC_OK])
def test_unauthorized_cmd_detected(base):
    result = evaluate(make(base, failed_cmd_count=1))
    assert result["attack_type"] == "unauthorized_cmd"


def test_brute_force_detected_on_lock():
    result = evaluate(make(LOCK_OK, failed_cmd_count=5))
    assert result["attack_type"] == "brute_force"


@pytest.mark.parametrize("base", [LOCK_OK, HVAC_OK])
def test_spoofed_id_detected(base):
    result = evaluate(make(base, unique_clients=2))
    assert result["attack_type"] == "spoofed_id"


# ---- yanlış alarm ve uç durumlar ----
def test_temp_sensor_ignores_command_rules():
    result = evaluate(make(TEMP_OK, failed_cmd_count=5, unique_clients=3))
    assert result["hit"] is False


def test_missing_fields_do_not_crash():
    assert evaluate({"device_id": "temp-01"})["hit"] is False
    assert evaluate({})["hit"] is False


def test_nan_values_are_ignored():
    result = evaluate(make(TEMP_OK, msg_rate=math.nan, value_max=math.nan))
    assert result["hit"] is False


# ---- sözleşme: çıktı biçimi ----
@pytest.mark.parametrize("window", [
    TEMP_OK,
    make(TEMP_OK, msg_rate=40.0),
    make(LOCK_OK, failed_cmd_count=5),
    make(HVAC_OK, unique_clients=2),
])
def test_output_follows_contract(window):
    result = evaluate(window)
    assert set(result) == {"hit", "attack_type", "score"}
    assert isinstance(result["hit"], bool)
    assert 0.0 <= result["score"] <= 1.0
    assert result["attack_type"] in {
        None, "flood", "value_spoof", "unauthorized_cmd", "brute_force", "spoofed_id",
    }
    