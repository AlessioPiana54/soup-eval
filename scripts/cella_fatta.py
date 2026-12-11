"""Stato di una cella della serie (variante, dataset, modalita'): conta le run ufficiali (non di prova, non di riscaldamento).
Uso: python cella_fatta.py <variante> <dataset> <modo>   -> exit 0 = da fare, 10 = completa e riuscita, 11 = completa ma fallita (>= 5 run)"""
import glob, json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
v, ds, mo = sys.argv[1:4]
ok = ko = 0
for f in glob.glob(str(R / "results" / "raw" / "bench_*.jsonl")):
    L = [json.loads(x) for x in open(f, encoding="utf-8") if x.strip()]
    if not L or L[0].get("type") != "meta" or L[0].get("dry_run"):
        continue
    m = L[0]
    if m["variant"] != v or m["dataset"] != ds or m["mode"] != mo:
        continue
    for r in L[1:]:
        if r.get("type") == "run" and not r.get("warmup"):
            ok += bool(r.get("ok")); ko += not r.get("ok")
print(f"{v} {ds} {mo}: {ok} ok, {ko} fallite")
sys.exit(0 if ok + ko < 5 else (10 if ko == 0 else 11))
