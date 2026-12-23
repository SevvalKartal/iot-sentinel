"""#36: yanlış alarmları OLAY bazında sayar, kural + ML hibritini aynı test setinde ölçer.

Çalıştırma (depo kökünden):
    python -m ml.analyze                 # varsayılan hedef FPR = 0.05
    python -m ml.analyze --target 0.04   # başka hedef FPR dene

Bölüm 5, hem eşikten hem k'den bağımsız bir kontroldür: doğrulama normali her
cihazda zamana göre ikiye bölünür, eşik ilk yarıdan seçilir, yanlış alarm olayları
ikinci yarıda sayılır.

Pencere adımı ve olayları ayıran boşluk sınırı veriden ölçülür (cihaz başına);
gecikmeler gerçek zaman damgalarından hesaplanır.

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

EXPECTED_STEP = 5.0  # collector --step varsayılanı; veriden ölçülen adım bununla karşılaştırılır
PURGE = 2  # doğrulamanın iki yarısı arasında atılan komşu pencere (splits.py ile aynı mantık)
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
    """Pencereleri zaman boşluğuna göre olaylara böler; her olay için (bayraklar, zamanlar) döndürür."""
    out, cur, cur_t, prev_t = [], [], [], None
    for flag, t in zip(flags, times):
        if cur and t - prev_t > gap_limit:
            out.append((cur, cur_t))
            cur, cur_t = [], []
        cur.append(bool(flag))
        cur_t.append(float(t))
        prev_t = t
    if cur:
        out.append((cur, cur_t))
    return out


def device_steps(df):
    """Cihaz başına pencere adımı: ardışık pencereler arası pozitif farkların medyanı."""
    steps = {}
    for dev, g in df.sort_values(["device_id", "t"]).groupby("device_id"):
        d = g["t"].diff().dropna()
        d = d[d > 0]
        if len(d):
            steps[dev] = float(d.median())
    return steps


def count_events(frame, flag_col, gap_of, k):
    """k veya daha uzun ardışık bayrak serisi sayısı ve en uzun seri."""
    events, longest = 0, 0
    for dev, g in frame.groupby("device_id"):
        lengths = run_lengths(g[flag_col], g["t"], gap_of(dev))
        events += sum(1 for n in lengths if n >= k)
        longest = max([longest] + lengths)
    return events, longest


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
    steps = device_steps(df[df["label"] == "normal"])
    step = float(np.median(list(steps.values())))
    gap_of = lambda dev: 1.5 * steps.get(dev, step)  # cihaz başına boşluk sınırı
    is_attack = (test["label"] == "attack").to_numpy()
    normal, attack = test[~is_attack], test[is_attack]
    windows_per_day = (86400 / step) * n_dev

    minutes = len(normal) / n_dev * step / 60
    print(f"Hedef FPR {args.target:.3f} -> eşik {thr:.4f}")
    lo, hi = min(steps.values()), max(steps.values())
    print(f"Pencere adımı (veriden, cihaz başına medyan): {step:.2f} sn, cihazlar arası {lo:.2f}-{hi:.2f} sn"
          + ("" if abs(step - EXPECTED_STEP) < 0.5 else f"  UYARI: beklenen {EXPECTED_STEP:g} sn değil"))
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
        fp_events, _ = count_events(normal, "ml", gap_of, k)
        per_day = fp_events / len(normal) * windows_per_day
        caught, total, delays = 0, 0, []
        for (dev, _), g in attack.groupby(["device_id", "attack_type"]):
            for flags, times in episodes(g["ml"], g["t"], gap_of(dev)):
                total += 1
                idx = first_alarm_index(flags, k)
                if idx is not None:
                    caught += 1
                    delays.append(times[idx] - times[0])  # gerçek zaman damgalarından
        delay = f"{np.mean(delays):.1f}" if delays else "-"
        print(f"{k:>2} {fp_events:>19} {per_day:>20.0f} {caught:>13}/{total:<9} {delay:>16}")
    print("(ek gecikme: alarmın, saldırının ilk penceresinden kaç sn sonra verildiği; zaman damgalarından, ortalama)\n")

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
    print(f"{'yöntem':<38} {'FPR':>8} {'duyarlılık':>11} {'yanlış pencere/gün':>19}")
    for name, fp_flags, tp_flags in policies:
        fpr, rec = fp_flags.mean(), tp_flags.mean()
        print(f"{name:<38} {fpr:>8.2%} {rec:>11.3f} {fpr * windows_per_day:>19.0f}")
    print("(pencere bazlı: olay değil, yanlış alarm PENCERESİ sayısı/gün; olay sayısı için bölüm 2)")

    print("\nSaldırı türüne göre yakalama (kural / ML / hibrit VEYA):")
    print(f"{'tür':<20} {'toplam':>7} {'kural':>7} {'ML':>7} {'VEYA':>7}")
    for typ, g in attack.groupby("attack_type"):
        r, m = g["rule"].to_numpy(), g["ml"].to_numpy()
        print(f"{typ:<20} {len(g):>7} {r.mean():>7.3f} {m.mean():>7.3f} {(r | m).mean():>7.3f}")

    # 4) Kural eşiklerinin doğrulama normalinde yanlış alarmı (saldırıya bakmadan ayar için)
    val_rule = np.array([rule_evaluate(r)["hit"] for r in val.to_dict("records")])
    print(f"\nKural motoru doğrulama normalinde yanlış alarm: {int(val_rule.sum())}/{len(val_rule)} ({val_rule.mean():.2%})")

    # 5) Bağımsız kontrol: doğrulama normali her cihazda zamana göre ikiye bölünür.
    #    Eşik İLK yarıdan seçilir, yanlış alarm olayları İKİNCİ yarıda sayılır: sayım,
    #    ne eşiğin seçildiği veriyle ne de k'nin seçildiği test verisiyle aynıdır.
    #    Doğrulamada saldırı penceresi olmadığından yakalama burada ölçülemez.
    first, second = [], []
    for _, g in val.sort_values(["device_id", "t"]).groupby("device_id"):
        h = len(g) // 2
        first.append(g.iloc[: max(h - PURGE, 0)])
        second.append(g.iloc[h + PURGE:])
    v1, v2 = pd.concat(first), pd.concat(second)
    thr_v = float(np.quantile(ml_score(v1), args.target))
    v2 = v2.assign(ml=ml_score(v2) < thr_v)
    v2_minutes = len(v2) / n_dev * step / 60
    print("\n=== 5) Bağımsız kontrol: doğrulama normali ikiye bölündü ===")
    print(f"Eşik ilk yarıdan ({len(v1)} pencere): {thr_v:.4f} (tam doğrulamadan: {thr:.4f})")
    print(f"Sayım ikinci yarıda: {len(v2)} pencere, cihaz başına yaklaşık {v2_minutes:.1f} dakika; "
          f"ML yanlış alarm penceresi {int(v2['ml'].sum())} (FPR {v2['ml'].mean():.2%})")
    print(f"{'k':>2} {'yanlış alarm olayı':>19} {'olay/gün (20 cihaz)':>20} {'en uzun seri':>13}")
    for k in K_VALUES:
        ev, longest = count_events(v2, "ml", gap_of, k)
        per_day = ev / len(v2) * windows_per_day if len(v2) else 0
        print(f"{k:>2} {ev:>19} {per_day:>20.0f} {longest:>13}")

    # Karşılaştırma (bağımsız DEĞİL): aynı kural, eşiğin seçildiği tam doğrulama normalinde.
    # Raporda (tests/sonuclar.md §7) karşılaştırma olarak verilen sayılar buradan gelir.
    val_full = val.sort_values(["device_id", "t"]).reset_index(drop=True)
    val_full = val_full.assign(ml=ml_score(val_full) < thr)
    print(f"\nKarşılaştırma (bağımsız değil): tam doğrulama normali, eşik bu veriden seçildi "
          f"({len(val_full)} pencere; ML yanlış alarm penceresi {int(val_full['ml'].sum())}, "
          f"FPR {val_full['ml'].mean():.2%})")
    print(f"{'k':>2} {'yanlış alarm olayı':>19} {'olay/gün (20 cihaz)':>20} {'en uzun seri':>13}")
    for k in K_VALUES:
        ev, longest = count_events(val_full, "ml", gap_of, k)
        per_day = ev / len(val_full) * windows_per_day if len(val_full) else 0
        print(f"{k:>2} {ev:>19} {per_day:>20.0f} {longest:>13}")
    print("(saldırı penceresi yalnızca testte olduğu için burada yakalama ölçülmez)")


if __name__ == "__main__":
    main()
