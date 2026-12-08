"""Saldiri betikleri icin ortak kod.

Her betik:  python -m attacks.<tur> --target <cihaz> --duration 60
- Saldiri suresince MQTT'ye saldiri mesajlari yayinlar (docs/contracts.md bicimi).
- Bitince dataset/labels.csv dosyasina baslangic ve bitis zamanini ekler
  (tespit suresini olcmek icin: tests/plan.md O4).
- --no-label ile labels.csv'ye yazmaz (deneme icin).
Broker adresi: --host/--port veya MQTT_HOST / MQTT_PORT.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

LABELS_CSV = os.path.join("dataset", "labels.csv")
LABEL_COLUMNS = ["attack_type", "target", "start", "end", "start_epoch", "end_epoch"]
INTRUDER_ID = "intruder-1"  # admin-* olmayan istemci: cihaz komutu reddeder (denied)


def iso(ts: float | None = None) -> str:
    moment = datetime.fromtimestamp(ts if ts is not None else time.time(), timezone.utc)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def device_type(target: str) -> str:
    return target.split("-")[0]


def topic(target: str, kind: str) -> str:
    return f"factory/{device_type(target)}/{target}/{kind}"


def command_message(target: str, client_id: str, cmd: str, value=None) -> dict:
    msg = {"device_id": target, "type": device_type(target), "ts": iso(),
           "client_id": client_id, "cmd": cmd}
    if value is not None:
        msg["value"] = value
    return msg


def parse_args(description: str, default_target: str, default_interval: float,
               extra=None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--target", default=default_target, help=f"hedef cihaz (varsayilan {default_target})")
    ap.add_argument("--duration", type=float, default=60, help="saldiri suresi (sn)")
    ap.add_argument("--interval", type=float, default=default_interval,
                    help=f"mesajlar arasi sure (sn, varsayilan {default_interval})")
    ap.add_argument("--host", default=os.getenv("MQTT_HOST", "localhost"))
    ap.add_argument("--port", type=int, default=int(os.getenv("MQTT_PORT", "1883")))
    ap.add_argument("--no-label", action="store_true", help="dataset/labels.csv'ye yazma")
    if extra:
        extra(ap)
    return ap.parse_args()


def append_label(attack_type: str, target: str, start: float, end: float,
                 path: str = LABELS_CSV) -> None:
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    new_file = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        if new_file:
            writer.writerow(LABEL_COLUMNS)
        writer.writerow([attack_type, target, iso(start), iso(end),
                         round(start, 3), round(end, 3)])


def run(attack_type: str, args: argparse.Namespace, step) -> None:
    """step(i) -> [(topic, payload_dict), ...]; her turda yayinlanir."""
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"attack-{attack_type}")
    try:
        client.connect(args.host, args.port)
    except OSError as exc:
        print(f"Broker'a baglanilamadi ({args.host}:{args.port}): {exc}\n"
              "Broker acik mi? Ornek: docker compose up -d broker", file=sys.stderr)
        sys.exit(1)
    client.loop_start()
    start = time.time()
    print(f"[attack] {attack_type} basladi: hedef={args.target}, sure={args.duration:g} sn, "
          f"aralik={args.interval:g} sn")
    sent, i = 0, 0
    try:
        while time.time() - start < args.duration:
            for tp, payload in step(i):
                client.publish(tp, json.dumps(payload))
                sent += 1
            i += 1
            delay = start + i * args.interval - time.time()
            if delay > 0:
                time.sleep(delay)
    except KeyboardInterrupt:
        print("\n[attack] Ctrl+C ile durduruldu")
    finally:
        end = time.time()
        client.loop_stop()
        client.disconnect()
        if not args.no_label:
            append_label(attack_type, args.target, start, end)
            print(f"[attack] {LABELS_CSV} dosyasina yazildi ({iso(start)} -> {iso(end)})")
        print(f"[attack] bitti: {sent} mesaj yayinlandi")