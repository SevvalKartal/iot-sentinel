"""Isolation Forest'i gerçek normal pencerelerle eğitir ve eşiği doğrulama setinden seçer.

Çalıştırma (depo kökünden):  python -m ml.train
"""
from pathlib import Path

import joblib
import numpy as np
import yaml
from sklearn.ensemble import IsolationForest

from .features import prepare_model_features
from .splits import load_windows, split_windows

ML_DIR = Path(__file__).parent
MODEL_PATH = ML_DIR / "model.joblib"
CONFIG_PATH = ML_DIR / "config.yaml"

N_ESTIMATORS = 200

# Doğrulama setindeki normal pencerelerin en fazla bu oranı anomali sayılacak şekilde eşik seçilir.
# 0.05: planlama hedefi (yanlış alarm <= %5). Daha düşük değer (örn. 0.001 = 1000 normal pencerenin 1'i)
# yanlış alarmı azaltır ama duyarlılığı düşürebilir; ml/sweep.py ile denenir.
# contamination parametresi kullanılmaz ("auto"): o, eğitimdeki normal pencerelerin
# sabit bir yüzdesini zorla anomali sayardı.
TARGET_FPR = 0.05


def train():
    df = load_windows()
    parts = split_windows(df)

    X_train = prepare_model_features(parts["train"])
    X_val = prepare_model_features(parts["val"])
    print(f"Eğitim (normal): {len(X_train)}, doğrulama (normal): {len(X_val)}")

    model = IsolationForest(
        n_estimators=N_ESTIMATORS,
        contamination="auto",
        random_state=42,
    )
    model.fit(X_train)

    # decision_function: yüksek = normal, düşük = anomali. Eşiğin altı anomali sayılır.
    val_scores = model.decision_function(X_val)
    threshold = float(np.quantile(val_scores, TARGET_FPR))
    print(f"Eşik (doğrulama normal skorlarının %{TARGET_FPR * 100:.2f} yüzdeliği): {threshold:.4f}")

    joblib.dump(model, MODEL_PATH)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        f.write(
            "# Isolation Forest eşiği: decision_function < threshold ise pencere anomali sayılır.\n"
            "# python -m ml.train tarafından doğrulama normal pencerelerinden üretilir.\n"
        )
        yaml.safe_dump({"threshold": threshold, "target_fpr": TARGET_FPR}, f)

    print(f"Model kaydedildi: {MODEL_PATH}")
    print(f"Eşik kaydedildi:  {CONFIG_PATH}")


if __name__ == "__main__":
    train()
