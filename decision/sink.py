"""Olayı nereye yazacağımız: ekrana ve (varsa) API'ye POST."""
from __future__ import annotations

import json
import os


def print_sink(event: dict) -> None:
    print(json.dumps(event, ensure_ascii=False))


def make_api_sink(api_url: str | None = None):
    """POST {API_URL}/api/events. API kapalıysa sistemi düşürmez, uyarı basar."""
    import requests

    base = (api_url or os.getenv("API_URL", "http://127.0.0.1:8000")).rstrip("/")

    def sink(event: dict) -> None:
        print_sink(event)
        try:
            requests.post(f"{base}/api/events", json=event, timeout=2).raise_for_status()
        except Exception as exc:  # API henüz hazır olmayabilir
            print(f"[decision] API'ye yazılamadı: {exc}")

    return sink
