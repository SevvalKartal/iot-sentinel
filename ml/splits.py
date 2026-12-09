"""Gerçek etiketli pencere veri setini yükler ve zamana göre ayırır.

Ayrım kuralı:
  - normal pencereler: her cihazda zamana göre ilk %60 eğitim, sonraki %20 doğrulama
    (eşik seçimi), son %20 test.
  - saldırı pencereleri: model saldırıyla eğitilmediği için hepsi yalnızca test.
  - Pencereler 10 sn uzunlukta ve 5 sn adımla üst üste bindiğinden, bölümlerin sınırındaki
    PURGE kadar komşu pencere atılır; böylece aynı mesajlar hem eğitimde hem testte yer almaz.
"""
from pathlib import Path

import pandas as pd

from .features import MODEL_FEATURE_COLUMNS

DATA_PATH = Path(__file__).resolve().parent.parent / "dataset" / "windows_labeled.csv"

TRAIN_FRAC = 0.6
VAL_FRAC = 0.2
PURGE = 2

REQUIRED_COLUMNS = MODEL_FEATURE_COLUMNS + [
    "device_id",
    "window_start",
    "label",
    "attack_type",
]


def load_windows(path=DATA_PATH):
    """CSV'yi okur, sütunları ve zaman damgasını doğrular."""
    df = pd.read_csv(path)

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"{path} içinde eksik sütunlar: {missing}")

    ts = df["window_start"]
    if not pd.api.types.is_numeric_dtype(ts):
        ts = pd.to_datetime(ts, utc=True, format="mixed")
    return df.assign(_ts=ts)


def split_windows(df):
    """{"train", "val", "test"} sözlüğü döndürür (hepsi DataFrame)."""
    normal = df[df["label"] == "normal"]
    attack = df[df["label"] == "attack"]

    train, val, test = [], [], []
    for _, g in normal.groupby("device_id"):
        g = g.sort_values("_ts")
        n = len(g)
        a = int(n * TRAIN_FRAC)
        b = int(n * (TRAIN_FRAC + VAL_FRAC))
        train.append(g.iloc[: max(a - PURGE, 0)])
        val.append(g.iloc[a + PURGE : max(b - PURGE, a + PURGE)])
        test.append(g.iloc[b + PURGE :])

    return {
        "train": pd.concat(train),
        "val": pd.concat(val),
        "test": pd.concat(test + [attack]),
    }
