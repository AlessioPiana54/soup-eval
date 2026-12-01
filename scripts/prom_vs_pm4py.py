"""Esporta il modello di ProM (AnnotatedModel di oc_pm_discovery) e l'OC-DFG di PM4Py per gli stessi log e li confronta arco per arco.
Uso: .venv-bench/Scripts/python.exe -I scripts/prom_vs_pm4py.py p2p hospital ...  (scrive results/prom_model/*.json)"""
import json, subprocess, sys, os
from pathlib import Path
R = Path(__file__).resolve().parent.parent
OUT = R / "results" / "prom_model"
OUT.mkdir(parents=True, exist_ok=True)
BASH = "C:/Program Files/Git/bin/bash.exe"
PYP = str(R / ".venv-pm4py" / "Scripts" / "python.exe")
DUMP = str(R / "scripts" / "pm4py_ocdfg_dump.py")
env = dict(os.environ, PATH=r"C:\Program Files\Graphviz\bin;" + os.environ["PATH"])

def find(ds):
    # (corretto 2026-11-30: prima 'aoe-medium-100' veniva risolto nel file di aoe-small-1)
    aoe = {"aoe-small-1": "aoe_small_1_match.json", "aoe-medium-100": "aoe_medium_100_matches.json"}
    cands = [R / "datasets" / "converted" / f"{ds}.json", R / "datasets" / "synthetic" / f"{ds}.json"]
    if ds in aoe:
        cands.append(R / "datasets/raw/zenodo/age-of-empires" / aoe[ds])
    for c in cands:
        if c.exists():
            return c
    raise SystemExit("manca " + ds)

rows = []
for ds in sys.argv[1:]:
    f = find(ds)
    pj, mj = OUT / f"{ds}.prom.json", OUT / f"{ds}.pm4py.json"
    r = subprocess.run([BASH, (R / "tools/scripts/prom_export.sh").as_posix(), f.as_posix(), pj.as_posix(), os.environ.get("PROM_XMX", "8G")], capture_output=True, text=True, env=env)
    if r.returncode != 0:
        print(ds, "PROM ERRORE", r.stderr[-300:]); continue
    r = subprocess.run([PYP, "-I", DUMP, str(f), str(mj)], capture_output=True, text=True, env=env)
    if r.returncode != 0:
        print(ds, "PM4PY ERRORE", r.stderr[-300:]); continue
    P = json.load(open(pj, encoding="utf-8")); M = json.load(open(mj, encoding="utf-8"))
    key = lambda e: (e["source"], e["target"], e["object_type"])
    pe = {key(e): e for e in P["edges"]}
    me = {key(e): e for e in M["edges"]}
    only_p = set(pe) - set(me); only_m = set(me) - set(pe)
    common = set(pe) & set(me)
    d_ec = sum(1 for k in common if pe[k]["event_couples"] != me[k]["event_couples"])
    d_uo = sum(1 for k in common if pe[k]["unique_objects"] != me[k]["unique_objects"])
    d_to = sum(1 for k in common if pe[k]["total_objects"] != me[k]["total_objects"])
    acts_eq = sorted(P["activities"]) == sorted(M["activities"])
    # attivita' iniziali/finali (numero di oggetti per tipo e attivita')
    def sa(x): return {ot: dict(v) for ot, v in x.items()}
    start_eq = sa(P["start_activities"]) == sa({ot: {a: n for a, n in v.items()} for ot, v in M["start_activities_events"].items()})
    end_eq = sa(P["end_activities"]) == sa({ot: {a: n for a, n in v.items()} for ot, v in M["end_activities_events"].items()})
    rows.append((ds, P["n_events"], len(pe), len(me), len(only_p), len(only_m), len(common), d_ec, d_uo, d_to, acts_eq, start_eq, end_eq))
    print(f"{ds}: archi ProM {len(pe)} PM4Py {len(me)} | solo ProM {len(only_p)} solo PM4Py {len(only_m)} | in comune {len(common)} con event_couples diversi {d_ec}, unique_objects diversi {d_uo}, total_objects diversi {d_to} | attivita' uguali {acts_eq} | start uguali {start_eq} end uguali {end_eq}")
json.dump(rows, open(OUT / "confronto.json", "w"), indent=1)
