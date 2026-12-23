"""#36: yanlış alarmları OLAY bazında sayar, kural + ML hibritini aynı test setinde ölçer.

Çalıştırma (depo kökünden):
    python -m ml.analyze                 # varsayılan hedef FPR = 0.05
    python -m ml.analyze --target 0.04   # başka hedef FPR dene

Bölüm 5, k'nin seçildiği test verisinden bağımsız olarak doğrulama normalinde
ardışık pencere kuralının yanlış alarm olaylarını sayar.

Hiçbir dosya yazmaz; model.joblib ve config.yaml'a dokunmaz.
Eşik DOĞRULAMA normal pencerelerinden seçilir (sweep.py ile aynı yöntem), test yalnızca ölçer.
"""
import argparse

import joblib
import numpy as np
import pandas as pd

from rules import evaluate as rule_evaluate

from .features import prepare_model_features
from .splits import load_windows, split_windows
from .train import MODEL_PATH

STEP_SECONDS = 5
K_VALUES = (1, 2, 3)  # alarm için gereken ardışık pencere sayısı


def seconds(ts):
    """Zaman sütununu sayıya çevirir (sayısal ya da tarih olabilir)."""
    if pd.api.types.is_datetime64_any_dtype(ts):
        return (ts - ts.min()) / pd.Timedelta(seconds=1)
    return ts.astype(float)


def run_lengths(flags, times, gap_limit):
    """Ardışık (aralarında zaman boşluğu olmayan) True dizilerinin uzunlukları."""
    lengths, cur, prev_t = [], 0, None
    for flag, t in zip(flags, times):
        if flag:
            if cur and prev_t is not None and t - prev_t <= gap_limit:
                cur += 1
            else:
                if cur:
                    lengths.append(cur)
                cur = 1
        else:
            if cur:
                lengths.append(cur)
            cur = 0
        prev_t = t
    if cur:
        lengths.append(cur)
    return lengths


def episodes(flags, times, gap_limit):
    """Pencereleri zaman boşluğuna göre olaylara böler, her olay için bayrak listesi döndürür."""
    out, cur, prev_t = [], [], None
    for flag, t in zip(flags, times):
        if cur and t - prev_t > gap_limit:
            out.append(cur)
            cur = []
        cur.append(bool(flag))
        prev_t = t
    if cur:
        out.append(cur)
    return out


def first_alarm_index(flags, k):
    """k ardışık bayraktan ilkinin tamamlandığı pencerenin sırası (yoksa None)."""
    streak = 0
    for i, f in enumerate(flags):
        streak = streak + 1 if f else 0
        if streak >= k:
            return i
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", type=float, default=0.05, help="doğrulama normal pencerelerinde hedef FPR")
    args = ap.parse_args()

    df = load_windows()
    df = df.assign(t=seconds(df["_ts"]))
    parts = split_windows(df)
    model = joblib.load(MODEL_PATH)

    def ml_score(d):
        return model.decision_function(prepare_model_features(d))

    thr = float(np.quantile(ml_score(parts["val"]), args.target))
    test = parts["test"].sort_values(["device_id", "t"]).reset_index(drop=True)
    val = parts["val"]
    test = test.assign(ml=ml_score(test) < thr)
    test = test.assign(rule=[rule_evaluate(r)["hit"] for r in test.to_dict("records")])

    n_dev = df["device_id"].nunique()
    diffs = df.sort_values(["device_id", "t"]).groupby("device_id")["t"].diff().dropna()
    gap_limit = 1.5 * float(diffs[diffs > 0].median())
    is_attack = (test["label"] == "attack").to_numpy()
    normal, attack = test[~is_attack], test[is_attack]
    windows_per_day = (86400 / STEP_SECONDS) * n_dev

    minutes = len(normal) / n_dev * STEP_SECONDS / 60
    print(f"Hedef FPR {args.target:.3f} -> eşik {thr:.4f}")
    print(f"Test normal verisi: {len(normal)} pencere, cihaz başına yaklaşık {minutes:.1f} dakika")
    print("Not: günlük sayılar bu kısa süreden ölçeklenir, kaba tahmindir.\n")

    # 1) Yanlış alarmlar hangi cihazlarda toplanıyor?
    print("=== 1) ML yanlış alarmları cihaza göre (en çok 8 cihaz) ===")
    by_dev = normal.groupby("device_id")["ml"].agg(["size", "sum"]).rename(columns={"size": "pencere", "sum": "yanlış"})
    by_dev["oran"] = by_dev["yanlış"] / by_dev["pencere"]
    print(by_dev.sort_values("yanlış", ascending=False).head(8).to_string(formatters={"oran": "{:.1%}".format}))
    total_fp = int(normal["ml"].sum())
    print(f"Toplam yanlış alarm penceresi: {total_fp}\n")

    # 2) Ardışık pencere kuralı: olay bazında
    print("=== 2) Ardışık pencere kuralı (yalnız ML) ===")
    print(f"{'k':>2} {'yanlış alarm olayı':>19} {'olay/gün (20 cihaz)':>20} {'saldırı olayı yakalama':>23} {'ek gecikme (sn)':>16}")
    for k in K_VALUES:
        fp_events = 0
        for _, g in normal.groupby("device_id"):
            fp_events += sum(1 for n in run_lengths(g["ml"], g["t"], gap_limit) if n >= k)
        per_day = fp_events / len(normal) * windows_per_day
        caught, total, delays = 0, 0, []
        for _, g in attack.groupby(["device_id", "attack_type"]):
            for ep in episodes(g["ml"], g["t"], gap_limit):
                total += 1
                idx = first_alarm_index(ep, k)
                if idx is not None:
                    caught += 1
                    delays.append(idx * STEP_SECONDS)
        delay = f"{np.mean(delays):.1f}" if delays else "-"
        print(f"{k:>2} {fp_events:>19} {per_day:>20.0f} {caught:>13}/{total:<9} {delay:>16}")
    print("(ek gecikme: alarmın, saldırının ilk penceresinden kaç sn sonra verildiği)\n")

    # 3) Kural, ML ve hibrit karşılaştırması (pencere bazlı)
    print("=== 3) Yalnız kural / yalnız ML / hibrit (pencere bazlı) ===")
    r_n, m_n = normal["rule"].to_numpy(), normal["ml"].to_numpy()
    r_a, m_a = attack["rule"].to_numpy(), attack["ml"].to_numpy()
    policies = [
        ("Yalnız kural", r_n, r_a),
        ("Yalnız ML", m_n, m_a),
        ("Hibrit: kural VEYA ML (orta+yüksek)", r_n | m_n, r_a | m_a),
        ("Hibrit: kural VE ML (yalnız yüksek)", r_n & m_n, r_a & m_a),
    ]
    print(f"{'yöntem':<38} {'FPR':>8} {'duyarlılık':>11} {'yanlış alarm/gün':>17}")
    for name, fp_flags, tp_flags in policies:
        fpr, rec = fp_flags.mean(), tp_flags.mean()
        print(f"{name:<38} {fpr:>8.2%} {rec:>11.3f} {fpr * windows_per_day:>17.0f}")

    print("\nSaldırı türüne göre yakalama (kural / ML / hibrit VEYA):")
    print(f"{'tür':<20} {'toplam':>7} {'kural':>7} {'ML':>7} {'VEYA':>7}")
    for typ, g in attack.groupby("attack_type"):
        r, m = g["rule"].to_numpy(), g["ml"].to_numpy()
        print(f"{typ:<20} {len(g):>7} {r.mean():>7.3f} {m.mean():>7.3f} {(r | m).mean():>7.3f}")

    # 4) Kural eşiklerinin doğrulama normalinde yanlış alarmı (saldırıya bakmadan ayar için)
    val_rule = np.array([rule_evaluate(r)["hit"] for r in val.to_dict("records")])
    print(f"\nKural motoru doğrulama normalinde yanlış alarm: {int(val_rule.sum())}/{len(val_rule)} ({val_rule.mean():.2%})")

    # 5) Ardışık pencere kuralı DOĞRULAMA normalinde (k test verisine bakılarak seçildi;
    #    burada ondan bağımsız veriyle yanlış alarm olayı sayılır). Eşik bu veriden seçildiği için
    #    pencere bazlı FPR burada tanım gereği hedefe (--target) eşittir; olay sayısı ise bağımsızdır.
    #    Doğrulamada saldırı penceresi olmadığından yakalama oranı burada ölçülemez.
    val_s = val.sort_values(["device_id", "t"]).reset_index(drop=True)
    val_s = val_s.assign(ml=ml_score(val_s) < thr)
    val_minutes = len(val_s) / n_dev * STEP_SECONDS / 60
    print("\n=== 5) Ardışık pencere kuralı, doğrulama normalinde (bağımsız kontrol) ===")
    print(f"Doğrulama normal verisi: {len(val_s)} pencere, cihaz başına yaklaşık {val_minutes:.1f} dakika; "
          f"ML yanlış alarm penceresi {int(val_s['ml'].sum())} ({val_s['ml'].mean():.2%}, eşik buradan seçildi)")
    print(f"{'k':>2} {'yanlış alarm olayı':>19} {'olay/gün (20 cihaz)':>20} {'en uzun seri':>13}")
    for k in K_VALUES:
        fp_events, longest = 0, 0
        for _, g in val_s.groupby("device_id"):
            lengths = run_lengths(g["ml"], g["t"], gap_limit)
            fp_events += sum(1 for n in lengths if n >= k)
            longest = max([longest] + lengths)
        per_day = fp_events / len(val_s) * windows_per_day
        print(f"{k:>2} {fp_events:>19} {per_day:>20.0f} {longest:>13}")
    print("(saldırı penceresi yalnızca testte olduğu için burada yakalama ölçülmez)")


if __name__ == "__main__":
    main()
