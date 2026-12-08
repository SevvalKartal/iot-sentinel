"""Kapi kilidi: lock / unlock komutlarini yalnizca admin-* istemcilerinden kabul eder."""
from __future__ import annotations

from simulator.device import Device


class LockDevice(Device):
    type = "lock"
    interval = 10.0

    def __init__(self, device_id, host="localhost", port=1883):
        super().__init__(device_id, host, port)
        self.locked = True

    def state(self) -> dict:
        return {"state": "locked" if self.locked else "unlocked"}

    def apply_command(self, cmd, data: dict) -> bool:
        if cmd == "lock":
            self.locked = True
            return True
        if cmd == "unlock":
            self.locked = False
            return True
        return False