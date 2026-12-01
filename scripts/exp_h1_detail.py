"""H1 - dettaglio delle differenze fra il modello di ProM e l'OC-DFG di PM4Py (dai json prodotti da prom_vs_pm4py.py in results/prom_model/).
Uso: .venv-bench/Scripts/python.exe -I scripts/exp_h1_detail.py <dataset> ...  (scrive results/hyp/h1_detail_<dataset>.json)"""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
for ds in sys.argv[1:]:
    P = json.load(open(R / "results/prom_model" / f"{ds}.prom.json", encoding="utf-8")); M = json.load(open(R / "results/prom_model" / f"{ds}.pm4py.json", encoding="utf-8"))
    key = lambda e: (e["source"], e["target"], e["object_type"])
    pe = {key(e): e for e in P["edges"]}; me = {key(e): e for e in M["edges"]}
    common = set(pe) & set(me)
    diff = sorted(((k, pe[k]["event_couples"], me[k]["event_couples"]) for k in common if pe[k]["event_couples"] != me[k]["event_couples"]), key=lambda x: -abs(x[1] - x[2]))
    res = {"dataset": ds, "eventi": P.get("n_events"), "archi_prom": len(pe), "archi_pm4py": len(me),
           "solo_prom": sorted(map(list, set(pe) - set(me)))[:50], "solo_pm4py": sorted(map(list, set(me) - set(pe)))[:50],
           "n_event_couples_diversi": len(diff), "somma_event_couples_prom": sum(e["event_couples"] for e in P["edges"]), "somma_event_couples_pm4py": sum(e["event_couples"] for e in M["edges"]),
           "diff_massime": [{"arco": list(k), "prom": a, "pm4py": b} for k, a, b in diff[:20]]}
    json.dump(res, open(R / "results/hyp" / f"h1_detail_{ds}.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(ds, {k: v for k, v in res.items() if not isinstance(v, list)}, flush=True)
