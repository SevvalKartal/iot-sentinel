"""Teşhis: model saldırıyı neden ayıramıyor? (Değerlendirme değil, inceleme aracı.)

Çalıştırma (depo kökünden):  python -m ml.diag
Hiçbir dosya yazmaz.
"""
import joblib
import numpy as np
import pandas as pd
import yaml
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score

from .features import MODEL_FEATURE_COLUMNS, prepare_model_features
from .splits import load_windows, split_windows
from .train import CONFIG_PATH, MODEL_PATH, N_ESTIMATORS


def pct(a, qs=(0, 1, 5, 50, 95, 100)):
    return "  ".join(f"p{q}={np.percentile(a, q):+.3f}" for q in qs)


def main():
    df = load_windows()
    df["dtype"] = df["device_id"].str.split("-").str[0]
    parts = split_windows(df)
    train, val, test = parts["train"], parts["val"], parts["test"]
    test_n = test[test["label"] == "normal"]
    test_a = test[test["label"] == "attack"]

    model = joblib.load(MODEL_PATH)
    with open(CONFIG_PATH, encoding="utf-8") as f:
        thr = float(yaml.safe_load(f)["threshold"])
    print(f"Mevcut eşik: {thr:.4f}\n")

    def score(d):
        return model.decision_function(prepare_model_features(d))

    print("=== 1) decision_function dağılımı (düşük = anomali) ===")
    print("val normal :", pct(score(val)))
    print("test normal:", pct(score(test_n)))
    for t, g in test_a.groupby("attack_type"):
        print(f"{t:<17}:", pct(score(g)))

    print("\n=== 2) Doğrulama setinde en düşük skorlu 5 NORMAL pencere ===")
    s = score(val)
    low = val.assign(skor=s).sort_values("skor").head(5)
    print(low[["device_id", "skor"] + MODEL_FEATURE_COLUMNS].round(3).to_string(index=False))

    print("\n=== 3) Eşikten bağımsız ayırma gücü: AUC (1.0 mükemmel, 0.5 şans) ===")
    print("Tek model (tüm cihaz türleri birlikte), saldırı vs test normal:")
    sn = score(test_n)
    for t, g in test_a.groupby("attack_type"):
        y = np.r_[np.zeros(len(sn)), np.ones(len(g))]
        auc = roc_auc_score(y, -np.r_[sn, score(g)])
        print(f"  {t:<17} AUC={auc:.3f}")

    print("\nCihaz türüne özel model (her tür kendi normaliyle eğitilir):")
    for (t, dt), g in test_a.groupby(["attack_type", "dtype"]):
        tr = train[train["dtype"] == dt]
        tn = test_n[test_n["dtype"] == dt]
        m = IsolationForest(n_estimators=N_ESTIMATORS, random_state=42).fit(prepare_model_features(tr))
        a = m.decision_function(prepare_model_features(g))
        n = m.decision_function(prepare_model_features(tn))
        y = np.r_[np.zeros(len(n)), np.ones(len(a))]
        auc = roc_auc_score(y, -np.r_[n, a])
        print(f"  {t:<17} {dt:<5} n_saldiri={len(g):<3} AUC={auc:.3f}")


if __name__ == "__main__":
    main()
