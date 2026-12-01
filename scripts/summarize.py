#!/usr/bin/env python
"""Riassume results/raw/bench_*.jsonl (esclusi i sottocartelle aborted*/superseded*) in:
  results/tables/summary.md  : tempi per fase (mediana, min, max, n), picco memoria per container, run falliti
  results/tables/runs.csv    : TUTTE le run (anche warm-up e fallite) con tempi per fase e picco per container
Esclude i dry run salvo --include-dry. Uso: .venv-bench/Scripts/python.exe scripts/summarize.py [--include-dry]"""
import csv, glob, json, statistics, sys
from collections import defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
inc = "--include-dry" in sys.argv
groups = defaultdict(list); mem = defaultdict(list); fails = defaultdict(int)
cont = defaultdict(list)  # (variante, dataset, modalita', container) -> picchi per run
allrows = []; phase_cols = []; cont_cols = []
for f in sorted(glob.glob(str(ROOT / "results/raw/bench_*.jsonl"))):
    rows = [json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]
    if not rows:  # file vuoto o ancora in scrittura da una misura in corso
        continue
    meta = rows[0]
    if meta.get("dry_run") and not inc:
        continue
    var = meta.get("variant", meta["tool"])
    for r in rows[1:]:
        pm = r.get("peak_mem_mib") or {}
        ph_ = r.get("phases") or {}
        if meta.get("tool") == "ocean" and "step_5" in ph_ and "step_6" in ph_:  # ocean-lib: TOTAL (step_5) contiene gia' i passi; aggregazione = TOTAL + RELATIONSHIPS
            r["phases"] = dict(ph_, aggregation_total=round(ph_["step_5"] + ph_["step_6"], 4))
        rss = r.get("peak_rss_mib") if r.get("peak_rss_mib") is not None else r.get("peak_rss_client_mib")  # ocean-lib: processo client
        rec = {"run_id": meta["run_id"], "variante": var, "dataset": meta["dataset"], "modalita": meta["mode"], "run": r.get("run"),
               "warmup": bool(r.get("warmup")), "ok": bool(r.get("ok")), "ts_inizio": r.get("ts"), "errore": r.get("error", "")}
        for ph, v in (r.get("phases") or {}).items():
            rec["fase_" + ph + "_s"] = v
            if "fase_" + ph + "_s" not in phase_cols: phase_cols.append("fase_" + ph + "_s")
        for c, v in pm.items():
            rec["picco_" + c + "_MiB"] = v
            if "picco_" + c + "_MiB" not in cont_cols: cont_cols.append("picco_" + c + "_MiB")
        if rss is not None:
            rec["picco_processo_RSS_MiB"] = rss
            if "picco_processo_RSS_MiB" not in cont_cols: cont_cols.append("picco_processo_RSS_MiB")
        allrows.append(rec)
        if r.get("warmup"):
            continue
        key = (var, meta["dataset"], meta["mode"])
        if not r.get("ok"):
            fails[key] += 1; continue
        for ph, v in r["phases"].items():
            groups[key + (ph,)].append(v)
        if pm: mem[key].append(sum(pm.values()))
        elif rss: mem[key].append(rss)
        for c, v in pm.items():
            cont[key + (c,)].append(v)
        if rss is not None:
            cont[key + ("processo (RSS)",)].append(rss)
lines = ["# Riepilogo misure (secondi; mediana [min-max], n run)", "", "| Strumento | Dataset | Modalità | Fase | Mediana | Min | Max | n |", "|---|---|---|---|---|---|---|---|"]
for (tool, ds, mode, ph), v in sorted(groups.items()):
    lines.append(f"| {tool} | {ds} | {mode} | {ph} | {statistics.median(v):.3f} | {min(v):.3f} | {max(v):.3f} | {len(v)} |")
lines += ["", "## Picco di memoria per container (MiB; mediana e massimo dei picchi di ciascuna run)", "", "| Strumento | Dataset | Modalità | Container | Mediana | Max | n |", "|---|---|---|---|---|---|---|"]
for (tool, ds, mode, c), v in sorted(cont.items()):
    lines.append(f"| {tool} | {ds} | {mode} | {c} | {statistics.median(v):.0f} | {max(v):.0f} | {len(v)} |")
lines += ["", "## Picco di memoria totale (MiB, somma dei container o RSS del processo; mediana)", "", "| Strumento | Dataset | Modalità | Picco MiB | n |", "|---|---|---|---|---|"]
for (tool, ds, mode), v in sorted(mem.items()):
    lines.append(f"| {tool} | {ds} | {mode} | {statistics.median(v):.0f} | {len(v)} |")
if fails:
    lines += ["", "## Run falliti", ""] + [f"- {k}: {n}" for k, n in sorted(fails.items())]
out = ROOT / "results/tables/summary.md"; out.parent.mkdir(parents=True, exist_ok=True)
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
cols = ["run_id", "variante", "dataset", "modalita", "run", "warmup", "ok", "ts_inizio"] + phase_cols + cont_cols + ["errore"]
with (ROOT / "results/tables/runs.csv").open("w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=cols); w.writeheader(); w.writerows(allrows)
print(f"{len(groups)} gruppi fase, {len(allrows)} run in runs.csv")
