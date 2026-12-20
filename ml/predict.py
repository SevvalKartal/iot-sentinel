from functools import lru_cache
from pathlib import Path

import joblib
import pandas as pd
import yaml

from .features import prepare_model_features

ML_DIR = Path(__file__).parent
MODEL_PATH = ML_DIR / "model.joblib"
CONFIG_PATH = ML_DIR / "config.yaml"


@lru_cache(maxsize=1)
def _load():
    """Modeli ve eşiği ilk kullanımda yükler (import anında değil).

    Böylece model dosyası yokken `python -m ml.train` ve testler çalışabilir.
    """
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"{MODEL_PATH} bulunamadı. model.joblib git'te yok; "
            "depo kökünden `python -m ml.train` ile üretin."
        )
    model = joblib.load(MODEL_PATH)
    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        threshold = float(yaml.safe_load(file)["threshold"])
    return model, threshold


def predict(window: dict) -> dict:
    """Tek bir pencereyi inceler: {"anomaly": bool, "score": float}.

    score = -decision_function: yüksek değer daha anomali demektir.
    anomaly: decision_function eşiğin altındaysa True.
    """
    model, threshold = _load()

    X = prepare_model_features(pd.DataFrame([window]))
    decision_score = float(model.decision_function(X)[0])

    return {
        "anomaly": bool(decision_score < threshold),
        "score": float(-decision_score),
    }
