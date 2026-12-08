"""unauthorized_cmd: yetkisiz istemciden (intruder-1) komut.

    python -m attacks.unauthorized_cmd --target lock-01 --duration 60
    python -m attacks.unauthorized_cmd --target hvac-01

Cihaz komutu reddeder ve status'a {"result": "denied"} yayinlar; collector bunlari
failed_cmd_count olarak sayar. Kilitte 10 sn'lik pencerede en fazla 2 deneme olsun
diye aralik 6 sn (3 ve ustu brute_force sayilir). Tek saldirgan kimligi kullanilir
(birden fazla kimlik unique_clients'i arttirip spoofed_id'ye benzer).

Bilinen durum: saldiri sirasinda simulatorun mesru admin-* komutu ayni cihaza denk
gelirse o pencerede iki kimlik (intruder-1 + admin-x) gorunur ve kural pencereyi
spoofed_id sayabilir (ilk kayitta 50 pencerenin 4'u).
"""
from __future__ import annotations

from attacks.common import INTRUDER_ID, command_message, device_type, parse_args, run, topic

ATTACK = "unauthorized_cmd"
TARGET_TYPES = ("lock", "hvac")
DEFAULT_TARGET = "lock-01"


def make_step(target: str):
    kind = device_type(target)

    def step(i: int):
        if kind == "hvac":
            msg = command_message(target, INTRUDER_ID, "set_speed", 3)
        else:
            msg = command_message(target, INTRUDER_ID, "unlock")
        return [(topic(target, "command"), msg)]
    return step


def main() -> None:
    args = parse_args(__doc__, DEFAULT_TARGET, 6.0, allowed_types=TARGET_TYPES)
    run(ATTACK, args, make_step(args.target))


if __name__ == "__main__":
    main()