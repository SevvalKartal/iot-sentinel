"""Elif'in simülatörü hazır olana kadar collector'ı denemek için sahte cihaz trafiği.

    python -m collector.fake_publisher            # normal trafik
    python -m collector.fake_publisher --flood    # temp-01'den mesaj yağmuru
"""
from __future__ import annotations

import argparse
import json
import os
import random
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--flood", action="store_true", help="temp-01 için mesaj yağmuru")
    ap.add_argument("--seconds", type=int, default=60)
    args = ap.parse_args()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.connect(os.getenv("MQTT_HOST", "localhost"), int(os.getenv("MQTT_PORT", "1883")))
    client.loop_start()

    seq = 0
    end = time.time() + args.seconds
    while time.time() < end:
        seq += 1
        for i in (1, 2):
            dev = f"temp-0{i}"
            flooding = args.flood and i == 1
            repeats = 40 if flooding else 1
            for _ in range(repeats):
                msg = {"device_id": dev, "type": "temp", "ts": now_iso(), "seq": seq,
                       "value": round(random.uniform(22, 26), 1), "unit": "C"}
                client.publish(f"factory/temp/{dev}/telemetry", json.dumps(msg))
        time.sleep(1 if not args.flood else 1)
    client.loop_stop()
    client.disconnect()


if __name__ == "__main__":
    main()
