"""Ricarica un dataset con ocean-lib (come nelle misure) salvando l'output completo, poi conta le relazioni per tipo di entita'. Password mai stampata."""
import subprocess, sys, time, json
from pathlib import Path
ROOT = Path("C:/Users/aless/Desktop/soup-plugin-based/soup-eval"); OUT = Path("C:/Users/aless/.claude/jobs/ff7afd58/tmp")
PY = ROOT / ".venv-ocean" / "Scripts" / "python.exe"
pw = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().split() if "=" in l)["NEO4J_EVAL_PASSWORD"]
ds = sys.argv[1]
def sh(c): return subprocess.run(c, capture_output=True, text=True)
sh(["docker", "stop", "-t", "300", "eval-neo4j"])
vol = sh(["docker", "inspect", "eval-neo4j", "--format", '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}']).stdout.strip()
sh(["docker", "run", "--rm", "-v", f"{vol}:/data", "--entrypoint", "sh", "neo4j:5.26-community", "-c", "rm -rf /data/databases/neo4j /data/transactions/neo4j"])
sh(["docker", "start", "eval-neo4j"])
for _ in range(90):
    if sh(["docker", "exec", "eval-neo4j", "cypher-shell", "-u", "neo4j", "-p", pw, "RETURN 1"]).returncode == 0: break
    time.sleep(2)
dst = ROOT / "ocean-run" / ds
t0 = time.time()
r = subprocess.run([str(PY), "main.py"], cwd=dst, capture_output=True, text=True)
out = (r.stdout + r.stderr).replace(pw, "***")
(OUT / f"carica_{ds}.log").write_text(out, encoding="utf-8")
print(ds, "esito", r.returncode, round(time.time() - t0), "s")
for l in out.splitlines():
    if "rror" in l or "query executed" in l: print(l[:400])
def q(s): return sh(["docker", "exec", "eval-neo4j", "cypher-shell", "-u", "neo4j", "-p", pw, "--format", "plain", s]).stdout.replace(pw, "***")
print(q("MATCH ()-[r:CORR]->() RETURN r.Type AS tipo, count(r) AS n ORDER BY tipo"))
print(q("MATCH ()-[r:DF]->() RETURN r.Type AS tipo, count(r) AS n ORDER BY tipo"))
