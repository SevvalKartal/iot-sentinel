"""MQTT dinleyici. `factory/#` konularına abone olur, her `--step` saniyede
cihaz başına özellik penceresi üretir.

Çalıştırma (repo kökünden):
    python -m collector.main                  # pencereleri ekrana yazar
    python -m collector.main --csv dataset/windows_live.csv
Ortam değişkenleri: MQTT_HOST (varsayılan localhost), MQTT_PORT (1883)
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import time

import paho.mqtt.client as mqtt

from collector.windows import FEATURE_COLUMNS, WindowBuilder, parse_message


def build_client(builder: WindowBuilder) -> mqtt.Client:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    def on_connect(c, userdata, flags, reason_code, properties=None):
        print(f"[collector] broker'a bağlandı ({reason_code}); factory/# dinleniyor")
        c.subscribe("factory/#")

    def on_message(c, userdata, message):
        parsed = parse_message(message.topic, message.payload, time.time())
        if parsed:
            builder.add(*parsed)

    client.on_connect = on_connect
    client.on_message = on_message
    return client


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", type=float, default=10.0, help="pencere uzunluğu (sn)")
    ap.add_argument("--step", type=float, default=5.0, help="çıktı aralığı (sn)")
    ap.add_argument("--csv", help="pencereleri bu CSV dosyasına da ekle")
    args = ap.parse_args()

    builder = WindowBuilder(args.window)
    client = build_client(builder)
    client.connect(os.getenv("MQTT_HOST", "localhost"), int(os.getenv("MQTT_PORT", "1883")))
    client.loop_start()

    writer = None
    fh = None
    if args.csv:
        new_file = not os.path.exists(args.csv) or os.path.getsize(args.csv) == 0
        fh = open(args.csv, "a", newline="", encoding="utf-8")
        writer = csv.DictWriter(fh, fieldnames=FEATURE_COLUMNS)
        if new_file:
            writer.writeheader()

    try:
        while True:
            time.sleep(args.step)
            for window in builder.flush(time.time()):
                handle_window(window)
                if writer:
                    writer.writerow(window)
                    fh.flush()
    except KeyboardInterrupt:
        print("\n[collector] durduruldu")
    finally:
        client.loop_stop()
        client.disconnect()
        if fh:
            fh.close()


def handle_window(window: dict) -> None:
    """Şimdilik ekrana yazar. Sonra buraya decision çağrısı (rules, ml) gelecek."""
    print(json.dumps(window, ensure_ascii=False))


if __name__ == "__main__":
    main()
