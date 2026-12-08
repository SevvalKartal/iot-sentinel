"""spoofed_id: ayni cihaza farkli yonetici kimlikleriyle (admin-1, admin-2, admin-3) komut.

    python -m attacks.spoofed_id --target lock-02 --duration 60
    python -m attacks.spoofed_id --target hvac-01

Her 2 sn'de bir, kimlik donerek komut gider. Kimlikler admin-* oldugu icin cihaz komutu
KABUL eder (failed_cmd_count 0 kalir), ama 10 sn'lik pencerede unique_clients >= 2 olur
(kural: unique_clients > 1).

Normal trafikte (simulator) yoneticiler admin-1 ve admin-2'dir, ancak komutlar en az
12 sn arayla gelir (Admin.next_delay), yani ayni 10 sn'lik pencerede iki farkli yonetici
birlikte gorunmez. Bu yuzden pencerede iki kimlik gorulmesi saldiri isaretidir.
Bilinen sinirlilik: iki mesru yonetici gercekten ayni pencerede komut verirse bu desen
spoofed_id'den ayirt edilemez (tests/plan.md, PR #22 ile uyumlu).
"""
from __future__ import annotations

import random

from attacks.common import command_message, device_type, parse_args, run, topic

ATTACK = "spoofed_id"
TARGET_TYPES = ("lock", "hvac")
DEFAULT_TARGET = "lock-02"
SPOOFED_IDS = ["admin-1", "admin-2", "admin-3"]


def make_step(target: str):
    kind = device_type(target)

    def step(i: int):
        client_id = SPOOFED_IDS[i % len(SPOOFED_IDS)]
        if kind == "hvac":
            msg = command_message(target, client_id, "set_speed", random.randint(0, 3))
        else:
            msg = command_message(target, client_id, "unlock" if i % 2 == 0 else "lock")
        return [(topic(target, "command"), msg)]
    return step


def main() -> None:
    args = parse_args(__doc__, DEFAULT_TARGET, 2.0, allowed_types=TARGET_TYPES)
    run(ATTACK, args, make_step(args.target))


if __name__ == "__main__":
    main()