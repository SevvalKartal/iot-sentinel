"""Pencere ve özellik hesabı. MQTT'ye bağımlı değil, bu yüzden tek başına test edilir.

Sözleşme: docs/contracts.md bölüm 4. Çıktı sözlüğü bu sütunlara sahiptir:
device_id, window_start, msg_count, msg_rate, value_mean, value_std, value_min,
value_max, value_delta_max, interval_mean, interval_std, cmd_count,
unique_clients, failed_cmd_count
"""
from __future__ import annotations

import json
import statistics
import threading
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Optional

FEATURE_COLUMNS = [
    "device_id", "window_start", "msg_count", "msg_rate",
    "value_mean", "value_std", "value_min", "value_max", "value_delta_max",
    "interval_mean", "interval_std", "cmd_count", "unique_clients",
    "failed_cmd_count",
]

FAILED_RESULTS = {"denied", "failed", "error", "unauthorized"}


@dataclass
class Msg:
    t: float                      # geliş zamanı (epoch saniye)
    kind: str                     # telemetry | command | status
    value: Optional[float]        # ölçüm varsa
    client_id: Optional[str]      # komutu gönderen
    is_cmd: bool
    failed: bool


def parse_message(topic: str, payload: bytes, now: float):
    """factory/<tip>/<id>/<tür> konusundan (device_id, Msg) üretir; geçersizse None."""
    parts = topic.split("/")
    if len(parts) != 4 or parts[0] != "factory":
        return None
    _, _tip, topic_id, kind = parts
    try:
        data = json.loads(payload.decode("utf-8"))
        if not isinstance(data, dict):
            data = {}
    except (ValueError, UnicodeDecodeError):
        data = {}
    # Sahte kimlik saldırısında payload'daki device_id topic'tekinden farklı olabilir.
    # Pencereyi topic'teki cihaza yazıyoruz, çünkü saldırıdan etkilenen cihaz odur.
    device_id = topic_id
    value = data.get("value")
    value = float(value) if isinstance(value, (int, float)) else None
    is_cmd = kind == "command" or "cmd" in data
    failed = kind == "status" and str(data.get("result", "")).lower() in FAILED_RESULTS
    client_id = data.get("client_id") if is_cmd else None
    return device_id, Msg(now, kind, value, client_id, is_cmd, failed)


def compute_features(device_id: str, msgs: list, window_start: float,
                     window_sec: float) -> dict:
    values = [m.value for m in msgs if m.value is not None]
    times = sorted(m.t for m in msgs)
    gaps = [b - a for a, b in zip(times, times[1:])]
    deltas = [abs(b - a) for a, b in zip(values, values[1:])]
    clients = {m.client_id for m in msgs if m.is_cmd and m.client_id}
    return {
        "device_id": device_id,
        "window_start": round(window_start, 3),
        "msg_count": len(msgs),
        "msg_rate": round(len(msgs) / window_sec, 4),
        "value_mean": round(statistics.fmean(values), 4) if values else 0.0,
        "value_std": round(statistics.pstdev(values), 4) if len(values) > 1 else 0.0,
        "value_min": min(values) if values else 0.0,
        "value_max": max(values) if values else 0.0,
        "value_delta_max": round(max(deltas), 4) if deltas else 0.0,
        "interval_mean": round(statistics.fmean(gaps), 4) if gaps else 0.0,
        "interval_std": round(statistics.pstdev(gaps), 4) if len(gaps) > 1 else 0.0,
        "cmd_count": sum(1 for m in msgs if m.is_cmd),
        "unique_clients": len(clients),
        "failed_cmd_count": sum(1 for m in msgs if m.failed),
    }


class WindowBuilder:
    """Her cihaz için son `window_sec` saniyelik mesajları tutar ve istenince özellik üretir."""

    def __init__(self, window_sec: float = 10.0):
        self.window_sec = window_sec
        self._buf = defaultdict(deque)
        self._lock = threading.Lock()

    def add(self, device_id: str, msg: Msg) -> None:
        with self._lock:
            self._buf[device_id].append(msg)

    def flush(self, now: float) -> list:
        """Şu anki pencere için, mesajı olan her cihazın özellik sözlüğünü döndürür."""
        start = now - self.window_sec
        out = []
        with self._lock:
            for device_id, dq in list(self._buf.items()):
                while dq and dq[0].t < start:
                    dq.popleft()
                if not dq:
                    del self._buf[device_id]
                    continue
                out.append(compute_features(device_id, list(dq), start, self.window_sec))
        return out

def test_failed_counts_only_status_messages():
    _, t = parse_message("factory/temp/temp-01/telemetry",
                         json.dumps({"value": 24.0, "result": "error"}).encode(), 1.0)
    assert not t.failed
    _, s = parse_message("factory/lock/lock-02/status",
                         json.dumps({"result": "error"}).encode(), 2.0)
    assert s.failed