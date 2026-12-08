"""Ortak cihaz sinifi: MQTT baglantisi, telemetry dongusu, komut isleme.

Mesaj bicimi docs/contracts.md bolum 1-2'ye uyar:
  factory/<tip>/<id>/telemetry  cihaz -> broker
  factory/<tip>/<id>/command    yonetim -> cihaz
  factory/<tip>/<id>/status     komuta yanit

Yetki kurali (cihazda uygulanir): komutun client_id'si "admin-" ile
baslamiyorsa cihaz komutu uygulamaz ve status'a "result": "denied" yayinlar.
Collector failed_cmd_count'u bu mesajlardan hesaplar.
"""
from __future__ import annotations

import json
import random
import threading
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

AUTHORIZED_PREFIX = "admin-"


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Device:
    type = ""                # temp | lock | hvac
    interval = 5.0           # telemetry araligi (sn)
    accepts_commands = True  # False ise command topic'ine abone olmaz

    def __init__(self, device_id: str, host: str = "localhost", port: int = 1883):
        self.device_id = device_id
        self.host = host
        self.port = port
        self.seq = 0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2, client_id=f"sim-{device_id}"
        )
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message

    # ---- alt siniflar bunlari doldurur -------------------------------
    def state(self) -> dict:
        """Cihazin durumu (telemetry ve basarili status icin)."""
        return {}

    def telemetry(self) -> dict:
        return {**self.base(), "seq": self.seq, **self.state()}

    def apply_command(self, cmd, data: dict) -> bool:
        """Komutu uygular. Gecerli komutsa True, degilse False dondurur."""
        return False

    # ---- ortak mantik ------------------------------------------------
    def base(self) -> dict:
        return {"device_id": self.device_id, "type": self.type, "ts": now_iso()}

    def topic(self, kind: str) -> str:
        return f"factory/{self.type}/{self.device_id}/{kind}"

    def process_command(self, data: dict) -> dict | None:
        """Komutu isler, yayinlanacak status payload'ini dondurur.

        Yetkisiz istemci -> {"result": "denied"} (komut uygulanmaz).
        Yetkili ama gecersiz komut -> None (hicbir sey yayinlanmaz).
        """
        client_id = data.get("client_id")
        status = {**self.base(), "client_id": client_id}
        if not (isinstance(client_id, str) and client_id.startswith(AUTHORIZED_PREFIX)):
            status["result"] = "denied"
            return status
        if not self.apply_command(data.get("cmd"), data):
            return None
        status["result"] = "ok"
        status.update(self.state())
        return status

    # ---- MQTT --------------------------------------------------------
    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        if self.accepts_commands:
            client.subscribe(self.topic("command"))

    def _on_message(self, client, userdata, msg):
        try:
            data = json.loads(msg.payload)
        except (ValueError, TypeError):
            return
        if not isinstance(data, dict):
            return
        status = self.process_command(data)
        if status is not None:
            client.publish(self.topic("status"), json.dumps(status))

    def _loop(self):
        # Cihazlar ayni anda yayin yapmasin diye rastgele gecikmeyle basla
        self._stop.wait(random.uniform(0, self.interval))
        while not self._stop.is_set():
            self.seq += 1
            self.client.publish(self.topic("telemetry"), json.dumps(self.telemetry()))
            self._stop.wait(self.interval)

    def start(self):
        self.client.connect(self.host, self.port)
        self.client.loop_start()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        self.client.loop_stop()
        self.client.disconnect()