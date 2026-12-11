"""Importa un dataset con SOUP Studio su Memgraph (ponte OCEL->OCED, come nelle misure) e conta nodi e relazioni per tipo prima di cancellare.
Serve a verificare che il grafo sia completo (scala lineare con il numero di copie di order-management)."""
import json
import sys
import time
import uuid
from pathlib import Path

import requests
import subprocess

ROOT = Path("C:/Users/aless/Desktop/soup-plugin-based/soup-eval")
API3 = "http://127.0.0.1:18080/api/v3"
HDR = {"X-Soup-Client": "1"}
ds = sys.argv[1]
f = ROOT / "datasets" / "synthetic" / f"{ds}.json"
t0 = time.time()
with f.open("rb") as fh:
    r = requests.post(f"{API3}/imports", headers=HDR,
                      data={"importer_id": "ocel2_oced_bridge.ocel2_to_oced", "name": f"verifica_{ds}_{uuid.uuid4().hex[:6]}",
                            "options": json.dumps({"backend": "memgraph", "accept_semantic_loss": True})},
                      files={"file": (f.name, fh)}, timeout=3600)
print(ds, "import HTTP", r.status_code, round(time.time() - t0), "s", "file MB", round(f.stat().st_size / 2**20), flush=True)
if r.status_code >= 300:
    print(r.text[:300]); sys.exit(1)
oid = r.json()["response_data"]["id"]
def mg(q):
    return subprocess.run(["docker", "exec", "eval-v2-database", "bash", "-c", f"echo '{q}' | mgconsole --output-format=csv"], capture_output=True, text=True, timeout=1800).stdout
print("relazioni:", mg("MATCH ()-[r]->() RETURN type(r) AS t, count(r) AS n;").replace(chr(10), " | "))
print("nodi:", mg("MATCH (n) RETURN labels(n) AS l, count(n) AS n;").replace(chr(10), " | "), flush=True)
requests.delete(f"{API3}/objects/{oid}", headers=HDR, params={"force": "true"}, timeout=1800)
