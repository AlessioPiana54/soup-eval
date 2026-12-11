"""Confronto dei piani di esecuzione di Neo4j per la fase RELATIONSHIPS di ocean-lib (om_x25 contro om_x50).
Carica il log con ocean-lib (come nelle misure), poi esegue EXPLAIN (non modifica il grafo) sulle due query della fase RELATIONSHIPS.
La password viene letta da .env e mai stampata."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path("C:/Users/aless/Desktop/soup-plugin-based/soup-eval")
PY = ROOT / ".venv-ocean" / "Scripts" / "python.exe"
OUT = Path("C:/Users/aless/.claude/jobs/ff7afd58/tmp")
pw = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().split() if "=" in l)["NEO4J_EVAL_PASSWORD"]


def mask(t):
    return t.replace(pw, "***")


def attendi():
    for _ in range(90):
        r = subprocess.run(["docker", "exec", "eval-neo4j", "cypher-shell", "-u", "neo4j", "-p", pw, "RETURN 1"], capture_output=True, text=True)
        if r.returncode == 0:
            return
        time.sleep(2)
    raise SystemExit("neo4j non risponde")


def azzera():
    subprocess.run(["docker", "stop", "-t", "300", "eval-neo4j"], check=True, capture_output=True)
    vol = subprocess.run(["docker", "inspect", "eval-neo4j", "--format", '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}'],
                         capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["docker", "run", "--rm", "-v", f"{vol}:/data", "--entrypoint", "sh", "neo4j:5.26-community", "-c",
                    "rm -rf /data/databases/neo4j /data/transactions/neo4j"], check=True, capture_output=True)
    subprocess.run(["docker", "start", "eval-neo4j"], check=True, capture_output=True)
    attendi()


def albero(p, liv=0, righe=None):
    righe = [] if righe is None else righe
    a = p.get("args", {})
    righe.append("  " * liv + f"{p['operatorType']}  stima righe={a.get('EstimatedRows')}  {str(a.get('Details', ''))[:110]}")
    for c in p.get("children", []):
        albero(c, liv + 1, righe)
    return righe


ds = sys.argv[1]
t0 = time.time()
azzera()
dst = ROOT / "ocean-run" / ds
for old in (dst / "validation").glob("*.csv") if (dst / "validation").exists() else []:
    old.unlink()
r = subprocess.run([str(PY), "main.py"], cwd=dst, capture_output=True, text=True)
print(ds, "main.py esito", r.returncode, "in", round(time.time() - t0), "s", flush=True)
if r.returncode != 0:
    print(mask(r.stdout[-400:]), mask(r.stderr[-400:]))
bm = sorted((dst / "validation").glob("benchmark_*.csv"))
print("benchmark:", bm[-1].read_text(encoding="utf-8").strip().splitlines()[-3:] if bm else None, flush=True)

code = r"""
import json, sys
sys.path.insert(0, '.')
from neo4j import GraphDatabase
from ocean_lib.query import aggregation_query as q
from ocean_lib.configurator.knowledge import knowledge
from types import SimpleNamespace
knowledge.ekg = SimpleNamespace(type_tag='Type', entity_type_mode='property')
def alb(p):
    return {'operatorType': p.get('operatorType'), 'args': {k: (v if isinstance(v,(int,float,str)) else str(v)) for k,v in p.get('args',{}).items() if k in ('EstimatedRows','Details')}, 'children': [alb(c) for c in p.get('children',[])]}
d = GraphDatabase.driver('bolt://localhost:7690', auth=('neo4j', sys.argv[1]))
res = {}
with d.session() as s:
    res['conteggi'] = {k: s.run(qq).single()[0] for k, qq in {'nodi': 'MATCH (n) RETURN count(n)', 'relazioni': 'MATCH ()-[r]->() RETURN count(r)', 'class': 'MATCH (c:Class) RETURN count(c)', 'event': 'MATCH (e:Event) RETURN count(e)', 'entity': 'MATCH (e:Entity) RETURN count(e)'}.items()}
    for nome, f in (('df_c', q.generate_df_c_q), ('corr_c', q.generate_corr_c_q)):
        qq = f()
        res[nome + '_query'] = qq
        summ = s.run('EXPLAIN ' + qq).consume()
        res[nome + '_piano'] = alb(summ.plan)
print(json.dumps(res))
"""
r2 = subprocess.run([str(PY), "-c", code, pw], cwd=dst, capture_output=True, text=True)
if r2.returncode != 0:
    print("ERRORE", mask(r2.stderr[-800:]))
    sys.exit(1)
res = json.loads(r2.stdout.strip().splitlines()[-1])
(OUT / f"piani_{ds}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
print(res["conteggi"])
for nome in ("df_c", "corr_c"):
    print("---", nome)
    print("\n".join(albero(res[nome + "_piano"])))
print("totale", round(time.time() - t0), "s")
