from sklearn.metrics import (
accuracy_score, 
precision_score, 
recall_score, 
f1_score,
confusion_matrix,
)

from fake_windows import generate_fake_windows
from features import prepare_model_features

import joblib   
import yaml
import matplotlib.pyplot as plt
from sklearn.metrics import ConfusionMatrixDisplay
from pathlib import Path

#dosya yolları
ML_DIR = Path(__file__).parent
MODEL_PATH = ML_DIR / "model.joblib"
CONFIG_PATH = ML_DIR / "config.yaml"

#eğitilmiş modeli yükle
model = joblib.load(MODEL_PATH)

#eşik değerlerini oku
with open(CONFIG_PATH, "r", encoding="utf-8") as file:
    config = yaml.safe_load(file)

THRESHOLD = config["threshold"]
def evaluate():
    # 1. Sahte veri setini oluştur
    df = generate_fake_windows(random_state=99)

    # 2. Gerçek etiketleri sayısal hale getir
    # Normal = 0, Saldırı = 1
    y_true = (df["label"] == "attack").astype(int)

    # 3. Model için sayısal özellikleri hazırla
    X = prepare_model_features(df)

    # 4. Modelin anomali puanlarını hesapla
    decision_scores = model.decision_function(X)

    # 5. Eşik değerine göre tahmin üret
    # Eşik değerinin altı = anomali
    y_pred = (decision_scores < THRESHOLD).astype(int)

    # 6. Başarı metriklerini hesapla
    accuracy = accuracy_score(y_true, y_pred)
    precision = precision_score(y_true, y_pred, zero_division=0)
    recall = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)

    # 7. Karışıklık matrisinden yanlış pozitif ve negatifleri al
    cm= confusion_matrix(
        y_true,
        y_pred,
        labels=[0, 1]
    )

    tn, fp, fn, tp= cm.ravel()

    # 8. Yanlış pozitif oranını hesapla
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0

    #hedef karşılaştırması
    print("\n=== HEDEF KARŞILAŞTIRMASI ===")
    targets = [
        ("Doğruluk(Accuracy)", accuracy, 0.95, ">="),
        ("Duyarlılık(Recall)", recall, 0.90, ">="),
        ("Yanlış Alarm Oranı(FPR)", fpr, 0.05, "<="),
    ]

    for name, value,target, operator in targets:
        if operator == ">=":
            passed = value >= target
        else:
            passed = value <= target

        status = "Karşılandı" if passed else "Karşılanmadı"

        print(
            f"{name}: %{value * 100:.2f} | "
            f"Hedef: {operator} %{target * 100:.0f} | {status}"
        )

    print("\n=== GENEL DEĞERLENDİRME ===")
    print(f"Accuracy : {accuracy:.3f}")
    print(f"Precision: {precision:.3f}")
    print(f"Recall   : {recall:.3f}")
    print(f"F1 Score : {f1:.3f}")
    print(f"FPR      : {fpr:.3f}")
        # 9. Saldırı türlerine göre ayrı değerlendirme
    print("\n=== SALDIRI TÜRÜNE GÖRE DEĞERLENDİRME ===")
    print(f"{'Saldırı Türü':<20} {'Toplam':<10} {'Tespit':<10} {'Recall':<10}")

    attack_types = df.loc[
        df["attack_type"] != "normal",
        "attack_type"
    ].unique()

    for attack_type in attack_types:
        # Yalnızca bu saldırı türüne ait satırları seç
        mask = df["attack_type"] == attack_type

        # Gerçek saldırı sayısı
        total = mask.sum()

        # Modelin tespit ettiği saldırı sayısı
        detected = y_pred[mask].sum()

        # Bu saldırı türü için tespit oranı
        attack_recall = detected / total if total > 0 else 0

        print(
            f"{attack_type:<20} "
            f"{total:<10} "
            f"{detected:<10} "
            f"{attack_recall:.3f}"
        )
        
    # 10. Karışıklık matrisi grafiğini oluştur
    display = ConfusionMatrixDisplay(
        confusion_matrix=cm,
        display_labels=["Normal", "Attack"]
    )

    display.plot(values_format="d")

    plt.title("IoT Sentinel - Confusion Matrix")
    plt.tight_layout()

    # Grafiği ml klasörüne kaydet
    output_path = ML_DIR / "confusion_matrix.png"
    plt.savefig(output_path, dpi=150)
    plt.close()

    print(f"\nKarışıklık matrisi kaydedildi: {output_path}")


if __name__ == "__main__":
    evaluate()