import csv

import pytest

from attacks import brute_force, flood, spoofed_id, unauthorized_cmd, value_spoof
from attacks.common import INTRUDER_ID, append_label, topic


def test_topic_follows_contract():
    assert topic("lock-02", "command") == "factory/lock/lock-02/command"
    assert topic("temp-01", "telemetry") == "factory/temp/temp-01/telemetry"


def test_flood_messages_look_normal_except_rate():
    tp, msg = flood.make_step("temp-01")(0)[0]
    assert tp == "factory/temp/temp-01/telemetry"
    assert msg["device_id"] == "temp-01" and msg["type"] == "temp"
    assert 20.0 <= msg["value"] <= 30.0


def test_value_spoof_modes():
    assert all(value_spoof.spoof_value("high", i) > 30 for i in range(50))
    assert all(value_spoof.spoof_value("low", i) < 20 for i in range(50))
    jump = [value_spoof.spoof_value("jump", i) for i in range(6)]
    assert all(20.0 <= v <= 30.0 for v in jump)
    assert all(abs(b - a) > 5 for a, b in zip(jump, jump[1:]))
    mixed = {value_spoof.spoof_value("mixed", i) > 30 for i in range(30)}
    assert mixed == {True, False}


@pytest.mark.parametrize("module,target", [
    (unauthorized_cmd, "lock-01"), (unauthorized_cmd, "hvac-01"), (brute_force, "lock-01"),
])
def test_unauthorized_attacks_use_non_admin_client(module, target):
    for i in range(5):
        tp, msg = module.make_step(target)(i)[0]
        assert tp.endswith("/command")
        assert msg["client_id"] == INTRUDER_ID
        assert not msg["client_id"].startswith("admin-")


def test_spoofed_id_rotates_admin_ids():
    step = spoofed_id.make_step("lock-02")
    ids = [step(i)[0][1]["client_id"] for i in range(6)]
    assert all(c.startswith("admin-") for c in ids)
    assert len(set(ids)) == 3
    # 10 sn pencerede (2 sn aralik) en az 2 farkli kimlik gorunur
    assert all(len(set(ids[i:i + 4])) >= 2 for i in range(3))


def test_append_label_writes_header_once(tmp_path):
    path = tmp_path / "labels.csv"
    append_label("flood", "temp-01", 1000.0, 1060.0, str(path))
    append_label("brute_force", "lock-01", 2000.0, 2060.0, str(path))
    rows = list(csv.reader(open(path, encoding="utf-8")))
    assert rows[0] == ["attack_type", "target", "start", "end", "start_epoch", "end_epoch"]
    assert len(rows) == 3 and rows[2][0] == "brute_force" and rows[2][1] == "lock-01"


def test_attacks_against_simulated_devices():
    lock_mod = pytest.importorskip("simulator.lock")
    hvac_mod = pytest.importorskip("simulator.hvac")
    lock = lock_mod.LockDevice("lock-01")
    # yetkisiz saldirilar reddedilir (denied), spoofed_id kabul edilir
    for module in (unauthorized_cmd, brute_force):
        status = lock.process_command(module.make_step("lock-01")(0)[0][1])
        assert status["result"] == "denied"
    hvac = hvac_mod.HvacDevice("hvac-01")
    assert hvac.process_command(unauthorized_cmd.make_step("hvac-01")(0)[0][1])["result"] == "denied"
    for i in range(3):
        status = lock.process_command(spoofed_id.make_step("lock-01")(i)[0][1])
        assert status["result"] == "ok"