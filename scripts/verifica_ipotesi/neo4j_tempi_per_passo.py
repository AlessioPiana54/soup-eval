"""SOUP Studio su Neo4j Enterprise: importa un dataset, esegue l'aggregazione OCEAN e stampa i tempi per passo (meta.benchmark dell'operazione).
Serve a capire dove stanno i ~28 s sul log piccolo contro i ~2 s di om_x5. Nessun segreto in uscita."""
import json
import sys
import time
import uuid
from pathlib import Path

import requests

ROOT = Path("C:/Users/aless/Desktop/soup-plugin-based/soup-eval")
API3 = "http://127.0.0.1:18080/api/v3"
HDR = {"X-Soup-Client": "1"}
ds = sys.argv[1]
f = ROOT / "datasets" / "synthetic" / f"{ds}.json"
t0 = time.time()
with f.open("rb") as fh:
    r = requests.post(f"{API3}/imports", headers=HDR,
                      data={"importer_id": "ocel2_oced_bridge.ocel2_to_oced", "name": f"passi_{ds}_{uuid.uuid4().hex[:6]}",
                            "options": json.dumps({"backend": "neo4j", "accept_semantic_loss": True})},
                      files={"file": (f.name, fh)}, timeout=3600)
t_imp = time.time() - t0
print(ds, "import HTTP", r.status_code, round(t_imp, 1), "s", flush=True)
if r.status_code >= 300:
    print(r.text[:300]); sys.exit(1)
src = r.json()["response_data"]["id"]
import os
pausa = float(os.environ.get("PAUSA", "0"))
print("pausa tra import e aggregazione:", pausa, "s", flush=True)
time.sleep(pausa)
cond = lambda op: [{"variant": "condition", "values": {"property": "attr_price", "operator": op, "value_type": "number", "value": "1000"}}]  # noqa: E731
avg = [{"variant": "attribute", "values": {"name": "attr_price", "function": "AVG"}}]
steps = [{"variant": "ENTITIES", "values": {"ent_type": "obj_customers", "group_by": ["wyId"]}},
         {"variant": "ENTITIES", "values": {"ent_type": "obj_orders", "group_by": ["Type"], "filters": cond(">="), "attr_aggrs": avg}},
         {"variant": "ENTITIES", "values": {"ent_type": "obj_orders", "group_by": ["Type"], "filters": cond("<"), "attr_aggrs": avg}},
         {"variant": "EVENTS", "values": {"group_by": ["eventName"]}}]
t1 = time.time()
r = requests.post(f"{API3}/operations/ocean_aggregation.aggregate/run", headers=HDR,
                  json={"objects": [src], "params": {"aggregation_name": "b_ocean", "steps": steps}}, timeout=7200)
print("aggregazione HTTP", r.status_code, round(time.time() - t1, 1), "s", flush=True)
out = r.json().get("response_data", [])
if out:
    meta = out[0].get("meta", {})
    print("meta.benchmark:", json.dumps(meta.get("benchmark"), ensure_ascii=False)[:1500])
ids = [src] + [o["id"] for o in out]
for i in reversed(ids):
    try:
        requests.delete(f"{API3}/objects/{i}", headers=HDR, params={"force": "true"}, timeout=600)
    except requests.RequestException:
        pass
