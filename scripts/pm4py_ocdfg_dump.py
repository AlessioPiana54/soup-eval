import json, sys, warnings
warnings.filterwarnings("ignore")
import pm4py

ocel = pm4py.read_ocel2_json(sys.argv[1])
d = pm4py.discover_ocdfg(ocel)
print("chiavi:", list(d.keys()), file=sys.stderr)
for k, v in d.items():
    print(" ", k, type(v).__name__, (list(v.keys())[:6] if isinstance(v, dict) else ""), file=sys.stderr)

edges = d["edges"]
print(" edges keys:", list(edges.keys()), file=sys.stderr)
res = {"activities": sorted(d["activities"]), "edges": []}
ec = edges.get("event_couples", {})
uo = edges.get("unique_objects", {})
to = edges.get("total_objects", {})
for ot, pairs in ec.items():
    for (a, b), couples in pairs.items():
        res["edges"].append({"source": a, "target": b, "object_type": ot, "event_couples": len(couples),
                             "unique_objects": len(uo.get(ot, {}).get((a, b), [])), "total_objects": len(to.get(ot, {}).get((a, b), [])) if isinstance(to.get(ot, {}).get((a, b), []), (list, set)) else to.get(ot, {}).get((a, b))})
sa = d.get("start_activities", {})
ea = d.get("end_activities", {})
def flat(x):
    out = {}
    ev = x.get("events", {}) if isinstance(x, dict) else {}
    for ot, acts in ev.items():
        out[ot] = {a: (len(v) if isinstance(v, (list, set)) else v) for a, v in acts.items()}
    return out
def flat_uo(x):
    out = {}
    uo_ = x.get("unique_objects", {}) if isinstance(x, dict) else {}
    for ot, acts in uo_.items():
        out[ot] = {a: (len(v) if isinstance(v, (list, set)) else v) for a, v in acts.items()}
    return out
res["start_activities_objects"] = flat_uo(sa)
res["end_activities_objects"] = flat_uo(ea)
res["start_activities_events"] = flat(sa)
res["end_activities_events"] = flat(ea)
json.dump(res, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("PM4PY ok edges=", len(res["edges"]), "activities=", len(res["activities"]))
