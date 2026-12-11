"""SOUP Studio su Neo4j Enterprise: importa un dataset, esegue i soli 3 passi sulle entita' e profila la parte di LETTURA del passo EVENTS
(i due OPTIONAL MATCH verso le classi gia' create, fino al COLLECT), senza modificare il grafo. Stampa tempi e piano. Password mai stampata."""
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

import requests

ROOT = Path("C:/Users/aless/Desktop/soup-plugin-based/soup-eval")
API3 = "http://127.0.0.1:18080/api/v3"
HDR = {"X-Soup-Client": "1"}
pw = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().split() if "=" in l)["NEO4J_EVAL_PASSWORD"]
ds = sys.argv[1]
f = ROOT / "datasets" / "synthetic" / f"{ds}.json"


def cs(q, db=None):
    c = ["docker", "exec", "eval-v2n-database", "cypher-shell", "-u", "neo4j", "-p", pw, "--format", "plain"]
    if db:
        c += ["-d", db]
    t = time.time()
    r = subprocess.run(c + [q], capture_output=True, text=True)
    return (r.stdout + r.stderr).replace(pw, "***"), time.time() - t


dbs_prima = set(l.split(",")[0].strip('" ') for l in cs("SHOW DATABASES YIELD name")[0].splitlines()[1:])
with f.open("rb") as fh:
    r = requests.post(f"{API3}/imports", headers=HDR,
                      data={"importer_id": "ocel2_oced_bridge.ocel2_to_oced", "name": f"prof_{ds}_{uuid.uuid4().hex[:6]}",
                            "options": json.dumps({"backend": "neo4j", "accept_semantic_loss": True})},
                      files={"file": (f.name, fh)}, timeout=3600)
print(ds, "import", r.status_code, flush=True)
src = r.json()["response_data"]["id"]
import os
dbs_dopo0 = set(l.split(",")[0].strip('" ') for l in cs("SHOW DATABASES YIELD name")[0].splitlines()[1:])
db = sorted(dbs_dopo0 - dbs_prima)[0]
print("pausa", os.environ.get("PAUSA","0"), flush=True)
time.sleep(float(os.environ.get("PAUSA","0")))
cond = lambda op: [{"variant": "condition", "values": {"property": "attr_price", "operator": op, "value_type": "number", "value": "1000"}}]  # noqa: E731
avg = [{"variant": "attribute", "values": {"name": "attr_price", "function": "AVG"}}]
steps = [{"variant": "ENTITIES", "values": {"ent_type": "obj_customers", "group_by": ["wyId"]}},
         {"variant": "ENTITIES", "values": {"ent_type": "obj_orders", "group_by": ["Type"], "filters": cond(">="), "attr_aggrs": avg}},
         {"variant": "ENTITIES", "values": {"ent_type": "obj_orders", "group_by": ["Type"], "filters": cond("<"), "attr_aggrs": avg}}]
r = requests.post(f"{API3}/operations/ocean_aggregation.aggregate/run", headers=HDR, json={"objects": [src], "params": {"aggregation_name": "b_ocean", "steps": steps}}, timeout=7200)
print("aggregazione (3 passi entita')", r.status_code, flush=True)
ids = [src] + [o["id"] for o in r.json().get("response_data", [])]
LEG = """MATCH (n:Event)
OPTIONAL MATCH (n)-[:CORR]->(:Entity {Type: 'obj_customers'})-[:OBS]->(c0:Class)
OPTIONAL MATCH (n)-[:CORR]->(:Entity {Type: 'obj_orders'})-[:OBS]->(c1:Class)
WITH n, c0, c1, COALESCE(n.eventName, 'null') AS rawEventName
WITH rawEventName, rawEventName + '_' + COALESCE(c0.ID,'null') + '_' + COALESCE(c1.ID,'null') AS val, COALESCE(c0.Name,'null') + '_' + COALESCE(c1.Name,'null') AS corrEntName, COLLECT(n) AS nodes
RETURN count(*) AS gruppi"""
FULL = LEG.replace("RETURN count(*) AS gruppi", """MERGE (c:Class {CompositeID: val, Origin: 'Event', ID: randomUUID(), Agg: 'eventName', Name: rawEventName, Where: '', CorrEntName: corrEntName})
WITH c, nodes
UNWIND nodes AS n
MERGE (n)-[:OBS]->(c)""")
def cs2(q, db):
    c = ["docker", "exec", "eval-v2n-database", "cypher-shell", "-u", "neo4j", "-p", pw, "--format", "verbose", "-d", db]
    t = time.time(); r = subprocess.run(c + [q], capture_output=True, text=True)
    return (r.stdout + r.stderr).replace(pw, "***"), time.time() - t
prof, t = cs2("PROFILE " + FULL, db)
print("PROFILE completo: {:.2f} s".format(t))
for l in prof.splitlines():
    if "|" in l or "Time" in l or "DbHits" in l or "Rows" in l:
        print(l[:210])
for i in reversed(ids):
    try:
        requests.delete(f"{API3}/objects/{i}", headers=HDR, params={"force": "true"}, timeout=600)
    except requests.RequestException:
        pass
