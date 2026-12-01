"""H2 (parte 3) - ProM su aoe-medium-100 (300 s di scoperta contro 45 di SOUP Studio): e' la pressione del garbage collector?
Esegue ProM (-Xmx16G, come le misure) con il log del GC e calcola il tempo totale di pausa GC contro la durata del plugin.
Uso: .venv-bench/Scripts/python.exe -I scripts/exp_h2_gc.py <dataset> [Xmx]   (scrive results/hyp/h2_gc_<dataset>.json)"""
import json, re, subprocess, sys, time
from pathlib import Path
R = Path(__file__).resolve().parent.parent
BASH = "C:/Program Files/Git/bin/bash.exe"
ds = sys.argv[1]; xmx = sys.argv[2] if len(sys.argv) > 2 else "16G"
cands = [R / "datasets/converted" / f"{ds}.json", R / "datasets/synthetic" / f"{ds}.json", R / "datasets/raw/zenodo/age-of-empires/aoe_medium_100_matches.json"]
f = next(c for c in cands if c.exists() and (ds != "aoe-medium-100" or "aoe" in c.name))
scr = R / "tools/scripts/gen" / f"gc_{ds}.txt"
scr.write_text(f'log = import_ocel_2_0_from_json("{f.as_posix()}");\nmodel = oc_pm_discovery(log);\n', encoding="utf-8")
gclog = R / "results" / "hyp" / f"h2_gc_{ds}.gc.log"
gclog.parent.mkdir(parents=True, exist_ok=True)
t0 = time.perf_counter()
p = subprocess.run([BASH, (R / "tools/scripts/prom_run_gc.sh").as_posix(), scr.as_posix(), xmx, gclog.as_posix()], capture_output=True, text=True, encoding="utf-8", errors="replace")
wall = time.perf_counter() - t0
out = p.stdout + p.stderr
plug = {m.group(1): int(m.group(2)) / 1000 for m in re.finditer(r"End plug-in (.+?), took (\d+) milliseconds", out)}
txt = gclog.read_text(encoding="utf-8", errors="replace")
pauses = [float(m.group(1)) for m in re.finditer(r"real=([\d.]+) secs", txt)]
full = len(re.findall(r"Full GC", txt)); young = len(re.findall(r"\[GC \(", txt)) or len(re.findall(r"\[GC", txt)) - full
disc = plug.get("OC-PM Discovery")
res = {"dataset": ds, "xmx": xmx, "wall_s": round(wall, 1), "plugin_s": plug, "gc_pause_total_s": round(sum(pauses), 2), "gc_events": len(pauses), "full_gc": full,
       "gc_share_of_discovery": round(sum(pauses) / disc, 4) if disc else None, "ok": disc is not None}
print(json.dumps(res, ensure_ascii=False), flush=True)
json.dump(res, open(R / "results" / "hyp" / f"h2_gc_{ds}.json", "w", encoding="utf-8"), indent=1)
