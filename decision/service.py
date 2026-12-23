"""Collector + kural motoru + ML + karar, tek süreçte.

Çalıştırma (repo kökünden):
    python -m decision.service            # olayları ekrana yazar
    python -m decision.service --api      # ayrıca POST /api/events
rules.py / ml.py henüz yoksa ilgili taraf "sessiz" sayılır (uyarı basılır).
"""
from __future__ import annotations

import argparse
import os
import time

from collector.main import build_client
from collector.windows import WindowBuilder
from decision.core import MlConfirmer, process_window
from decision.sink import make_api_sink, print_sink


def load_evaluate():
    try:
        from rules import evaluate
        return evaluate
    except (ImportError, AttributeError):
        print("[decision] rules.evaluate bulunamadı, kural motoru devre dışı")
        return lambda window: {"hit": False, "attack_type": None, "score": 0.0}


def load_predict():
    try:
        from ml import predict
        return predict
    except (ImportError, AttributeError):
        print("[decision] ml.predict bulunamadı, ML devre dışı")
        return lambda window: {"anomaly": False, "score": 0.0}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", type=float, default=10.0)
    ap.add_argument("--step", type=float, default=5.0)
    ap.add_argument("--api", action="store_true", help="olayları API'ye de yolla")
    ap.add_argument("--all", action="store_true", help="low olayları da yaz")
    ap.add_argument("--ml-confirm", type=int, default=1,
                help="yalnız-ML alarmı için gereken ardışık pencere sayısı (1 = kapalı)")
    args = ap.parse_args()

    evaluate, predict = load_evaluate(), load_predict()
    sink = make_api_sink() if args.api else print_sink
    confirmer = MlConfirmer(args.ml_confirm, max_gap=1.5 * args.step)
    if confirmer.k > 1:
        print(f"[decision] yalnız-ML alarmı {confirmer.k} ardışık pencere gerektirir")

    builder = WindowBuilder(args.window)
    client = build_client(builder)
    client.connect(os.getenv("MQTT_HOST", "localhost"), int(os.getenv("MQTT_PORT", "1883")))
    client.loop_start()
    try:
        next_tick = time.monotonic() + args.step
        while True:
            delay = next_tick - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            else:
                next_tick = time.monotonic()  # geride kalındıysa kaymayı biriktirme
            next_tick += args.step
            for window in builder.flush(time.time()):
                process_window(window, evaluate, predict, sink, emit_low=args.all, confirmer=confirmer)
    except KeyboardInterrupt:
        print("\n[decision] durduruldu")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
