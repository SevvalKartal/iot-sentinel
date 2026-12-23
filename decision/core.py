"""Hibrit karar mantığı. Sözleşme: docs/contracts.md bölüm 5.

decide(rule, ml) -> {"risk_level": "low"|"medium"|"high", "attack_type": str | None}
  - ikisi de sessiz        -> low
  - yalnız kural veya ML   -> medium
  - ikisi de tetiklenmiş   -> high
attack_type yalnızca kural motorundan gelir (ML tür söylemez).

İsteğe bağlı: MlConfirmer ile yalnız-ML alarmı, aynı cihazda k ardışık pencere
sürerse medium olur. Kural isabeti olan pencereler gecikmez.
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


class MlConfirmer:
    """Cihaz başına ardışık ML anomalisi sayacı.

    k=1 sayacı kapatır (eski davranış). k>1 iken, kural sessizse bir ML
    anomalisi ancak aynı cihazda k pencere üst üste sürerse alarma çevrilir.
    Kural isabeti varsa ML anomalisi hemen geçerli sayılır.
    `window_start` verilirse ve pencereler arası boşluk max_gap'ten büyükse
    seri baştan başlar (pencere yoksa "ardışık" değildir).
    """

    def __init__(self, k: int = 1, max_gap: float = 7.5):
        self.k = max(1, int(k))
        self.max_gap = max_gap
        self._streak: dict = {}
        self._last: dict = {}

    def streak(self, device_id) -> int:
        return self._streak.get(device_id, 0)

    def update(self, device_id, ml_anomaly: bool, rule_hit: bool = False,
               window_start=None) -> bool:
        """Pencereyi işler. True dönerse ML anomalisi alarma çevrilebilir."""
        if isinstance(window_start, (int, float)):
            last = self._last.get(device_id)
            if last is not None and window_start - last > self.max_gap:
                self._streak[device_id] = 0
            self._last[device_id] = window_start
        n = self._streak.get(device_id, 0) + 1 if ml_anomaly else 0
        self._streak[device_id] = n
        return ml_anomaly and (rule_hit or n >= self.k)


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
    confirmer: Optional[MlConfirmer] = None,
) -> dict:
    """Bir pencereyi kural + ML'den geçirir, karar verir, olayı sink'e yollar."""
    rule = evaluate(window)
    ml = predict(window)
    suppressed = False
    if confirmer is not None:
        raw = bool(ml.get("anomaly"))
        confirmed = confirmer.update(
            window.get("device_id"), raw, bool(rule.get("hit")), window.get("window_start")
        )
        suppressed = raw and not confirmed
        if suppressed:
            ml = {**ml, "anomaly": False}
    result = decide(rule, ml)
    event = build_event(window, rule, ml, result)
    if suppressed:
        event["message"] = (
            f"{window.get('device_id')}: ML şüphesi "
            f"{confirmer.streak(window.get('device_id'))}/{confirmer.k}"
        )
    if emit_low or result["risk_level"] != "low":
        sink(event)
    return event
    