"""brute_force: kilide art arda hatali komut denemesi (intruder-1).

    python -m attacks.brute_force --target lock-01 --duration 60

Her 2 sn'de bir yetkisiz "unlock" komutu: 10 sn'lik pencerede ~5 reddedilen komut
(kural: lock icin failed_cmd_count >= 3). Mesaj hizi flood esigini asmaz.
"""
from __future__ import annotations

from attacks.common import INTRUDER_ID, command_message, parse_args, run, topic

ATTACK = "brute_force"
TARGET_TYPES = ("lock",)
DEFAULT_TARGET = "lock-01"


def make_step(target: str):
    def step(i: int):
        return [(topic(target, "command"), command_message(target, INTRUDER_ID, "unlock"))]
    return step


def main() -> None:
    args = parse_args(__doc__, DEFAULT_TARGET, 2.0, allowed_types=TARGET_TYPES)
    run(ATTACK, args, make_step(args.target))


if __name__ == "__main__":
    main()