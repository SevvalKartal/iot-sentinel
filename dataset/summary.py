"""Veri setinin özetini yazdırır: etiket ve saldırı türü başına pencere sayısı.

    python -m dataset.summary                      # dataset/windows_labeled.csv
    python -m dataset.summary --file baska.csv
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter

from dataset.record import ATTACK_TYPES, DEFAULT_OUT

MIN_NORMAL = 300
MIN_PER_ATTACK = 30


def summarize(path: str) -> dict:
    by_type = Counter()
    by_device = Counter()
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            by_type[(row["label"], row["attack_type"])] += 1
            by_device[(row["label"], row["device_id"])] += 1
    return {"by_type": by_type, "by_device": by_device}


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=DEFAULT_OUT)
    args = ap.parse_args()
    s = summarize(args.file)
    print("Etiket / tür başına pencere:")
    for (label, atype), n in sorted(s["by_type"].items()):
        print(f"  {label:7s} {atype:17s} {n}")
    print("Cihaz başına pencere:")
    for (label, device), n in sorted(s["by_device"].items()):
        print(f"  {label:7s} {device:12s} {n}")
    normal = s["by_type"].get(("normal", "normal"), 0)
    if normal < MIN_NORMAL:
        print(f"UYARI: normal pencere {normal}, en az ~{MIN_NORMAL} olmalı")
    for t in ATTACK_TYPES:
        n = s["by_type"].get(("attack", t), 0)
        if n < MIN_PER_ATTACK:
            print(f"UYARI: {t} için {n} saldırı penceresi var, en az ~{MIN_PER_ATTACK} olmalı")


if __name__ == "__main__":
    main()
