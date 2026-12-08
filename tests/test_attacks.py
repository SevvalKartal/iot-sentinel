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


# --- Birce'nin PR #27 review maddeleri: etiket guvenilirligi, parametre kontrolu ---

import argparse
import sys
from datetime import datetime, timezone

from attacks import common


class _Info:
    def __init__(self, rc):
        self.rc = rc


class FakeClient:
    """paho istemcisini taklit eder; fail_after kadar yayindan sonra hata doner."""

    def __init__(self, fail_after=None):
        self.published = []
        self.fail_after = fail_after

    def loop_start(self): pass
    def loop_stop(self): pass
    def disconnect(self): pass

    def publish(self, tp, payload):
        if self.fail_after is not None and len(self.published) >= self.fail_after:
            return _Info(4)  # MQTT_ERR_NO_CONN
        self.published.append((tp, payload))
        return _Info(0)


def _args(duration=0.3, interval=0.05, no_label=False):
    return argparse.Namespace(target="lock-01", duration=duration, interval=interval,
                              host="localhost", port=1883, no_label=no_label)


def _read_labels(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_successful_session_writes_label_with_consistent_times(tmp_path):
    path = str(tmp_path / "labels.csv")
    client = FakeClient()
    ok = common.run("brute_force", _args(), brute_force.make_step("lock-01"),
                    client=client, labels_path=path)
    assert ok and len(client.published) >= 3
    row = _read_labels(path)[0]
    assert row["attack_type"] == "brute_force" and row["target"] == "lock-01"
    start, end = float(row["start_epoch"]), float(row["end_epoch"])
    assert end - start >= 0.29  # epoch 3 haneye yuvarlanir
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    assert row["start"] == datetime.fromtimestamp(start, timezone.utc).strftime(fmt)
    assert row["end"] == datetime.fromtimestamp(end, timezone.utc).strftime(fmt)


def test_publish_failure_does_not_write_label(tmp_path):
    path = tmp_path / "labels.csv"
    client = FakeClient(fail_after=2)
    ok = common.run("brute_force", _args(), brute_force.make_step("lock-01"),
                    client=client, labels_path=str(path))
    assert ok is False
    assert not path.exists()


def test_interrupted_session_does_not_write_label(tmp_path):
    path = tmp_path / "labels.csv"
    inner = brute_force.make_step("lock-01")

    def step(i):
        if i == 2:
            raise KeyboardInterrupt
        return inner(i)

    ok = common.run("brute_force", _args(duration=5), step,
                    client=FakeClient(), labels_path=str(path))
    assert ok is False
    assert not path.exists()


def test_no_label_flag_skips_labels(tmp_path):
    path = tmp_path / "labels.csv"
    common.run("flood", _args(no_label=True), flood.make_step("lock-01"),
               client=FakeClient(), labels_path=str(path))
    assert not path.exists()


@pytest.mark.parametrize("argv", [
    ["--duration", "0"], ["--duration", "-5"], ["--interval", "0"], ["--interval", "-1"],
    ["--target", "foo-01"], ["--target", "lock"], ["--target", "lock-"], ["--port", "70000"],
])
def test_invalid_parameters_are_rejected(monkeypatch, argv):
    monkeypatch.setattr(sys, "argv", ["attack"] + argv)
    with pytest.raises(SystemExit) as exc:
        common.parse_args("test", "lock-01", 1.0)
    assert exc.value.code == 2


def test_valid_parameters_are_accepted(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["attack", "--target", "hvac-03", "--duration", "10",
                                      "--interval", "0.5"])
    args = common.parse_args("test", "lock-01", 1.0)
    assert args.target == "hvac-03" and args.duration == 10 and args.interval == 0.5


def test_spoofed_id_hvac_scenario():
    step = spoofed_id.make_step("hvac-01")
    msgs = [step(i)[0] for i in range(6)]
    for tp, msg in msgs:
        assert tp == "factory/hvac/hvac-01/command"
        assert msg["cmd"] == "set_speed" and 0 <= msg["value"] <= 3
        assert msg["client_id"].startswith("admin-")
    assert len({msg["client_id"] for _, msg in msgs}) == 3


def test_spoofed_id_hvac_accepted_by_simulated_device():
    hvac_mod = pytest.importorskip("simulator.hvac")
    hvac = hvac_mod.HvacDevice("hvac-01")
    for i in range(3):
        assert hvac.process_command(spoofed_id.make_step("hvac-01")(i)[0][1])["result"] == "ok"

# --- hedef cihaz turu uyumu (Birce'nin PR #33 istegi) ---

ATTACK_TARGETS = [
    (flood, ["temp-01"], ["lock-01", "hvac-01"]),
    (value_spoof, ["temp-02"], ["lock-01", "hvac-01"]),
    (unauthorized_cmd, ["lock-01", "hvac-01"], ["temp-01"]),
    (brute_force, ["lock-01"], ["temp-01", "hvac-01"]),
    (spoofed_id, ["lock-02", "hvac-01"], ["temp-01"]),
]


@pytest.mark.parametrize("module,good,bad", ATTACK_TARGETS)
def test_target_type_compatibility(monkeypatch, module, good, bad):
    for target in good:
        monkeypatch.setattr(sys, "argv", ["attack", "--target", target])
        args = common.parse_args("t", module.DEFAULT_TARGET, 1.0, allowed_types=module.TARGET_TYPES)
        assert args.target == target
    for target in bad:
        monkeypatch.setattr(sys, "argv", ["attack", "--target", target])
        with pytest.raises(SystemExit) as exc:
            common.parse_args("t", module.DEFAULT_TARGET, 1.0, allowed_types=module.TARGET_TYPES)
        assert exc.value.code == 2


@pytest.mark.parametrize("module", [flood, value_spoof, unauthorized_cmd, brute_force, spoofed_id])
def test_default_target_matches_allowed_types(module):
    assert common.device_type(module.DEFAULT_TARGET) in module.TARGET_TYPES