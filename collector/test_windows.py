import json

from collector.windows import FEATURE_COLUMNS, Msg, WindowBuilder, compute_features, parse_message


def tele(t, v):
    return Msg(t, "telemetry", v, None, False, False)


def test_parse_telemetry():
    dev, m = parse_message("factory/temp/temp-01/telemetry",
                           json.dumps({"value": 24.3}).encode(), 100.0)
    assert dev == "temp-01" and m.value == 24.3 and not m.is_cmd


def test_parse_command_and_failed():
    dev, m = parse_message("factory/lock/lock-02/command",
                           json.dumps({"client_id": "x", "cmd": "unlock"}).encode(), 1.0)
    assert m.is_cmd and m.client_id == "x"
    _, s = parse_message("factory/lock/lock-02/status",
                         json.dumps({"result": "denied"}).encode(), 2.0)
    assert s.failed


def test_parse_invalid_topic_and_payload():
    assert parse_message("other/topic", b"{}", 0) is None
    dev, m = parse_message("factory/temp/temp-01/telemetry", b"not json", 5.0)
    assert dev == "temp-01" and m.value is None


def test_features_columns_and_values():
    msgs = [tele(0, 20.0), tele(5, 22.0), tele(9, 30.0)]
    f = compute_features("temp-01", msgs, 0, 10)
    assert list(f.keys()) == FEATURE_COLUMNS
    assert f["msg_count"] == 3 and f["msg_rate"] == 0.3
    assert f["value_min"] == 20.0 and f["value_max"] == 30.0
    assert f["value_delta_max"] == 8.0
    assert f["interval_mean"] == 4.5


def test_flood_rate_is_high():
    b = WindowBuilder(10)
    for i in range(200):
        b.add("temp-01", tele(95 + i * 0.05, 24.0))
    (f,) = b.flush(105)
    assert f["msg_rate"] >= 15 and f["value_std"] == 0.0


def test_unique_clients_and_cmds():
    b = WindowBuilder(10)
    for i, c in enumerate(["a", "b", "a"]):
        b.add("lock-01", Msg(100 + i, "command", None, c, True, False))
    (f,) = b.flush(105)
    assert f["cmd_count"] == 3 and f["unique_clients"] == 2


def test_old_messages_drop_out():
    b = WindowBuilder(10)
    b.add("temp-01", tele(0, 20.0))
    assert b.flush(50) == []

def test_failed_counts_only_status_messages():
    _, t = parse_message("factory/temp/temp-01/telemetry",
                         json.dumps({"value": 24.0, "result": "error"}).encode(), 1.0)
    assert not t.failed
    _, s = parse_message("factory/lock/lock-02/status",
                         json.dumps({"result": "error"}).encode(), 2.0)
    assert s.failed
