"""Worker PM4Py per la prova di rottura: come bench_pm4py_worker.py ma stampa ogni fase appena finita
("PHASE <nome> <secondi>", flush), cosi' le fasi completate restano note anche se il processo muore."""
import sys, time, warnings
warnings.filterwarnings("ignore")
import pm4py

def t(name, f, *a):
    s = time.perf_counter(); r = f(*a); d = time.perf_counter() - s
    print(f"PHASE {name} {d:.4f}", flush=True); return r

print("PHASE start 0", flush=True)
o = t("read", pm4py.read_ocel2_json, sys.argv[1])
t("ocdfg", pm4py.discover_ocdfg, o)
t("ocpn", pm4py.discover_oc_petri_net, o)
print("PHASE done 0", flush=True)
