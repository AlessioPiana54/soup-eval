"""H2 (parte 1) - verifica i conteggi citati nel capitolo per aoe-medium-100 (482 tipi di evento, 27 tipi di oggetto, ~300.000 relazioni)
e per o2c (22 e 9), piu' gli altri dataset, direttamente dai file OCEL 2.0 JSON. Scrive results/hyp/h2_structure.json.
Uso: .venv-bench/Scripts/python.exe -I scripts/exp_h2_structure.py"""
import json
from pathlib import Path
R = Path(__file__).resolve().parent.parent
FILES = {"aoe-small-1": R / "datasets/raw/zenodo/age-of-empires/aoe_small_1_match.json",
         "aoe-medium-100": R / "datasets/raw/zenodo/age-of-empires/aoe_medium_100_matches.json"}
for n in ["p2p", "hospital", "hiring", "order-management", "o2c"]:
    FILES[n] = R / "datasets/converted" / f"{n}.json"
for n in ["o2c_10k", "o2c_100k"]:
    FILES[n] = R / "datasets/synthetic" / f"{n}.json"
out = {}
for name, f in FILES.items():
    d = json.load(open(f, encoding="utf-8"))
    ev = d["events"]
    used_et = {e["type"] for e in ev}
    rel_eo = sum(len(e.get("relationships", [])) for e in ev)
    rel_oo = sum(len(o.get("relationships", [])) for o in d["objects"])
    out[name] = {"eventi": len(ev), "oggetti": len(d["objects"]), "tipi_evento_dichiarati": len(d["eventTypes"]), "tipi_evento_usati": len(used_et),
                 "tipi_oggetto": len(d["objectTypes"]), "relazioni_evento_oggetto": rel_eo, "relazioni_oggetto_oggetto": rel_oo,
                 "relazioni_per_evento": round(rel_eo / max(1, len(ev)), 2)}
    print(name, out[name], flush=True)
(R / "results" / "hyp").mkdir(exist_ok=True, parents=True)
json.dump(out, open(R / "results" / "hyp" / "h2_structure.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
