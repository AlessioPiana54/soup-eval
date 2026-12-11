"""Mette da parte (results/raw_interrotte) i file di risultato di celle interrotte: vuoti, oppure ufficiali con meno di 5 run valide.
Serve alla ripresa dopo un riavvio: mescolare run vecchie e nuove della stessa cella falserebbe la media. Le run di prova (dry run) non si toccano.
Uso: python scripts/pulisci_parziali.py [--da aaaammgg]"""
import argparse
import glob
import json
import os
import shutil
from pathlib import Path

R = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("--da", default="20261210")
a = ap.parse_args()
dest = R / "results" / "raw_interrotte"
dest.mkdir(parents=True, exist_ok=True)
for f in sorted(glob.glob(str(R / "results" / "raw" / "bench_*.jsonl"))):
    if os.path.basename(f).split("_", 1)[1][:8] < a.da:
        continue
    righe = [l for l in open(f, encoding="utf-8").read().splitlines() if l.strip()]
    if not righe:
        shutil.move(f, dest / os.path.basename(f)); print("vuoto ->", os.path.basename(f)); continue
    m = json.loads(righe[0])
    if m.get("type") != "meta" or m.get("dry_run"):
        continue
    valide = sum(1 for x in righe[1:] if '"type": "run"' in x and '"warmup": false' in x)
    if valide < 5 and m.get("mode") in ("cold", "warm") and "stress" not in m.get("variant", ""):
        shutil.move(f, dest / os.path.basename(f)); print(f"parziale ({valide} run) ->", m["variant"], m["dataset"], m["mode"])
