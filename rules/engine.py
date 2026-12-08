"""Kural tabanlı tespit. Sözleşme: docs/contracts.md bölüm 5.

evaluate(window) -> {"hit": bool, "attack_type": str | None, "score": float}
"""
from __future__ import annotations

import math
from pathlib import Path

import yaml

CONFIG_PATH = Path(__file__).with_name("config.yaml")


def load_config(path=CONFIG_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


CONFIG = load_config()


def _num(value, default=None):
    """Sayıya çevirir; boş, hatalı veya NaN ise default döner."""
    try:
        x = float(value)
    except (TypeError, ValueError):
        return default
    return default if math.isnan(x) else x


def _device_type(window: dict) -> str:
    return str(window.get("device_id", "")).split("-")[0]


def _score(value: float, limit: float) -> float:
    """Eşikte 0.5, eşiğin iki katında 1.0 (0-1 arası)."""
    if limit <= 0:
        return 1.0
    return max(0.5, min(1.0, 0.5 * value / limit))


def check_flood(w: dict, cfg: dict):
    rate = _num(w.get("msg_rate"), 0.0)
    if rate > cfg["max_msg_rate"]:
        return _score(rate, cfg["max_msg_rate"])
    return None


def check_value_spoof(w: dict, cfg: dict):
    if _device_type(w) != "temp":
        return None
    vmin, vmax = _num(w.get("value_min")), _num(w.get("value_max"))
    delta, std = _num(w.get("value_delta_max")), _num(w.get("value_std"))
    count = _num(w.get("msg_count"), 0.0)
    if (vmin is not None and vmin < cfg["min_value"]) or (
        vmax is not None and vmax > cfg["max_value"]
    ):
        return 0.9
    if delta is not None and delta > cfg["max_delta"]:
        return 0.8
    if count >= cfg["min_msg_count"] and std is not None and std <= cfg["constant_std"]:
        return 0.7
    return None


def check_unauthorized_cmd(w: dict, cfg: dict):
    if _device_type(w) not in ("lock", "hvac"):
        return None
    if _num(w.get("failed_cmd_count"), 0.0) >= cfg["min_failed"]:
        return 0.6
    return None


def check_brute_force(w: dict, cfg: dict):
    if _device_type(w) != "lock":
        return None
    failed = _num(w.get("failed_cmd_count"), 0.0)
    if failed >= cfg["max_failed"]:
        return max(0.7, _score(failed, cfg["max_failed"]))
    return None


def check_spoofed_id(w: dict, cfg: dict):
    if _device_type(w) not in ("lock", "hvac"):
        return None
    if _num(w.get("unique_clients"), 0.0) > cfg["max_clients"]:
        return 0.8
    return None


CHECKS = [
    ("flood", check_flood),
    ("value_spoof", check_value_spoof),
    ("unauthorized_cmd", check_unauthorized_cmd),
    ("brute_force", check_brute_force),
    ("spoofed_id", check_spoofed_id),
]


def evaluate(window: dict, config: dict | None = None) -> dict:
    """Beş kuralı çalıştırır; en yüksek puanlı kuralı döndürür."""
    cfg = config or CONFIG
    best_type, best_score = None, 0.0
    for name, check in CHECKS:
        score = check(window, cfg[name])
        if score is not None and score > best_score:
            best_type, best_score = name, score
    return {
        "hit": best_type is not None,
        "attack_type": best_type,
        "score": round(best_score, 3),
    }