
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import yaml
from sklearn.ensemble import IsolationForest

from .features import prepare_model_features

ML_DIR = Path(__file__).resolve().parent
ROOT = ML_DIR.parent

with open(ML_DIR / "config.yaml", "r", encoding="utf-8") as file:
    CFG = yaml.safe_load(file)

DATA_PATH = ROOT / "dataset" / "windows_labeled.csv"


def load_and_split_data():
    """Veriyi zaman sırasına göre eğitim ve test olarak ayırır."""
    df = pd.read_csv(DATA_PATH)

    required_columns = {"label", "window_start"}
    if not required_columns.issubset(df.columns):
        raise ValueError("CSV dosyasında gerekli sütunlar bulunamadı.")

    df["window_start"] = pd.to_numeric(
        df["window_start"], errors="raise"
    )

    timestamps = np.sort(df["window_start"].unique())
    split_index = int(len(timestamps) * 0.8)
    split_index = max(1, min(split_index, len(timestamps) - 1))
    split_time = timestamps[split_index]

    train_df = df[df["window_start"] < split_time].copy()
    test_df = df[df["window_start"] >= split_time].copy()

    normal_train_df = train_df[
        train_df["label"] == "normal"
    ].copy()

    return normal_train_df, test_df


def train():
    normal_train_df, test_df = load_and_split_data()

    X_train = prepare_model_features(normal_train_df)

    print("Eğitim veri boyutu:", X_train.shape)
    print("Test veri boyutu:", test_df.shape)
    print("Eğitimde kullanılan etiket: yalnızca normal")

    model = IsolationForest(
        n_estimators=200,
        contamination=0.05,
        random_state=42,
    )

    model.fit(X_train)

    raw_scores = -model.decision_function(X_train)

    lo = float(np.min(raw_scores))
    hi = float(np.max(raw_scores))

    if hi <= lo:
        hi = lo + 1e-9

        # Isolation Forest karar sınırını normalize et.
    threshold = float(
        np.clip(
            (0.0 - lo) / (hi - lo),
            0,
            1,
        )
    )

    model_bundle = {
        "model": model,
        "lo": lo,
        "hi": hi,
        "thr": threshold,
    }

    model_path = ROOT / CFG["model_path"]
    model_path.parent.mkdir(parents=True, exist_ok=True)

    joblib.dump(model_bundle, model_path)

    print(f"Model kaydedildi: {model_path}")
    print(f"Eğitim normal pencere sayısı: {len(normal_train_df)}")
    print(f"Test pencere sayısı: {len(test_df)}")
    print(f"Anomali eşiği: {threshold:.4f}")


if __name__ == "__main__":
    train()
