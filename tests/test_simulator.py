from simulator.__main__ import build_devices, split_devices
from simulator.hvac import HvacDevice
from simulator.lock import LockDevice
from simulator.temp import TempSensor


def cmd(client_id, **kw):
    return {"client_id": client_id, **kw}


def test_lock_accepts_admin_command():
    lock = LockDevice("lock-01")
    status = lock.process_command(cmd("admin-1", cmd="unlock"))
    assert status["result"] == "ok"
    assert status["state"] == "unlocked"
    assert lock.locked is False


def test_lock_denies_unauthorized_client_like_contract():
    lock = LockDevice("lock-02")
    status = lock.process_command(cmd("intruder-1", cmd="unlock"))
    assert set(status) == {"device_id", "type", "ts", "client_id", "result"}
    assert status["result"] == "denied"
    assert status["client_id"] == "intruder-1"
    assert lock.locked is True  # komut uygulanmadi


def test_missing_or_bad_client_id_is_denied():
    lock = LockDevice("lock-01")
    assert lock.process_command({"cmd": "unlock"})["result"] == "denied"
    assert lock.process_command(cmd(123, cmd="unlock"))["result"] == "denied"
    assert lock.process_command(cmd("administrator", cmd="unlock"))["result"] == "denied"


def test_hvac_set_speed_and_denied():
    hvac = HvacDevice("hvac-01")
    ok = hvac.process_command(cmd("admin-2", cmd="set_speed", value=3))
    assert ok["result"] == "ok" and ok["speed"] == 3
    denied = hvac.process_command(cmd("intruder-1", cmd="set_speed", value=0))
    assert denied["result"] == "denied"
    assert hvac.speed == 3


def test_invalid_admin_commands_publish_nothing():
    hvac, lock = HvacDevice("hvac-01"), LockDevice("lock-01")
    assert hvac.process_command(cmd("admin-1", cmd="set_speed", value=9)) is None
    assert hvac.process_command(cmd("admin-1", cmd="set_speed", value="x")) is None
    assert hvac.process_command(cmd("admin-1", cmd="explode")) is None
    assert lock.process_command(cmd("admin-1", cmd="explode")) is None


def test_temp_stays_in_normal_range_and_varies():
    temp = TempSensor("temp-01")
    values = [temp.telemetry()["value"] for _ in range(2000)]
    assert all(21.0 <= v <= 29.0 for v in values)
    assert max(abs(b - a) for a, b in zip(values, values[1:])) < 2.0
    # 3 ardisik ayni deger (std=0, value_spoof alarmi) cok nadir olmali
    same = sum(1 for a, b, c in zip(values, values[1:], values[2:]) if a == b == c)
    assert same <= 2


def test_telemetry_follows_contract():
    temp = TempSensor("temp-01")
    msg = temp.telemetry()
    assert {"device_id", "type", "ts", "seq", "value", "unit"} <= set(msg)
    assert msg["type"] == "temp" and msg["unit"] == "C"
    assert temp.topic("telemetry") == "factory/temp/temp-01/telemetry"
    assert LockDevice("lock-03").topic("status") == "factory/lock/lock-03/status"


def test_devices_split_matches_guide_example():
    assert split_devices(20) == (10, 5, 5)
    assert split_devices(50) == (26, 12, 12)
    assert split_devices(4) == (2, 1, 1)
    assert split_devices(2) == (2, 0, 0)
    for n in (1, 2, 3, 4, 10, 20, 50):
        assert sum(split_devices(n)) == n


def test_build_devices_ids_are_unique_and_follow_contract():
    devices = build_devices(10, 5, 5, "localhost", 1883)
    ids = [d.device_id for d in devices]
    assert len(ids) == len(set(ids)) == 20
    assert "temp-01" in ids and "lock-05" in ids and "hvac-05" in ids