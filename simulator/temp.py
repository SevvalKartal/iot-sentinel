"""Sicaklik sensoru: 5 sn'de bir olcum, 20-30 C araliginda yavas rastgele yuruyus.

Normal trafik kurallarla uyumlu kalsin diye:
- deger 21-29 C ile sinirli (rules/config.yaml: 20-30 C)
- adim kucuk (pencere ici sicrama 5 C'yi gecmez)
- 2 ondalik: ayni deger ust uste gelip std=0 (sabit deger) alarmi uretmesin
"""
from __future__ import annotations

import random

from simulator.device import Device


class TempSensor(Device):
    type = "temp"
    interval = 5.0
    accepts_commands = False

    def __init__(self, device_id, host="localhost", port=1883):
        super().__init__(device_id, host, port)
        self.value = random.uniform(23.0, 27.0)

    def next_value(self) -> float:
        # 25 C'ye dogru hafif cekim: sinira yapisip sabit deger uretmesin
        self.value += random.gauss(0, 0.3) + 0.1 * (25.0 - self.value)
        self.value = min(29.0, max(21.0, self.value))  # guvenlik siniri
        return round(self.value, 2)

    def telemetry(self) -> dict:
        return {**self.base(), "seq": self.seq, "value": self.next_value(), "unit": "C"}