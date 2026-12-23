"""Eşik taraması: hedef FPR'a göre eşik DOĞRULAMA normalinden seçilir, test seti yalnızca ölçer.

Çalıştırma (depo kökünden):  python -m ml.sweep
Hiçbir dosya yazmaz; model.joblib ve config.yaml'a dokunmaz.
"""
import joblib
import numpy as np

from .features import prepare_model_features
from .splits import load_windows, split_windows
from .train import MODEL_PATH

TARGETS = [0.001, 0.005, 0.01, 0.02, 0.03, 0.035, 0.04, 0.045, 0.05]
STEP_SECONDS = 5


def main():
    df = load_windows()
    parts = split_windows(df)
    model = joblib.load(MODEL_PATH)

    def score(d):
        return model.decision_function(prepare_model_features(d))

    val = score(parts["val"])
    test = parts["test"]
    s = score(test)
    is_attack = (test["label"] == "attack").to_numpy()
    normal_s = s[~is_attack]
    types = sorted(test.loc[is_attack, "attack_type"].unique())
    windows_per_day = (86400 / STEP_SECONDS) * df["device_id"].nunique()

    print(f"{'hedef':>7} {'eşik':>8} {'test FPR':>9} {'recall':>7}  "
          + " ".join(f"{t[:8]:>9}" for t in types) + f"  {'yanlış alarm/gün':>16}")
    for tf in TARGETS:
        thr = float(np.quantile(val, tf))
        fpr = float((normal_s < thr).mean())
        pred = s < thr
        rec = float(pred[is_attack].mean())
        per = []
        for t in types:
            m = (test["attack_type"] == t).to_numpy()
            per.append(float(pred[m].mean()))
        print(f"{tf:>7.3f} {thr:>8.3f} {fpr:>9.3%} {rec:>7.3f}  "
              + " ".join(f"{p:>9.3f}" for p in per) + f"  {fpr * windows_per_day:>16.0f}")


if __name__ == "__main__":
    main()