"""Etiketli veri seti kaydedici.

Broker'daki `factory/#` trafiğini dinler, collector ile aynı pencere hesabını yapar
ve her pencereyi etiketleyerek `dataset/windows_labeled.csv` dosyasına ekler.
Simülatörü (Elif'in #5 işi) ayrı bir terminalde çalıştır, bu betik sadece kaydeder.

Normal trafik (hiç saldırı yokken):
    python -m dataset.record --label normal --seconds 600

Saldırı (saldırı kayıt boyunca sürekli çalışmalı; hedef cihazın pencereleri
"attack", diğer cihazların pencereleri "normal" etiketlenir):
    python -m dataset.record --label attack --attack-type flood --target temp-01 --seconds 180

Saldırı türleri: flood, value_spoof, unauthorized_cmd, brute_force, spoofed_id
Ortam değişkenleri: MQTT_HOST (varsayılan localhost), MQTT_PORT (1883)
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from collections import Counter

from collector.main import build_client
from collector.windows import FEATURE_COLUMNS, WindowBuilder

ATTACK_TYPES = ["flood", "value_spoof", "unauthorized_cmd", "brute_force", "spoofed_id"]
LABEL_COLUMNS = FEATURE_COLUMNS + ["label", "attack_type"]
DEFAULT_OUT = "dataset/windows_labeled.csv"


def label_window(window: dict, label: str, attack_type: str, targets: list) -> dict:
    """Pencereye etiket ekler. Saldırı kaydında hedef verilmişse sadece hedef
    cihazın pencereleri saldırı sayılır, diğer cihazlar normal kalır."""
    row = dict(window)
    is_attack = label == "attack" and (not targets or window["device_id"] in targets)
    row["label"] = "attack" if is_attack else "normal"
    row["attack_type"] = attack_type if is_attack else "normal"
    return row


def _open_writer(path: str):
    """Dosyayı ekleme modunda açar; yeni dosyaysa başlık yazar, başlık farklıysa durur."""
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    exists = os.path.exists(path) and os.path.getsize(path) > 0
    if exists:
        with open(path, newline="", encoding="utf-8") as f:
            header = next(csv.reader(f), [])
        if header != LABEL_COLUMNS:
            raise SystemExit(
                f"{path} mevcut ama sütunları farklı. Yeni bir dosya adı ver (--out) "
                "ya da eski dosyayı taşı."
            )
    fh = open(path, "a", newline="", encoding="utf-8")
    writer = csv.DictWriter(fh, fieldnames=LABEL_COLUMNS)
    if not exists:
        writer.writeheader()
    return fh, writer


def record(builder, out_path, label, attack_type, targets, seconds, warmup, step,
           clock=time.time, sleep=time.sleep) -> Counter:
    """`seconds` boyunca her `step` saniyede pencereleri alır, etiketler, CSV'ye yazar.
    İlk `warmup` saniyedeki pencereler atılır: tampon henüz dolmadığı için mesaj
    sayıları olduğundan düşük çıkar ve modeli yanıltır."""
    counts = Counter()
    fh, writer = _open_writer(out_path)
    try:
        t0 = clock()
        end = t0 + seconds
        while clock() < end:
            sleep(step)
            now = clock()
            windows = builder.flush(now)
            if now - t0 < warmup:
                continue
            for window in windows:
                row = label_window(window, label, attack_type, targets)
                writer.writerow(row)
                counts[(row["label"], row["attack_type"], row["device_id"])] += 1
            fh.flush()
    finally:
        fh.close()
    return counts


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Etiketli pencere kaydedici")
    ap.add_argument("--label", choices=["normal", "attack"], required=True)
    ap.add_argument("--attack-type", choices=ATTACK_TYPES,
                    help="--label attack ise zorunlu")
    ap.add_argument("--target", nargs="+", default=[],
                    help="saldırının hedef cihazları (örn. temp-01); verilmezse tüm cihazlar")
    ap.add_argument("--seconds", type=float, default=600, help="kayıt süresi (sn)")
    ap.add_argument("--window", type=float, default=10.0, help="pencere uzunluğu (sn)")
    ap.add_argument("--step", type=float, default=5.0, help="pencere aralığı (sn)")
    ap.add_argument("--warmup", type=float, default=None,
                    help="baştan atılacak süre (sn); varsayılan = pencere uzunluğu")
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args(argv)
    if args.label == "attack" and not args.attack_type:
        ap.error("--label attack için --attack-type gerekli")
    if args.label == "normal" and (args.attack_type or args.target):
        ap.error("--label normal ile --attack-type/--target birlikte kullanılmaz")
    if args.warmup is None:
        args.warmup = args.window
    return args


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    args = parse_args()
    builder = WindowBuilder(args.window)
    client = build_client(builder)
    client.connect(os.getenv("MQTT_HOST", "localhost"), int(os.getenv("MQTT_PORT", "1883")))
    client.loop_start()
    print(f"[record] {args.seconds:.0f} sn kaydediliyor -> {args.out} "
          f"(label={args.label}, attack_type={args.attack_type or '-'}, "
          f"hedef={args.target or 'hepsi'}, ilk {args.warmup:.0f} sn atlanır)")
    counts = Counter()
    try:
        counts = record(builder, args.out, args.label, args.attack_type or "normal",
                        args.target, args.seconds, args.warmup, args.step)
    except KeyboardInterrupt:
        print("\n[record] durduruldu (o ana kadar yazılanlar dosyada)")
    finally:
        client.loop_stop()
        client.disconnect()
    print("[record] yazılan pencereler (etiket, tür, cihaz):")
    for (label, atype, device), n in sorted(counts.items()):
        print(f"  {label:7s} {atype:17s} {device:12s} {n}")
    if not counts:
        print("  hiç pencere yazılmadı: broker çalışıyor mu, simülatör trafik üretiyor mu?")


if __name__ == "__main__":
    main()
