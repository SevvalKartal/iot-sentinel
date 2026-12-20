"""Uctan uca gecikme olcumu: saldiri baslangici -> API'de ilk flood olayi.

Kullanim (docker compose up calisirken, stack acildiktan en az 1 dk sonra):
    py docs/measure_latency.py --trials 10

Her denemede `python -m attacks.flood --no-label` calistirilir (labels.csv'ye
yazmaz). API her 0.2 sn'de sorgulanir; hedef cihaz icin ilk yeni 'flood' olayinin
gorulme zamani olculur.

Baslangic (t0): flood scriptinin 'basladi' satirini yazdigi an.
Bitis   (t1): API yanitinda yeni flood olayinin ilk gorundugu an.
Ayni makinenin saati kullanildigi icin UTC donusumu gerekmez.

Guvenlik kontrolleri (olcumu bozan ortam sorunlarini ayiklar):
  * Her denemeden once decision'in yeni olay urettigi dogrulanir; uretmiyorsa
    deneme yapilmaz (isinma / durmus servis).
  * Deneme sirasinda sorgu dongusu beklenenden uzun takilirsa (bilgisayar
    uykuya/bekleme moduna girdi, API cok yavasladi) deneme GECERSIZ sayilir ve
    istatistige girmez; listede ayrica gosterilir.
Olcumu sarj kabloyla ve uyku/ekran kapanmasi kapali yapin.

Not: olcum "mesaj yayini -> API'de gorunur" suresidir. Panelin yenileme araligi
buna eklenir.
"""
import argparse
import csv
import json
import os
import random
import statistics
import subprocess
import sys
import threading
import time
import urllib.request

STALL_GAP_S = 2.0   # sorgu dongusunde bundan uzun bosluk = takilma


def fetch_events(base):
    with urllib.request.urlopen(base + "/api/events", timeout=3) as r:
        data = json.loads(r.read().decode("utf-8"))
    if isinstance(data, dict):
        for key in ("events", "items", "value", "data"):
            if isinstance(data.get(key), list):
                return data[key]
        return []
    return data


def max_id(events):
    return max((e.get("id", 0) for e in events), default=0)


def wait_alive(api, timeout):
    """Decision yeni olay uretiyor mu? (id artisini bekler)"""
    try:
        base = max_id(fetch_events(api))
    except Exception:
        return False
    end = time.time() + timeout
    while time.time() < end:
        time.sleep(0.5)
        try:
            if max_id(fetch_events(api)) > base:
                return True
        except Exception:
            pass
    return False


def run_trial(args, repo):
    base_id = max_id(fetch_events(args.api))
    cmd = [sys.executable, "-u", "-m", "attacks.flood",
           "--target", args.target, "--duration", str(args.duration), "--no-label"]
    proc = subprocess.Popen(cmd, cwd=repo, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    t_popen = time.time()

    started = {}

    def reader():
        for line in proc.stdout:
            if "basladi" in line and "t" not in started:
                started["t"] = time.time()

    threading.Thread(target=reader, daemon=True).start()

    wait_until = time.time() + 5
    while "t" not in started and time.time() < wait_until and proc.poll() is None:
        time.sleep(0.01)
    t0 = started.get("t", t_popen)

    found = None
    stalled = False
    prev = time.time()
    while time.time() < t0 + args.timeout:
        now = time.time()
        if now - prev > STALL_GAP_S:
            stalled = True
        prev = now
        try:
            events = fetch_events(args.api)
        except Exception:
            time.sleep(0.2)
            continue
        for e in sorted(events, key=lambda e: e.get("id", 0)):
            if (e.get("id", 0) > base_id and e.get("device_id") == args.target
                    and e.get("attack_type") == "flood"):
                found = (time.time(), e)
                break
        if found:
            break
        time.sleep(0.2)
    if time.time() - prev > STALL_GAP_S:
        stalled = True

    try:
        proc.wait(timeout=args.duration + 30)
    except subprocess.TimeoutExpired:
        proc.kill()

    if not found:
        return {"durum": "alarm_yok" if not stalled else "gecersiz_takilma",
                "gecikme_sn": "", "olay_ts": "", "risk": "", "mesaj": ""}
    t1, ev = found
    return {"durum": "gecersiz_takilma" if stalled else "gecerli",
            "gecikme_sn": round(t1 - t0, 2), "olay_ts": ev.get("ts"),
            "risk": ev.get("risk_level"), "mesaj": ev.get("message")}


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", default="http://localhost:8000")
    ap.add_argument("--target", default="temp-01")
    ap.add_argument("--trials", type=int, default=5)
    ap.add_argument("--duration", type=int, default=15, help="her saldiri suresi (sn)")
    ap.add_argument("--cooldown", type=int, default=25,
                    help="denemeler arasi bekleme (sn); pencerelerin normale donmesi icin")
    ap.add_argument("--timeout", type=int, default=20, help="alarm icin azami bekleme (sn)")
    ap.add_argument("--alive-timeout", type=int, default=20,
                    help="deneme oncesi canlilik kontrolu icin azami bekleme (sn)")
    ap.add_argument("--phase", type=float, default=5.0,
                    help="rastgele faz gecikmesi ust siniri (sn); karar adimi kadar")
    ap.add_argument("--repo", default=os.path.dirname(here), help="repo koku")
    ap.add_argument("--out", default=os.path.join(
        here, "gecikme_%s.csv" % time.strftime("%Y%m%d_%H%M%S")))
    args = ap.parse_args()

    try:
        fetch_events(args.api)
    except Exception as exc:
        sys.exit("API'ye ulasilamadi (%s). docker compose up calisiyor mu?" % exc)

    rows = []
    for i in range(1, args.trials + 1):
        if not wait_alive(args.api, args.alive_timeout):
            print("deneme %d: ATLANDI - %d sn icinde yeni olay gelmedi (decision calisiyor mu?)"
                  % (i, args.alive_timeout))
            rows.append({"deneme": i, "durum": "atlandi_canli_degil", "gecikme_sn": "",
                         "olay_ts": "", "risk": "", "mesaj": ""})
        else:
            # Canlilik kontrolu bir turun hemen ardindan doner; saldiriyi pencere
            # sinirina gore farkli fazlarda baslatmak icin rastgele bekle.
            time.sleep(random.uniform(0, args.phase))
            res = run_trial(args, args.repo)
            res["deneme"] = i
            rows.append(res)
            if res["durum"] == "gecerli":
                print("deneme %d: %.2f sn  (olay ts=%s, risk=%s)"
                      % (i, res["gecikme_sn"], res["olay_ts"], res["risk"]))
            elif res["durum"] == "gecersiz_takilma":
                extra = (" (%.2f sn)" % res["gecikme_sn"]) if res["gecikme_sn"] != "" else ""
                print("deneme %d: GECERSIZ%s - sorgu dongusu takildi "
                      "(uyku / yavaslama), istatistige girmedi" % (i, extra))
            else:
                print("deneme %d: alarm %d sn icinde gorulmedi" % (i, args.timeout))
        if i < args.trials:
            time.sleep(args.cooldown)

    vals = [r["gecikme_sn"] for r in rows if r["durum"] == "gecerli"]
    bad = [r["deneme"] for r in rows if r["durum"] != "gecerli"]

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["deneme", "durum", "gecikme_sn", "olay_ts", "risk", "mesaj"])
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["deneme"]))

    print()
    print("gecerli olcum: %d / %d" % (len(vals), args.trials))
    if bad:
        print("gecersiz / atlanan / alarmsiz denemeler: %s" % bad)
    if vals:
        print("en kucuk     : %.2f sn" % min(vals))
        print("medyan       : %.2f sn" % statistics.median(vals))
        print("ortalama     : %.2f sn" % statistics.mean(vals))
        print("en buyuk     : %.2f sn" % max(vals))
        print("hedef (ortalama <= 5 sn): %s" % ("SAGLANDI" if statistics.mean(vals) <= 5 else "SAGLANMADI"))
        print("en kotu durum: %.2f sn (%d / %d deneme <= 5 sn)" % (max(vals), sum(v <= 5 for v in vals), len(vals)))    
    else:
        print("Gecerli olcum alinamadi.")
    print("sonuclar: %s" % args.out)


if __name__ == "__main__":
    main()
