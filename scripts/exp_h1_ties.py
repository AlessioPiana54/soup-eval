"""H1 - perche' ProM e PM4Py differiscono su aoe-small-1 (976 contro 984 archi, 150 coppie con event_couples diversi)?
Ipotesi di lavoro: eventi di uno stesso oggetto con lo STESSO timestamp, ordinati con regole di spareggio diverse.
Si ricostruisce l'OC-DFG dal file OCEL con quattro regole di spareggio e si confronta con il modello di ProM e con quello di PM4Py
(results/prom_model/<ds>.prom.json e .pm4py.json): per ogni regola, numero di archi con event_couples diversi dallo strumento.
Uso: .venv-bench/Scripts/python.exe -I scripts/exp_h1_ties.py <dataset> <file.json>   -> results/hyp/h1_ties_<dataset>.json"""
import collections, json, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
ds, path = sys.argv[1], sys.argv[2]
d = json.load(open(path, encoding="utf-8"))
otype = {o["id"]: o["type"] for o in d["objects"]}
ev = [(i, e["id"], e["type"], e["time"], [r["objectId"] for r in e["relationships"]]) for i, e in enumerate(d["events"])]
# eventi simultanei per oggetto
per_obj = collections.defaultdict(list)
for i, eid, act, t, objs in ev:
    for o in set(objs):
        per_obj[o].append((i, eid, act, t))
tied = sum(1 for o, l in per_obj.items() if len({t for *_, t in l}) < len(l))
RULES = {"timestamp, poi ordine nel file": lambda x: (x[3], x[0]), "timestamp, poi id evento (stringa)": lambda x: (x[3], x[1]),
         "timestamp, poi ordine inverso del file": lambda x: (x[3], -x[0]), "timestamp, poi nome attivita'": lambda x: (x[3], x[2])}


def build(rule):
    pairs = collections.defaultdict(set)  # (a, b, tipo) -> insieme di coppie di eventi
    for o, l in per_obj.items():
        s = sorted(l, key=rule)
        for x, y in zip(s, s[1:]):
            pairs[(x[2], y[2], otype[o])].add((x[1], y[1]))
    return {k: len(v) for k, v in pairs.items()}


def load(tool):
    m = json.load(open(R / "results/prom_model" / f"{ds}.{tool}.json", encoding="utf-8"))
    return {(e["source"], e["target"], e["object_type"]): e["event_couples"] for e in m["edges"]}


tools = {"prom": load("prom"), "pm4py": load("pm4py")}
res = {"dataset": ds, "oggetti_con_eventi_simultanei": tied, "oggetti": len(per_obj), "regole": {}}
for name, rule in RULES.items():
    mine = build(rule)
    res["regole"][name] = {"archi": len(mine)}
    for t, other in tools.items():
        keys = set(mine) | set(other)
        diff = sum(1 for k in keys if mine.get(k, 0) != other.get(k, 0))
        res["regole"][name][f"archi_diversi_da_{t}"] = diff
        res["regole"][name][f"identico_a_{t}"] = diff == 0
res["archi_prom"], res["archi_pm4py"] = len(tools["prom"]), len(tools["pm4py"])
json.dump(res, open(R / "results" / "hyp" / f"h1_ties_{ds}.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
print(json.dumps(res, ensure_ascii=False, indent=1))
