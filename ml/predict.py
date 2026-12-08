from pathlib import Path

import joblib
import pandas as pd
import yaml

from .features import prepare_model_features


# Dosyaların konumlarını belirle
ML_DIR = Path(__file__).parent
MODEL_PATH = ML_DIR / "model.joblib"
CONFIG_PATH = ML_DIR / "config.yaml"


# Modeli ve ayarları bir kez yükle
model = joblib.load(MODEL_PATH)

with open(CONFIG_PATH, "r", encoding="utf-8") as file:
    config = yaml.safe_load(file)

THRESHOLD = config["threshold"]


def predict(window: dict) -> dict:
    """
    Tek bir IoT penceresini inceler.
    Anomali durumu ve anomali puanı döndürür.
    """

    # Sözlük biçimindeki pencereyi tabloya dönüştür
    df = pd.DataFrame([window])

    # Modelin kullanacağı 12 sayısal özelliği seç
    X = prepare_model_features(df)

    # Modelin karar puanını hesapla
    decision_score = float(model.decision_function(X)[0])

    # Puanı anomali puanı olarak ifade et
    anomaly_score = -decision_score

    # Eşik değerine göre karar ver
    is_anomaly = decision_score < THRESHOLD

    return {
        "anomaly": bool(is_anomaly),
        "score": float(anomaly_score),
    }