"""Sanal fabrika simulatoru.

    python -m simulator --temp 10 --lock 5 --hvac 5
    python -m simulator --devices 20          # 10 temp + 5 lock + 5 hvac
    python -m simulator --temp 2 --lock 1 --hvac 1 --seconds 120
    python -m simulator --temp 10 --lock 5 --hvac 5 --admin-every 0   # mesru komut yok

Normal trafikte yetkili yoneticiler (admin-1, admin-2) arada bir lock/hvac
cihazlarina komut gonderir (--admin-every ortalama aralik, sn; 0 = kapali).
Broker adresi: --host/--port veya MQTT_HOST / MQTT_PORT ortam degiskenleri.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import threading
import time

import paho.mqtt.client as mqtt

from simulator.device import now_iso
from simulator.hvac import HvacDevice
from simulator.lock import LockDevice
from simulator.temp import TempSensor

ADMIN_IDS = ["admin-1", "admin-2"]


def split_devices(n: int):
    """--devices N: cihazlari tiplere boler (20 -> 10 temp, 5 lock, 5 hvac)."""
    if n < 3:
        return n, 0, 0
    lock = hvac = max(1, n // 4)
    return n - lock - hvac, lock, hvac


def build_devices(n_temp, n_lock, n_hvac, host, port):
    devices = []
    for cls, n in ((TempSensor, n_temp), (LockDevice, n_lock), (HvacDevice, n_hvac)):
        for i in range(1, n + 1):
            devices.append(cls(f"{cls.type}-{i:02d}", host, port))
    return devices


class Admin:
    """Normal trafigin mesru yoneticisi: admin-1 / admin-2, seyrek komut."""

    def __init__(self, devices, every, host, port):
        self.targets = [d for d in devices if d.accepts_commands]
        self.every = every
        self._stop = threading.Event()
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="sim-admin-1")
        self.host, self.port = host, port
        self._thread = None

    def next_delay(self) -> float:
        # Komutlar arasi en az 12 sn: ayni 10 sn penceresinde iki farkli admin gorunmesin
        return max(12.0, random.uniform(0.6, 1.4) * self.every)

    def command_for(self, dev) -> dict:
        msg = {"device_id": dev.device_id, "type": dev.type, "ts": now_iso(),
               "client_id": random.choice(ADMIN_IDS)}
        if dev.type == "lock":
            msg["cmd"] = random.choice(["lock", "unlock"])
        else:
            msg["cmd"] = "set_speed"
            msg["value"] = random.randint(0, 3)
        return msg

    def _loop(self):
        while not self._stop.wait(self.next_delay()):
            dev = random.choice(self.targets)
            self.client.publish(dev.topic("command"), json.dumps(self.command_for(dev)))

    def start(self):
        if self.every <= 0 or not self.targets:
            return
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


def main() -> None:
    ap = argparse.ArgumentParser(description="IoT Sentinel sanal cihaz simulatoru")
    ap.add_argument("--temp", type=int, default=0, help="sicaklik sensoru sayisi")
    ap.add_argument("--lock", type=int, default=0, help="kapi kilidi sayisi")
    ap.add_argument("--hvac", type=int, default=0, help="havalandirma sayisi")
    ap.add_argument("--devices", type=int, default=0,
                    help="toplam cihaz sayisi; tiplere otomatik bolunur (--temp/--lock/--hvac ile birlikte kullanilmaz)")
    ap.add_argument("--host", default=os.getenv("MQTT_HOST", "localhost"))
    ap.add_argument("--port", type=int, default=int(os.getenv("MQTT_PORT", "1883")))
    ap.add_argument("--seconds", type=int, default=0, help="sure (sn); 0 = Ctrl+C'ye kadar")
    ap.add_argument("--admin-every", type=float, default=20.0,
                    help="yonetici komutu ortalama araligi (sn); 0 = kapali")
    args = ap.parse_args()

    if args.devices:
        if args.temp or args.lock or args.hvac:
            ap.error("--devices ile --temp/--lock/--hvac birlikte kullanilamaz")
        args.temp, args.lock, args.hvac = split_devices(args.devices)

    devices = build_devices(args.temp, args.lock, args.hvac, args.host, args.port)
    if not devices:
        ap.error("en az bir cihaz isteyin, ornek: --temp 10 --lock 5 --hvac 5")
    admin = Admin(devices, args.admin_every, args.host, args.port)

    started = []
    try:
        for dev in devices:
            dev.start()
            started.append(dev)
        admin.start()
    except OSError as exc:
        print(f"Broker'a baglanilamadi ({args.host}:{args.port}): {exc}\n"
              "Broker acik mi? Ornek: docker compose up -d broker", file=sys.stderr)
        for dev in started:
            dev.stop()
        sys.exit(1)

    print(f"{len(devices)} cihaz basladi ({args.host}:{args.port}). Durdurmak icin Ctrl+C.")
    try:
        if args.seconds > 0:
            time.sleep(args.seconds)
        else:
            while True:
                time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        admin.stop()
        for dev in devices:
            dev.stop()
        print("Simulator durdu.")


if __name__ == "__main__":
    main()