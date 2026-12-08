"""Saldiri betikleri icin ortak kod.

Her betik:  python -m attacks.<tur> --target <cihaz> --duration 60
- Saldiri suresince MQTT'ye saldiri mesajlari yayinlar (docs/contracts.md bicimi).
- Bitince dataset/labels.csv dosyasina baslangic ve bitis zamanini ekler
  (tespit suresini olcmek icin: tests/plan.md O4). Etiket yalnizca oturum
  sorunsuz tamamlandiysa yazilir: Ctrl+C ile kesilen ya da yayin hatasi olan
  oturumlar labels.csv'ye girmez (veri setinin guvenilirligi icin).
- --no-label ile labels.csv'ye yazmaz (deneme icin).
Broker adresi: --host/--port veya MQTT_HOST / MQTT_PORT.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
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
               extra=None, allowed_types=("temp", "lock", "hvac")) -> argparse.Namespace:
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
    args = ap.parse_args()
    validate_args(ap, args, allowed_types)
    return args


TARGET_PATTERN = re.compile(r"^(temp|lock|hvac)-\d+$")


def validate_args(ap: argparse.ArgumentParser, args: argparse.Namespace,
                  allowed_types=("temp", "lock", "hvac")) -> None:
    if not TARGET_PATTERN.match(args.target):
        ap.error(f"gecersiz --target: {args.target!r} (ornek: temp-01, lock-01, hvac-01)")
    if device_type(args.target) not in allowed_types:
        ap.error(f"bu saldiri icin hedef turu {'/'.join(allowed_types)} olmali, verilen: {args.target}")
    if args.duration <= 0:
        ap.error("--duration 0'dan buyuk olmali")
    if args.interval <= 0:
        ap.error("--interval 0'dan buyuk olmali")
    if not 1 <= args.port <= 65535:
        ap.error("--port 1-65535 araliginda olmali")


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


def run(attack_type: str, args: argparse.Namespace, step, client=None,
        labels_path: str = LABELS_CSV) -> bool:
    """step(i) -> [(topic, payload_dict), ...]; her turda yayinlanir.

    Etiket (labels.csv) yalnizca oturum sorunsuz bittiyse yazilir; basarili
    oturumsa True doner. client verilmezse gercek bir paho istemcisi kurulur
    (testlerde sahte istemci verilebilir).
    """
    if client is None:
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
    sent = failed = i = 0
    interrupted = False
    try:
        while time.time() - start < args.duration:
            for tp, payload in step(i):
                info = client.publish(tp, json.dumps(payload))
                if info.rc == mqtt.MQTT_ERR_SUCCESS:
                    sent += 1
                else:
                    failed += 1
            i += 1
            delay = start + i * args.interval - time.time()
            if delay > 0:
                time.sleep(delay)
    except KeyboardInterrupt:
        interrupted = True
        print("\n[attack] Ctrl+C ile durduruldu")
    finally:
        end = time.time()
        client.loop_stop()
        client.disconnect()
    ok = not interrupted and failed == 0 and sent > 0
    if args.no_label:
        pass
    elif ok:
        append_label(attack_type, args.target, start, end, labels_path)
        print(f"[attack] {labels_path} dosyasina yazildi ({iso(start)} -> {iso(end)})")
    else:
        reason = "Ctrl+C ile kesildi" if interrupted else f"{failed} mesaj yayinlanamadi"
        print(f"[attack] UYARI: oturum gecersiz ({reason}); etiket yazilmadi")
    print(f"[attack] bitti: {sent} mesaj yayinlandi" + (f", {failed} basarisiz" if failed else ""))
    return ok