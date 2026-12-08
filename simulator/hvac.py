"""Havalandirma: set_speed komutunu (0-3) yalnizca admin-* istemcilerinden kabul eder."""
from __future__ import annotations

from simulator.device import Device


class HvacDevice(Device):
    type = "hvac"
    interval = 10.0

    def __init__(self, device_id, host="localhost", port=1883):
        super().__init__(device_id, host, port)
        self.speed = 1

    def state(self) -> dict:
        return {"speed": self.speed}

    def apply_command(self, cmd, data: dict) -> bool:
        if cmd != "set_speed":
            return False
        try:
            speed = int(data.get("value"))
        except (TypeError, ValueError):
            return False
        if not 0 <= speed <= 3:
            return False
        self.speed = speed
        return True