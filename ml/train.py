from pathlib import Path
import joblib
from sklearn.ensemble import IsolationForest
from fake_windows import generate_fake_windows
from features import prepare_model_features

#deneyeceğimiz model ayarları
N_ESTIMATORS_OPTIONS = [100, 200, 300]
CONTAMINATION_OPTIONS = [0.01, 0.05, 0.1]

def train():
    #sahte veri setini oluştur
    df = generate_fake_windows()

    #sadece normal penceleri seç
    normal_df = df[df["label"] == "normal"]

    #sayısal sütunları hazırla
    X_train = prepare_model_features(normal_df)

    print("Eğitim veri boyutu:", X_train.shape)
    for n_estimators in N_ESTIMATORS_OPTIONS:
        for contamination in CONTAMINATION_OPTIONS:
            model = IsolationForest(
                n_estimators=n_estimators,
                contamination=contamination,
                random_state=42,
            )

            model.fit(X_train)

            predictions = model.predict(X_train)
            anomaly_count = (predictions == -1).sum()

            print(
                f"n_estimators={n_estimators}, "
                f"contamination={contamination}, "
                f"anomali sayısı={anomaly_count}"
            )

    # 5. Şimdilik başlangıç modelini kaydet
    final_model = IsolationForest(
        n_estimators=200,
        contamination=0.05,
        random_state=42,
    )

    final_model.fit(X_train)

    model_path = Path(__file__).parent / "model.joblib"
    joblib.dump(final_model, model_path)

    print(f"\nModel kaydedildi: {model_path}")


if __name__ == "__main__":
    train()
