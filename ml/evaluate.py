"""Eğitilmiş modeli test setinde değerlendirir (pencere bazlı).

Test seti: eğitimde ve eşik seçiminde kullanılmayan normal pencereler + tüm saldırı pencereleri.
Çalıştırma (depo kökünden):  python -m ml.evaluate
"""
from pathlib import Path

import joblib
import yaml
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

from .features import prepare_model_features
from .splits import load_windows, split_windows

ML_DIR = Path(__file__).parent
MODEL_PATH = ML_DIR / "model.joblib"
CONFIG_PATH = ML_DIR / "config.yaml"

STEP_SECONDS = 5  # collector pencere adımı


def evaluate():
    if not MODEL_PATH.exists():
        raise FileNotFoundError("model.joblib yok. Önce `python -m ml.train` çalıştırın.")

    model = joblib.load(MODEL_PATH)
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        threshold = float(yaml.safe_load(f)["threshold"])

    df = load_windows()
    test = split_windows(df)["test"]

    y_true = (test["label"] == "attack").astype(int).to_numpy()
    scores = model.decision_function(prepare_model_features(test))
    y_pred = (scores < threshold).astype(int)

    accuracy = accuracy_score(y_true, y_pred)
    precision = precision_score(y_true, y_pred, zero_division=0)
    recall = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    fpr = fp / (fp + tn) if (fp + tn) else 0.0

    print(f"Test: {int((y_true == 0).sum())} normal, {int((y_true == 1).sum())} saldırı penceresi")
    print(f"Karışıklık matrisi: TN={tn} FP={fp} FN={fn} TP={tp}")

    print("\n=== HEDEF KARŞILAŞTIRMASI (pencere bazlı) ===")
    targets = [
        ("Doğruluk (Ö1)", accuracy, 0.95, ">="),
        ("Duyarlılık / recall (Ö2)", recall, 0.90, ">="),
        ("Yanlış alarm oranı, FPR (Ö3)", fpr, 0.05, "<="),
        ("F1 (Ö6)", f1, 0.90, ">="),
    ]
    for name, value, target, op in targets:
        ok = value >= target if op == ">=" else value <= target
        print(f"{name}: %{value * 100:.2f} | Hedef {op} %{target * 100:.0f} | {'Karşılandı' if ok else 'Karşılanmadı'}")
    print(f"Precision: {precision:.3f}")

    # Ankette katılımcıların %62'si günde 2-5 yanlış alarmı kabul edilebilir buldu.
    windows_per_day = (86400 / STEP_SECONDS) * df["device_id"].nunique()
    print(
        f"\nTahmini yanlış alarm: günde ~{fpr * windows_per_day:.0f} pencere "
        f"({df['device_id'].nunique()} cihaz, {STEP_SECONDS} sn adım). Ardışık pencereler tek olay sayılırsa daha azdır."
    )

    print("\n=== SALDIRI TÜRÜNE GÖRE (yalnız ML) ===")
    print(f"{'Tür':<20} {'Toplam':<8} {'Tespit':<8} {'Recall':<8}")
    for attack_type in sorted(test.loc[test["label"] == "attack", "attack_type"].unique()):
        mask = (test["attack_type"] == attack_type).to_numpy()
        total = int(mask.sum())
        detected = int(y_pred[mask].sum())
        print(f"{attack_type:<20} {total:<8} {detected:<8} {detected / total:.3f}")


if __name__ == "__main__":
    evaluate()