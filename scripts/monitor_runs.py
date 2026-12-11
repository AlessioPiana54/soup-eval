"""Monitor delle misure: stampa una riga ogni volta che finisce una run (una riga per run) in results/raw/bench_*.jsonl.
Uso: python -u scripts/monitor_runs.py [--since aaaammgg-hhmmss]   (fermare con Ctrl+C). Le righe gia' presenti all'avvio non vengono ripetute."""
import argparse, json, time
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "results" / "raw"
ap = argparse.ArgumentParser()
ap.add_argument("--since", default=time.strftime("%Y%m%d-%H%M%S"))
a = ap.parse_args()
visto: dict[str, int] = {}
meta: dict[str, dict] = {}
for f in RAW.glob("bench_*.jsonl"):  # stato iniziale: non ripetere quello che c'e' gia'
    visto[f.name] = len(f.read_text(encoding="utf-8").splitlines())
print("monitor attivo", flush=True)
while True:
    for f in sorted(RAW.glob("bench_*.jsonl")):
        righe = [x for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
        for r in righe[visto.get(f.name, 0):]:
            try:
                d = json.loads(r)
            except ValueError:
                continue
            if d.get("type") == "meta":
                meta[f.name] = d
                continue
            if d.get("type") != "run":
                continue
            m = meta.get(f.name) or json.loads(righe[0])
            ph = d.get("phases") or {}
            tempo = ph.get("aggregation_total") or ((ph.get("import", 0) + ph.get("ocean", 0)) or None)
            ram = ", ".join(f"{k.replace('eval-', '')} {v:.0f}" for k, v in (d.get("peak_mem_mib") or {}).items())
            esito = "OK" if d.get("ok") else "FALLITA " + (d.get("error") or "")[:80]
            tag = " [riscaldamento]" if d.get("warmup") else ""
            print(f"{m['variant']} {m['dataset']} {m['mode']} run {d.get('run')}{tag}: {esito}" + (f", tempo {tempo:.1f} s" if tempo else "") + (f", RAM MiB {ram}" if ram else ""), flush=True)
        visto[f.name] = len(righe)
    time.sleep(10)
