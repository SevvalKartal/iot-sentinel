"""value_spoof: sahte sicaklik degerleri (hedef temp cihazi adina).

    python -m attacks.value_spoof --target temp-02 --duration 60
    python -m attacks.value_spoof --mode jump

Modlar:
  high   40-60 C (normal aralik 20-30 C disinda)
  low    0-15 C
  jump   20.5 <-> 29.5 arasi ani sicrama (aralik icinde ama delta > 5)
  mixed  (varsayilan) her 10 mesajda bir high -> low -> jump doner
Mesaj araligi 1 sn: pencerede normal sensor degerleriyle karisir.
"""
from __future__ import annotations

import random

from attacks.common import device_type, iso, parse_args, run, topic

ATTACK = "value_spoof"
TARGET_TYPES = ("temp",)
DEFAULT_TARGET = "temp-02"
MODES = ["high", "low", "jump"]


def spoof_value(mode: str, i: int) -> float:
    if mode == "mixed":
        mode = MODES[(i // 10) % len(MODES)]
    if mode == "high":
        return round(random.uniform(40.0, 60.0), 2)
    if mode == "low":
        return round(random.uniform(0.0, 15.0), 2)
    if mode == "jump":
        return 20.5 if i % 2 == 0 else 29.5
    raise ValueError(f"bilinmeyen mod: {mode}")


def make_step(target: str, mode: str = "mixed"):
    def step(i: int):
        msg = {"device_id": target, "type": device_type(target), "ts": iso(),
               "seq": 200000 + i, "value": spoof_value(mode, i), "unit": "C"}
        return [(topic(target, "telemetry"), msg)]
    return step


def main() -> None:
    def extra(ap):
        ap.add_argument("--mode", choices=["mixed", *MODES], default="mixed")

    args = parse_args(__doc__, DEFAULT_TARGET, 1.0, extra, allowed_types=TARGET_TYPES)
    run(ATTACK, args, make_step(args.target, args.mode))


if __name__ == "__main__":
    main()