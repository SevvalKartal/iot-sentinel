
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    ConfusionMatrixDisplay,
)

from .features import prepare_model_features
from .train import load_and_split_data

ML_DIR = Path(__file__).resolve().parent
ROOT = ML_DIR.parent

with open(ML_DIR / "config.yaml", "r", encoding="utf-8") as file:
    CFG = yaml.safe_load(file)


def evaluate():
    # Gerçek veri setinin zaman bazlı test bölümünü al
    _, test_df = load_and_split_data()

    # Eğitilmiş modeli ve eşik bilgilerini yükle
    model_path = ROOT / CFG["model_path"]
    if not model_path.exists():
        raise FileNotFoundError(
            "Model bulunamadı. Önce python -m ml.train komutunu çalıştırın."
        )

    bundle = joblib.load(model_path)

    model = bundle["model"]
    lo = bundle["lo"]
    hi = bundle["hi"]
    threshold = bundle["thr"]

    # Gerçek etiketler: normal=0, saldırı=1
    y_true = (test_df["label"] == "attack").astype(int)

    # Yalnızca 12 sayısal özellik
    X_test = prepare_model_features(test_df)

    # Anomali puanlarını eğitimdeki yöntemle normalize et
    raw_scores = -model.decision_function(X_test)

    scores = np.clip(
        (raw_scores - lo) / (hi - lo + 1e-9),
        0,
        1,
    )

    y_pred = (scores > threshold).astype(int)

    # Genel metrikler
    accuracy = accuracy_score(y_true, y_pred)
    precision = precision_score(y_true, y_pred, zero_division=0)
    recall = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()

    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0

    print("\n=== TEST VERİSİ ===")
    print(f"Test pencere sayısı: {len(test_df)}")
    print(f"Normal pencere: {(y_true == 0).sum()}")
    print(f"Saldırı penceresi: {(y_true == 1).sum()}")

    print("\n=== GENEL DEĞERLENDİRME ===")
    print(f"Accuracy : {accuracy:.3f}")
    print(f"Precision: {precision:.3f}")
    print(f"Recall   : {recall:.3f}")
    print(f"F1 Score : {f1:.3f}")
    print(f"FPR      : {fpr:.3f}")

    print("\n=== HEDEF KARŞILAŞTIRMASI ===")

    targets = [
        ("Accuracy", accuracy, 0.95, ">="),
        ("Recall", recall, 0.90, ">="),
        ("FPR", fpr, 0.05, "<="),
    ]

    for name, value, target, operator in targets:
        passed = (
            value >= target if operator == ">="
            else value <= target
        )
        status = "Karşılandı" if passed else "Karşılanmadı"

        print(
            f"{name}: %{value * 100:.2f} | "
            f"Hedef: {operator} %{target * 100:.0f} | {status}"
        )

    # Saldırı türlerine göre değerlendirme
    print("\n=== SALDIRI TÜRÜNE GÖRE DEĞERLENDİRME ===")
    print(f"{'Saldırı Türü':<22} {'Toplam':<10} {'Tespit':<10} {'Recall':<10}")

    attack_types = test_df.loc[
        test_df["label"] == "attack",
        "attack_type",
    ].dropna().unique()

    for attack_type in attack_types:
        mask = (
            (test_df["label"] == "attack")
            & (test_df["attack_type"] == attack_type)
        )

        total = int(mask.sum())
        detected = int(y_pred[mask.to_numpy()].sum())
        attack_recall = detected / total if total else 0

        print(
            f"{attack_type:<22} "
            f"{total:<10} "
            f"{detected:<10} "
            f"{attack_recall:.3f}"
        )

    # Karışıklık matrisi
    display = ConfusionMatrixDisplay(
        confusion_matrix=cm,
        display_labels=["Normal", "Attack"],
    )

    display.plot(values_format="d")
    plt.title("IoT Sentinel - Confusion Matrix")
    plt.tight_layout()

    output_path = ML_DIR / "confusion_matrix.png"
    plt.savefig(output_path, dpi=150)
    plt.close()

    print(f"\nKarışıklık matrisi kaydedildi: {output_path}")


if __name__ == "__main__":
    evaluate()
