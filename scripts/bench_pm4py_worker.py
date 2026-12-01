"""Worker PM4Py (eseguito in un processo nuovo per ogni run): legge un OCEL 2.0 JSON e misura read / ocdfg / ocpn.
Stampa UNA riga JSON sull'ultima riga di stdout. Uso: python -I bench_pm4py_worker.py <file.json>"""
import json, sys, time, warnings
warnings.filterwarnings("ignore")
import pm4py

def t(f, *a):
    s = time.perf_counter(); r = f(*a); return r, time.perf_counter() - s

o, read = t(pm4py.read_ocel2_json, sys.argv[1])
_, dfg = t(pm4py.discover_ocdfg, o)
_, pn = t(pm4py.discover_oc_petri_net, o)
print(json.dumps({"read": round(read, 4), "ocdfg": round(dfg, 4), "ocpn": round(pn, 4)}))
