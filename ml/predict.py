
"""Tek bir IoT penceresi için anomali tahmini."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import yaml

from .features import prepare_model_features

ML_DIR = Path(__file__).resolve().parent
ROOT = ML_DIR.parent

with open(ML_DIR / "config.yaml", "r", encoding="utf-8") as file:
    CFG = yaml.safe_load(file)

_bundle = None


def _load_model():
    global _bundle

    if _bundle is None:
        model_path = ROOT / CFG["model_path"]

        if not model_path.exists():
            raise FileNotFoundError(
                f"Model dosyası bulunamadı: {model_path}\n"
                "Önce modeli eğitin: python -m ml.train"
            )

        _bundle = joblib.load(model_path)

        required_keys = {"model", "lo", "hi", "thr"}
        if not required_keys.issubset(_bundle):
            raise ValueError(
                "Model dosyasının formatı beklenen yapıda değil. "
                "Modeli yeniden eğitin."
            )

    return _bundle


def predict(window: dict) -> dict:
    bundle = _load_model()

    X = prepare_model_features(pd.DataFrame([window]))

    raw_score = float(
        -bundle["model"].decision_function(X)[0]
    )

    score = float(
        np.clip(
            (raw_score - bundle["lo"])
            / (bundle["hi"] - bundle["lo"] + 1e-9),
            0,
            1,
        )
    )

    return {
        "anomaly": bool(score > bundle["thr"]),
        "score": score,
    }
