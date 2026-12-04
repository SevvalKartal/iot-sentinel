"""Hibrit karar mantığı. Sözleşme: docs/contracts.md bölüm 5.

decide(rule, ml) -> {"risk_level": "low"|"medium"|"high", "attack_type": str | None}
  - ikisi de sessiz        -> low
  - yalnız kural veya ML   -> medium
  - ikisi de tetiklenmiş   -> high
attack_type yalnızca kural motorundan gelir (ML tür söylemez).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable, Optional


def decide(rule: dict, ml: dict) -> dict:
    rule_hit = bool(rule.get("hit"))
    ml_anomaly = bool(ml.get("anomaly"))
    if rule_hit and ml_anomaly:
        level = "high"
    elif rule_hit or ml_anomaly:
        level = "medium"
    else:
        level = "low"
    return {
        "risk_level": level,
        "attack_type": rule.get("attack_type") if rule_hit else None,
    }


def build_event(window: dict, rule: dict, ml: dict, result: dict, now: Optional[datetime] = None) -> dict:
    """`events` tablosuna / POST /api/events'e uygun kayıt."""
    now = now or datetime.now(timezone.utc)
    sources = []
    if rule.get("hit"):
        sources.append("kural")
    if ml.get("anomaly"):
        sources.append("ML")
    attack = result["attack_type"] or "bilinmeyen"
    message = (
        f"{window.get('device_id')}: {attack} ({' + '.join(sources)}) "
        f"msg_rate={window.get('msg_rate')}"
        if sources else f"{window.get('device_id')}: normal"
    )
    return {
        "ts": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "device_id": window.get("device_id"),
        "attack_type": result["attack_type"],
        "rule_score": float(rule.get("score", 0.0)),
        "ml_score": float(ml.get("score", 0.0)),
        "risk_level": result["risk_level"],
        "message": message,
    }


def process_window(
    window: dict,
    evaluate: Callable[[dict], dict],
    predict: Callable[[dict], dict],
    sink: Callable[[dict], None],
    emit_low: bool = False,
) -> dict:
    """Bir pencereyi kural + ML'den geçirir, karar verir, olayı sink'e yollar."""
    rule = evaluate(window)
    ml = predict(window)
    result = decide(rule, ml)
    event = build_event(window, rule, ml, result)
    if emit_low or result["risk_level"] != "low":
        sink(event)
    return event
