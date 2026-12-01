"""H4 - nel capitolo (riga 210): "si ipotizza che l'identificativo interno dei nodi segua l'ordine di inserimento nei due database".
SOUP e ocean-lib ordinano gli eventi con ORDER BY timestamp, ID(e): per eventi simultanei conta l'ordine degli ID. Se ID() segue l'ordine di inserimento,
l'ordine dei file determina l'ordine degli archi DF.
Prove (stessa query su Memgraph 3.13.2 = eval-v2-database e Neo4j 5.26 Community = eval-neo4j):
  T1  creazione con UNWIND range(...)                      -> inversioni dell'ordine ID rispetto all'ordine di creazione
  T2  creazione con LOAD CSV da file (come l'import reale) -> idem
  T3  (Neo4j e Memgraph) cancella tutti i nodi con DETACH DELETE e ricrea: gli ID riciclati rispettano l'ordine?  (ocean-lib e il banco fanno cosi' fra le run)
  T4  come T3 dopo il riavvio del container
Uso: .venv-bench/Scripts/python.exe -I scripts/exp_h4_ids.py   (richiede Docker acceso, eval-v2-database e eval-neo4j in esecuzione)  -> results/hyp/h4_ids.json"""
import json, subprocess, sys, time, re
from pathlib import Path
R = Path(__file__).resolve().parent.parent
PW = dict(l.split("=", 1) for l in (R / ".env").read_text().split() if "=" in l)["NEO4J_EVAL_PASSWORD"]
N = 200_000
CHECK = ("MATCH (n:T) WITH n ORDER BY id(n) WITH collect(n.i) AS l "
         "RETURN size([k IN range(1, size(l)-1) WHERE l[k] < l[k-1]]) AS inversioni, size(l) AS nodi;")


def mg(q):
    r = subprocess.run(["docker", "exec", "-i", "eval-v2-database", "mgconsole", "--output-format=csv", "--no-history"], input=q + "\n", capture_output=True, text=True)
    return r.stdout.strip() + r.stderr.strip()


def neo(q):
    r = subprocess.run(["docker", "exec", "-i", "eval-neo4j", "cypher-shell", "-u", "neo4j", "-p", PW, "--format", "plain"], input=q + "\n", capture_output=True, text=True)
    return r.stdout.strip() + r.stderr.strip()


def parse(out):
    nums = re.findall(r"\d+", out.splitlines()[-1] if out else "")
    return {"inversioni": int(nums[0]), "nodi": int(nums[1])} if len(nums) >= 2 else {"raw": out[-300:]}


DB = {"memgraph": mg, "neo4j": neo}
ONLY = sys.argv[1] if len(sys.argv) > 1 else None  # 'neo4j' = rifa solo Neo4j e unisce ai risultati esistenti
res = {"nodi_per_prova": N, "prove": []}
if ONLY:
    old = json.load(open(R / "results" / "hyp" / "h4_ids.json", encoding="utf-8"))
    res["prove"] = [p for p in old["prove"] if p["db"] != ONLY]
csvf = R / "results" / "hyp" / "h4_nodes.csv"
csvf.parent.mkdir(parents=True, exist_ok=True)
csvf.write_text("i\n" + "\n".join(str(i) for i in range(N)) + "\n")
subprocess.run(["docker", "cp", str(csvf), "eval-v2-database:/tmp/h4_nodes.csv"], capture_output=True)
(R / "ocean-run" / "h4_nodes.csv").write_text(csvf.read_text())  # import dir di Neo4j = /datasets = ../ocean-run (montato in sola lettura)
LOAD = {"memgraph": "LOAD CSV FROM '/tmp/h4_nodes.csv' WITH HEADER AS row CREATE (:T {i: toInteger(row.i)});",
        "neo4j": "LOAD CSV WITH HEADERS FROM 'file:///h4_nodes.csv' AS row CREATE (:T {i: toInteger(row.i)});"}
for name, run in DB.items():
    if ONLY and name != ONLY:
        continue
    run("MATCH (n:T) DETACH DELETE n;")
    t0 = time.time(); run(f"UNWIND range(0,{N-1}) AS i CREATE (:T {{i:i}});"); r1 = parse(run(CHECK))
    res["prove"].append({"db": name, "prova": "T1 UNWIND", **r1})
    run("MATCH (n:T) DETACH DELETE n;"); run(LOAD[name]); r2 = parse(run(CHECK))
    res["prove"].append({"db": name, "prova": "T2 LOAD CSV", **r2})
    run("MATCH (n:T) DETACH DELETE n;"); run(LOAD[name]); r3 = parse(run(CHECK))
    res["prove"].append({"db": name, "prova": "T3 ricrea dopo DETACH DELETE (stessa sessione del DB)", **r3})
    cont = "eval-v2-database" if name == "memgraph" else "eval-neo4j"
    run("MATCH (n:T) DETACH DELETE n;"); subprocess.run(["docker", "restart", cont], capture_output=True); time.sleep(40)
    run(LOAD[name]); r4 = parse(run(CHECK))
    res["prove"].append({"db": name, "prova": "T4 ricrea dopo cancellazione e riavvio del container", **r4})
    run("MATCH (n:T) DETACH DELETE n;")
    print(name, [p for p in res["prove"] if p["db"] == name], flush=True)
json.dump(res, open(R / "results" / "hyp" / "h4_ids.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
csvf.unlink(missing_ok=True)
(R / "ocean-run" / "h4_nodes.csv").unlink(missing_ok=True)
