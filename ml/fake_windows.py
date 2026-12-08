import numpy as np
import pandas as pd

def generate_fake_windows(n_normal=1000, n_attack=200,random_state=42):
    """
    Test amacıyla sahte IoT veri pencereleri oluşturur.

    n_normal: Üretilecek normal pencere sayısı.
    n_attack: Üretilecek saldırı penceresi sayısı.
    random_state: Aynı örnekleri tekrar üretebilmek için sabit değer.
    """
    rng=np.random.default_rng(random_state)

    total= n_normal + n_attack

    data = {
        "device_id": [f"device_{i % 10}" for i in range(total)],
        "window_start": pd.date_range(
            start="2026-01-01", periods=total, freq="min"
        ),
        "msg_count":[],
        "msg_rate":[],
        "value_mean": [],
        "value_std": [],
        "value_min": [],
        "value_max": [],
        "value_delta_max": [],
        "interval_mean": [],
        "interval_std": [],
        "cmd_count": [],
        "unique_clients": [],
        "failed_cmd_count": [],
        "label": [],
        "attack_type": [],
    }
    for i in range(total):
        is_attack = i >= n_normal

        if not is_attack:
            msg_count = rng.normal(50, 8)
            msg_rate = rng.normal(5, 1)
            cmd_count = rng.normal(3, 1)
            failed_cmd_count = 0
            attack_type = "normal"
        else:
            msg_count = rng.normal(150, 20)
            msg_rate = rng.normal(15, 3)
            cmd_count = rng.normal(12, 3)
            failed_cmd_count = rng.integers(1, 8)
            attack_type = "flood"

        value_mean = rng.normal(25, 2)
        value_std = abs(rng.normal(1, 0.3))
        value_min = value_mean - value_std
        value_max = value_mean + value_std

        data["msg_count"].append(max(0, int(msg_count)))
        data["msg_rate"].append(max(0, float(msg_rate)))
        data["value_mean"].append(float(value_mean))
        data["value_std"].append(float(value_std))
        data["value_min"].append(float(value_min))
        data["value_max"].append(float(value_max))
        data["value_delta_max"].append(abs(float(rng.normal(1, 0.3))))
        data["interval_mean"].append(abs(float(rng.normal(0.2, 0.04))))
        data["interval_std"].append(abs(float(rng.normal(0.03, 0.01))))
        data["cmd_count"].append(max(0, int(cmd_count)))
        data["unique_clients"].append(int(rng.integers(1, 5)))
        data["failed_cmd_count"].append(int(failed_cmd_count))
        data["label"].append("attack" if is_attack else "normal")
        data["attack_type"].append(attack_type)

    return pd.DataFrame(data)


if __name__ == "__main__":
    df = generate_fake_windows()

    print("Oluşturulan veri boyutu:", df.shape)
    print("\nİlk 5 satır:")
    print(df.head())

    print("\nEtiket dağılımı:")
    print(df["label"].value_counts())
