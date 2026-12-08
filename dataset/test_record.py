import csv

import pytest

from collector.windows import Msg, WindowBuilder
from dataset.record import LABEL_COLUMNS, label_window, parse_args, record


def _window(device_id):
    return {"device_id": device_id, "msg_count": 5}


def test_normal_label():
    row = label_window(_window("temp-01"), "normal", "normal", [])
    assert row["label"] == "normal" and row["attack_type"] == "normal"


def test_attack_only_marks_target_device():
    atk = label_window(_window("temp-01"), "attack", "flood", ["temp-01"])
    ok = label_window(_window("temp-02"), "attack", "flood", ["temp-01"])
    assert (atk["label"], atk["attack_type"]) == ("attack", "flood")
    assert (ok["label"], ok["attack_type"]) == ("normal", "normal")


def test_attack_without_target_marks_all():
    row = label_window(_window("lock-01"), "attack", "brute_force", [])
    assert row["label"] == "attack" and row["attack_type"] == "brute_force"


def test_parse_args_requires_attack_type():
    with pytest.raises(SystemExit):
        parse_args(["--label", "attack"])
    with pytest.raises(SystemExit):
        parse_args(["--label", "normal", "--attack-type", "flood"])
    args = parse_args(["--label", "attack", "--attack-type", "flood", "--target", "temp-01"])
    assert args.warmup == args.window == 10.0


class FakeTime:
    def __init__(self):
        self.now = 1000.0

    def clock(self):
        return self.now

    def sleep(self, s):
        self.now += s


def _builder():
    b = WindowBuilder(10.0)
    for i in range(10):
        b.add("temp-01", Msg(1004 + i * 0.1, "telemetry", 24.0, None, False, False))
    b.add("temp-02", Msg(1004.0, "telemetry", 24.0, None, False, False))
    return b


def _read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_record_writes_labeled_rows(tmp_path):
    out = str(tmp_path / "w.csv")
    t = FakeTime()
    counts = record(_builder(), out, "attack", "flood", ["temp-01"], seconds=10,
                    warmup=0, step=5, clock=t.clock, sleep=t.sleep)
    rows = _read(out)
    assert list(rows[0].keys()) == LABEL_COLUMNS
    assert len(rows) == 4
    assert {r["device_id"]: r["label"] for r in rows} == {"temp-01": "attack", "temp-02": "normal"}
    assert counts[("attack", "flood", "temp-01")] == 2


def test_record_skips_warmup(tmp_path):
    out = str(tmp_path / "w.csv")
    t = FakeTime()
    record(_builder(), out, "normal", "normal", [], seconds=10,
           warmup=6, step=5, clock=t.clock, sleep=t.sleep)
    assert len(_read(out)) == 2  # ilk flush (5 sn) atıldı, ikincisi yazıldı


def test_record_appends_and_rejects_different_header(tmp_path):
    out = tmp_path / "w.csv"
    t = FakeTime()
    record(_builder(), str(out), "normal", "normal", [], 5, 0, 5, t.clock, t.sleep)
    t2 = FakeTime()
    record(_builder(), str(out), "normal", "normal", [], 5, 0, 5, t2.clock, t2.sleep)
    assert len(_read(str(out))) == 4  # başlık tekrarlanmadı, satırlar eklendi
    bad = tmp_path / "bad.csv"
    bad.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        record(_builder(), str(bad), "normal", "normal", [], 5, 0, 5, t.clock, t.sleep)
