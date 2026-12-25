"""O4 tespit suresi olcumu (salt okunur; hicbir dosya yazmaz).

Kullanim (repo kokunden, API ayakta iken):
    python olc_tespit_suresi.py --since <epoch>

--since: olcume baslamadan once alinan epoch (PowerShell: [int][double]::Parse((Get-Date -UFormat %s)))
dataset/labels.csv'deki start_epoch >= since olan satirlar olculur.
Her saldiri icin: hedef cihazda start-1 sn ile bitis+10 sn arasindaki ilk medium/high olay.
Olay zamani saniye cozunurlukludur, olcum +-1 sn hassasiyettedir.
"""
import argparse
import csv
import json
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone

ap = argparse.ArgumentParser()
ap.add_argument("--since", type=float, required=True)
ap.add_argument("--api", default="http://localhost:8000")
ap.add_argument("--labels", default="dataset/labels.csv")
ap.add_argument("--limit", type=int, default=100)
args = ap.parse_args()


def to_epoch(ts):
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


with urllib.request.urlopen(f"{args.api}/api/events?risk=medium,high&limit={args.limit}", timeout=10) as r:
    data = json.load(r)
events = data if isinstance(data, list) else data.get("events", data.get("items", []))
if len(events) >= args.limit:
    print(f"UYARI: {len(events)} olay geldi, limit dolmus olabilir; --limit artirin.")

alarms = defaultdict(list)
for e in events:
    if e.get("risk_level") in ("medium", "high"):
        try:
            alarms[e["device_id"]].append((to_epoch(e["ts"]), e["risk_level"], e.get("attack_type")))
        except (KeyError, ValueError):
            pass
for v in alarms.values():
    v.sort()

rows = []
with open(args.labels, encoding="utf-8", newline="") as fh:
    for row in csv.DictReader(fh):
        if float(row["start_epoch"]) >= args.since:
            rows.append(row)

results = defaultdict(list)
print(f"{'tur':18} {'hedef':9} {'tespit(sn)':>10}  risk    tur-etiketi")
for row in rows:
    s, e = float(row["start_epoch"]), float(row["end_epoch"])
    hit = next((a for a in alarms.get(row["target"], []) if s - 1 <= a[0] <= e + 10), None)
    if hit:
        delay = max(0.0, hit[0] - s)
        results[row["attack_type"]].append(delay)
        print(f"{row['attack_type']:18} {row['target']:9} {delay:10.1f}  {hit[1]:7} {hit[2]}")
    else:
        results[row["attack_type"]].append(None)
        print(f"{row['attack_type']:18} {row['target']:9} {'YOK':>10}")

print("\nOzet (hedef <= 10 sn):")
print(f"{'tur':18} {'tur':>3} {'tespit':>6} {'ort':>6} {'min':>6} {'max':>6}  durum")
for t, vals in results.items():
    ok = [v for v in vals if v is not None]
    if ok:
        avg, mn, mx = sum(ok) / len(ok), min(ok), max(ok)
        status = "GECTI" if len(ok) == len(vals) and mx <= 10 else "KALDI"
        print(f"{t:18} {len(vals):3} {len(ok):6} {avg:6.1f} {mn:6.1f} {mx:6.1f}  {status}")
    else:
        print(f"{t:18} {len(vals):3} {0:6} {'-':>6} {'-':>6} {'-':>6}  KALDI")


