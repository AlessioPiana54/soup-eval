"""H3 - perche' SOUP Studio e' (poco) piu' veloce di PM4Py sull'OC-PN pur usando la stessa libreria?
Ipotesi del capitolo: (a) SOUP passa alla libreria dati gia' preparati (OCEL 'minimale' costruito da tabelle), PM4Py parte dall'oggetto completo
letto dal file; (b) conta la differenza fra un processo nuovo a ogni run (PM4Py nel banco) e un motore gia' avviato (SOUP).
Esperimento, in un SOLO processo: legge l'OCEL, poi chiama N volte discover_oc_petri_net (e discover_ocdfg) su due oggetti:
  full = quello di read_ocel2_json; minimal = costruito come fa SOUP (pm4py_ocpn/server/source.py: events[eid,act,time], objects[oid,type],
  relations[eid,act,time,oid,type], niente qualifier/o2o/attributi). Ordine configurabile (full-first o minimal-first) per separare
  l'effetto 'prima chiamata' dall'effetto 'tipo di oggetto'.
Uso: .venv-pm4py/Scripts/python.exe -I scripts/exp_h3_pm4py_inprocess.py <ocel.json> <order: full-first|minimal-first> <n_calls> <ocpn|ocdfg|both> <out.json>"""
import json, sys, time, warnings
warnings.filterwarnings("ignore")
import pm4py
from pm4py.objects.ocel.obj import OCEL

path, order, ncalls, what, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5]
t = time.perf_counter(); full = pm4py.read_ocel2_json(path); t_read = time.perf_counter() - t
ev, ob, rel = full.event_id_column, full.object_id_column, full.relations
act, ts, typ = full.event_activity, full.event_timestamp, full.object_type_column
minimal = OCEL(events=full.events[[ev, act, ts]].copy(), objects=full.objects[[ob, typ]].copy(),
               relations=full.relations[[ev, act, ts, ob, typ]].copy())
info = {"dataset": path, "order": order, "read_s": round(t_read, 3), "events": len(full.events), "relations": len(full.relations),
        "full_columns": {"events": list(full.events.columns), "objects": list(full.objects.columns), "relations": list(full.relations.columns)},
        "has_o2o": full.o2o is not None and len(full.o2o) > 0, "calls": []}
variants = [("full", full), ("minimal", minimal)] if order == "full-first" else [("minimal", minimal), ("full", full)]
fns = {"ocpn": [("ocpn", pm4py.discover_oc_petri_net)], "ocdfg": [("ocdfg", pm4py.discover_ocdfg)],
       "both": [("ocdfg", pm4py.discover_ocdfg), ("ocpn", pm4py.discover_oc_petri_net)]}[what]
for vname, o in variants:
    for fname, fn in fns:
        for i in range(1, ncalls + 1):
            s = time.perf_counter(); fn(o); d = time.perf_counter() - s
            info["calls"].append({"variant": vname, "fn": fname, "call": i, "s": round(d, 3)})
            print(json.dumps(info["calls"][-1]), flush=True)
json.dump(info, open(out, "w", encoding="utf-8"), indent=1)
