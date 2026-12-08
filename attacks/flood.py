"""flood: hedef sicaklik sensoru adina mesaj yagmuru (saniyede ~20 mesaj).

    python -m attacks.flood --target temp-01 --duration 60

Degerler normal aralikta; tek anormallik mesaj hizi (kural: msg_rate > 2.0).
"""
from __future__ import annotations

import random

from attacks.common import iso, parse_args, run, topic, device_type

ATTACK = "flood"
TARGET_TYPES = ("temp",)
DEFAULT_TARGET = "temp-01"


def make_step(target: str):
    def step(i: int):
        msg = {"device_id": target, "type": device_type(target), "ts": iso(),
               "seq": 100000 + i, "value": round(random.uniform(22.0, 26.0), 2), "unit": "C"}
        return [(topic(target, "telemetry"), msg)]
    return step


def main() -> None:
    args = parse_args(__doc__, DEFAULT_TARGET, 0.05, allowed_types=TARGET_TYPES)
    run(ATTACK, args, make_step(args.target))


if __name__ == "__main__":
    main()