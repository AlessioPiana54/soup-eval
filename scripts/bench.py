#!/usr/bin/env python
"""Banco di misura per il confronto SOUP v1.0 / v2.0 / PM4Py / ProM / ocean-lib.

Esegui con il venv dedicato:  .venv-bench/Scripts/python.exe scripts/bench.py --tool <v2|v1|pm4py|prom|ocean> --dataset <nome> [opzioni]

SICUREZZA: senza --final fa solo un "dry run" (1 run, righe marcate dry_run=true, escluse dal riepilogo ufficiale).
Con --final esegue --runs ripetizioni e scrive risultati validi. Non lancia mai da solo piu' di un dataset/strumento.

Fasi misurate (secondi, perf_counter) e scritte come JSON Lines in results/raw/bench_<run_id>.jsonl:
  v2   : import | rebuild (ekg.load force) | ocdfg | ocpn | [ocean]      (--v2-path csv = csv_ekg; ocel = ocel.tables, senza rebuild)
  v1   : import                                                         (richiede container Memgraph chiamato 'soup-database')
  pm4py: read | ocdfg | ocpn                                            (processo nuovo per ogni run)
  prom : import_ocel | oc_pm_discovery | wall_total                     (tempi stampati da ProM + wall dello script)
  ocean: wall_total | step_<i> | aggregation_total (=TOTAL+RELATIONSHIPS)                     (ocean-lib standalone su Neo4j, dataset di ocean-lib)
Memoria: picco per run (MiB) dei container Docker coinvolti (docker stats, campionamento ~1-2 s) o del processo (psutil, 0,2 s).
Modalita': cold = riavvio dello stack prima di OGNI run (solo strumenti Docker); warm = 1 run di riscaldamento scartato + N run sullo stesso stack.
Dataset: nomi in datasets/catalog.json, datasets/synthetic/<nome>.{json,csv}, datasets/converted/csv/<nome>.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import platform
import re
import subprocess
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

import psutil
import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "datasets"
RAW = ROOT / "results" / "raw"
BASH = "C:/Program Files/Git/bin/bash.exe"
PY_PM4PY = ROOT / ".venv-pm4py" / "Scripts" / "python.exe"
PY_OCEAN = ROOT / ".venv-ocean" / "Scripts" / "python.exe"
API3 = "http://127.0.0.1:18080/api/v3"
API2 = "http://127.0.0.1:18080/api/v2"
HDR = {"X-Soup-Client": "1"}
SYN_TYPES = ["order", "item", "package", "customer", "invoice"]
STD_COLS = {"event_id", "timestamp", "activity", "EventID", "Timestamp", "Activity"}


# ---------------------------------------------------------------- dataset helpers
def find(name: str, kind: str) -> Path:
    cands = {
        "json": [DATA / "converted" / f"{name}.json", DATA / "synthetic" / f"{name}.json",
                 DATA / "raw/zenodo/age-of-empires/aoe_small_1_match.json" if name == "aoe-small-1" else None,
                 DATA / "raw/zenodo/age-of-empires/aoe_medium_100_matches.json" if name == "aoe-medium-100" else None],
        "csv": [DATA / "converted" / "csv" / f"{name}.csv", DATA / "synthetic" / f"{name}.csv"],
    }[kind]
    for c in cands:
        if c and c.exists():
            return c
    raise SystemExit(f"dataset '{name}' ({kind}) non trovato in {DATA}")


def object_types(name: str) -> list[str]:
    cat = json.loads((DATA / "catalog.json").read_text(encoding="utf-8")) if (DATA / "catalog.json").exists() else {}
    if name in cat:
        return cat[name]["object_types"]
    if name.startswith("o2c_"):
        return SYN_TYPES
    raise SystemExit(f"tipi oggetto sconosciuti per '{name}'")


# ---------------------------------------------------------------- misure di sistema
def host_info() -> dict:
    info = {"platform": platform.platform(), "cpu": platform.processor(), "cores": psutil.cpu_count(logical=True),
            "ram_gb": round(psutil.virtual_memory().total / 2**30, 1), "python": sys.version.split()[0]}
    try:
        out = subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}|{{.MemTotal}}|{{.NCPU}}"], capture_output=True, text=True, timeout=30).stdout.strip()
        v, m, c = out.split("|")
        info.update(docker=v, docker_mem_gb=round(int(m) / 2**30, 1), docker_cpus=int(c))
    except Exception:  # noqa: BLE001
        pass
    running = subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split()
    info["other_running_containers"] = [n for n in running if not n.startswith(("eval-", "soup-database"))]
    return info


class DockerPeak(threading.Thread):
    """Campiona `docker stats` e tiene il picco di memoria (MiB) per container."""

    def __init__(self, containers: list[str]):
        super().__init__(daemon=True)
        self.containers, self.peak, self._halt = containers, {}, threading.Event()

    @staticmethod
    def _mib(s: str) -> float:
        m = re.match(r"([\d.]+)\s*([KMG]i?B)", s)
        v, u = float(m.group(1)), m.group(2)
        return v / 1024 if u.startswith("K") else v * 1024 if u.startswith("G") else v

    def run(self):
        while not self._halt.is_set():
            out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}}|{{.MemUsage}}", *self.containers],
                                 capture_output=True, text=True).stdout
            for line in out.splitlines():
                try:
                    n, u = line.split("|")
                    self.peak[n] = max(self.peak.get(n, 0), round(self._mib(u.split("/")[0].strip()), 1))
                except Exception:  # noqa: BLE001
                    pass

    def finish(self) -> dict:
        self._halt.set()
        self.join(timeout=15)
        return self.peak


def run_proc(cmd: list[str], cwd: Path | None = None, timeout: int = 7200) -> tuple[str, float, float]:
    """Esegue un processo e restituisce (stdout+stderr, secondi wall, picco RSS MiB dell'albero di processi)."""
    t0 = time.perf_counter()
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    peak = 0.0
    out_chunks: list[str] = []
    reader = threading.Thread(target=lambda: out_chunks.append(p.stdout.read()), daemon=True)
    reader.start()
    root = psutil.Process(p.pid)
    while p.poll() is None:
        try:
            rss = sum(c.memory_info().rss for c in [root, *root.children(recursive=True)])
            peak = max(peak, rss / 2**20)
        except psutil.Error:
            pass
        if time.perf_counter() - t0 > timeout:
            p.kill()
            raise TimeoutError(f"timeout {timeout}s: {' '.join(cmd)[:120]}")
        time.sleep(0.2)
    reader.join()
    return "".join(out_chunks), time.perf_counter() - t0, round(peak, 1)


# ---------------------------------------------------------------- stack Docker
def stack(version: str, action: str):
    subprocess.run([BASH, (ROOT / "scripts" / "stack.sh").as_posix(), version, action], check=True, capture_output=True, text=True)


def wait_http(url: str, ok=(200,), tries=90):
    for _ in range(tries):
        try:
            if requests.get(url, timeout=5).status_code in ok:
                return
        except requests.RequestException:
            pass
        time.sleep(2)
    raise RuntimeError(f"timeout in attesa di {url}")


# ---------------------------------------------------------------- strumenti
def timed(fn):
    t = time.perf_counter()
    r = fn()
    return r, time.perf_counter() - t


def run_v2(ds: str, a) -> tuple[dict, dict]:
    if a.v2_path == "oced":
        return run_v2_oced_ocean(ds, a)
    ph, extra = {}, {}
    _PARTIAL.clear()
    _PARTIAL.update(ph)
    ids: list[str] = []
    if a.v2_path == "csv":
        f = find(ds, "csv")
        with f.open(encoding="utf-8") as fh:
            cols = next(csv.reader(fh))
        pick = lambda cands: next(c for c in cols if c in cands)  # noqa: E731
        ents = [c for c in cols if c not in STD_COLS and c not in a.ignore_cols]
        opts = {"event_id": pick({"event_id", "EventID"}), "timestamp": pick({"timestamp", "Timestamp"}),
                "activity": pick({"activity", "Activity"}), "entities": ents}
        imp, ot = {"importer_id": "csv_ekg.csv", "name": f"bench_{ds}_{uuid.uuid4().hex[:6]}", "options": json.dumps(opts)}, ents
    else:
        f = find(ds, "json")
        ot = object_types(ds)
        imp = {"importer_id": "ocel.tables", "name": f"bench_{ds}_{uuid.uuid4().hex[:6]}"}

    def post_import():
        with f.open("rb") as fh:
            r = requests.post(f"{API3}/imports", headers=HDR, data=imp, files={"file": (f.name, fh)}, timeout=a.http_timeout)
        r.raise_for_status()
        return r.json()["response_data"]["id"]

    src, ph["import"] = timed(post_import)
    _PARTIAL.update(ph)
    ids.append(src)

    def op(op_id, params):
        r = requests.post(f"{API3}/operations/{op_id}/run", headers=HDR, json={"objects": [src], "params": params}, timeout=a.http_timeout)
        if r.status_code >= 300:
            raise RuntimeError(f"{op_id}: {r.status_code} {r.text[:300]}")
        return [o["id"] for o in r.json()["response_data"]]

    if a.v2_path == "csv":
        _, ph["rebuild"] = timed(lambda: op("ekg.load", {"force": True}))
        _PARTIAL.update(ph)
    outs, ph["ocdfg"] = timed(lambda: op("pm4py_ocdfg.discover", {"name": "b_ocdfg", "object_types": ot}))
    ids += outs
    _PARTIAL.update(ph)
    outs, ph["ocpn"] = timed(lambda: op("pm4py_ocpn.discover", {"name": "b_ocpn", "object_types": ot}))
    ids += outs
    if a.v2_ocean and a.v2_path == "csv":
        steps = [{"variant": "ENTITIES", "values": {"ent_type": ot[0], "group_by": ["Type"]}},
                 {"variant": "EVENTS", "values": {"group_by": ["ActivityName"]}}]
        outs, ph["ocean"] = timed(lambda: op("ocean_aggregation.aggregate", {"aggregation_name": "b_ocean", "steps": steps}))
        ids += outs
    for i in reversed(ids):  # pulizia: derivati prima della sorgente; errori ignorati
        try:
            requests.delete(f"{API3}/objects/{i}", headers=HDR, params={"force": "true"}, timeout=600)
        except requests.RequestException:
            pass
    return ph, extra


def run_v2_oced_ocean(ds: str, a) -> tuple[dict, dict]:
    """OCEAN equivalente a ocean-lib su order-management: import OCEL 2.0 -> OCED (Memgraph, con attributi) + 4 passi.
    Passi (stessi di ocean-lib/datasets/order-management/main.py): customers per id; orders (price>=1000, AVG price);
    orders (price<1000, AVG price); EVENTS per activity. Nomi SOUP: tipi obj_*, proprieta' attr_price, Value (=id), ActivityName."""
    if ds != "order-management":
        raise SystemExit("--v2-path oced e' definito solo per order-management")
    f = find(ds, "json")
    ph: dict = {}
    ids: list[str] = []

    def post_import():
        with f.open("rb") as fh:
            r = requests.post(f"{API3}/imports", headers=HDR,
                              data={"importer_id": "ocel2_oced_bridge.ocel2_to_oced", "name": f"bench_{ds}_{uuid.uuid4().hex[:6]}",
                                    "options": json.dumps({"backend": "memgraph", "accept_semantic_loss": True})},
                              files={"file": (f.name, fh)}, timeout=a.http_timeout)
        r.raise_for_status()
        return r.json()["response_data"]["id"]

    src, ph["import"] = timed(post_import)
    ids.append(src)
    cond = lambda op: [{"variant": "condition", "values": {"property": "attr_price", "operator": op, "value_type": "number", "value": "1000"}}]  # noqa: E731
    avg = [{"variant": "attribute", "values": {"name": "attr_price", "function": "AVG"}}]
    steps = [{"variant": "ENTITIES", "values": {"ent_type": "obj_customers", "group_by": ["Value"]}},
             {"variant": "ENTITIES", "values": {"ent_type": "obj_orders", "group_by": ["Type"], "filters": cond(">="), "attr_aggrs": avg}},
             {"variant": "ENTITIES", "values": {"ent_type": "obj_orders", "group_by": ["Type"], "filters": cond("<"), "attr_aggrs": avg}},
             {"variant": "EVENTS", "values": {"group_by": ["ActivityName"]}}]

    def aggr():
        r = requests.post(f"{API3}/operations/ocean_aggregation.aggregate/run", headers=HDR,
                          json={"objects": [src], "params": {"aggregation_name": "b_ocean", "steps": steps}}, timeout=a.http_timeout)
        if r.status_code >= 300:
            raise RuntimeError(f"ocean_aggregation.aggregate: {r.status_code} {r.text[:300]}")
        return r.json()["response_data"]

    out, ph["ocean"] = timed(aggr)
    ids += [o["id"] for o in out]
    extra = {"ocean_internal_total_s": (out[0].get("meta", {}).get("benchmark", {}) or {}).get("TOTAL")}
    for i in reversed(ids):
        try:
            requests.delete(f"{API3}/objects/{i}", headers=HDR, params={"force": "true"}, timeout=600)
        except requests.RequestException:
            pass
    return ph, extra


def engine_limit(tool: str):
    """Tetto di memoria (MiB) effettivo del container motore, letto da Docker al momento della run."""
    try:
        out = subprocess.run(["docker", "inspect", "-f", "{{.HostConfig.Memory}}", f"eval-{tool}-engine"], capture_output=True, text=True, timeout=30).stdout.strip()
        return int(out) // 2**20 if out.isdigit() and int(out) > 0 else None
    except Exception:  # noqa: BLE001
        return None


def wipe_v1_graph():
    subprocess.run(["docker", "exec", "soup-database", "bash", "-c", "echo 'MATCH (n) DETACH DELETE n;' | mgconsole"],
                   capture_output=True, text=True, timeout=1800)


def run_v1(ds: str, a) -> tuple[dict, dict]:
    if "soup-database" not in subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split():
        raise SystemExit("v1.0: serve un container Memgraph chiamato 'soup-database' in esecuzione (rinomina temporanea di un container Memgraph preesistente, con consenso)")
    f = find(ds, "csv")
    with f.open(encoding="utf-8") as fh:
        cols = next(csv.reader(fh))
    ents = [c for c in cols if c not in STD_COLS and c not in a.ignore_cols]
    std = [next(c for c in cols if c in {"event_id", "EventID"}), next(c for c in cols if c in {"timestamp", "Timestamp"}),
           next(c for c in cols if c in {"activity", "Activity"})]
    name = f"bench_{ds}_{uuid.uuid4().hex[:6]}"
    data = {"dataset_name": name, "dataset_description": "bench", "process_execution": "true", "all_columns": json.dumps(cols),
            "standardColumn": json.dumps(std), "filteredColumn": json.dumps(ents),
            # v1.0: (a) con valuesColumn vuoto genera 'CREATE (e:Event {..., })' (errore di sintassi Memgraph);
            # (b) le CORR si costruiscono da e.<colonna>, cioe' dalla proprieta' dell'evento: ogni colonna entita' deve stare anche
            # in valuesColumn. Si passano quindi tutte le colonne entita' (uso previsto della v1.0; sorgente intatto).
            "valuesColumn": json.dumps(ents)}

    def post():
        with f.open("rb") as fh, f.open("rb") as fh2:
            r = requests.post(f"{API2}/graph", data=data, files={"file": ("filtered.csv", fh), "copy_file": ("filtered.csv", fh2)}, timeout=a.http_timeout)
        r.raise_for_status()

    wipe_v1_graph()  # grafo vuoto prima di ogni run (fuori dalla misura)
    _, t = timed(post)
    try:
        requests.delete(f"{API2}/datasets/single", params={"dataset_name": name}, timeout=600)
    except requests.RequestException:
        pass
    wipe_v1_graph()  # l'API di cancellazione v1.0 non svuota i nodi in Memgraph: pulizia esplicita, non cronometrata
    return {"import": t}, {}


def run_pm4py(ds: str, a) -> tuple[dict, dict]:
    out, wall, peak = run_proc([str(PY_PM4PY), "-I", str(ROOT / "scripts" / "bench_pm4py_worker.py"), str(find(ds, "json"))])
    res = json.loads(out.strip().splitlines()[-1])
    return res, {"wall_process_s": round(wall, 3), "peak_rss_mib": peak}


def run_prom(ds: str, a) -> tuple[dict, dict]:
    f = find(ds, "json")
    script = ROOT / "tools" / "scripts" / "gen" / f"{ds}.txt"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(f'log = import_ocel_2_0_from_json("{f.as_posix()}");\nmodel = oc_pm_discovery(log);\n', encoding="utf-8")
    out, wall, peak = run_proc([BASH, (ROOT / "tools" / "scripts" / "prom_run.sh").as_posix(), script.as_posix(), a.prom_xmx])
    if "OutOfMemoryError" in out:
        raise MemoryError(f"ProM OutOfMemoryError con -Xmx{a.prom_xmx}")
    t = {m.group(1): int(m.group(2)) / 1000 for m in re.finditer(r"End plug-in (.+?), took (\d+) milliseconds", out)}
    if len(t) < 2:
        raise RuntimeError("ProM: tempi dei plugin non trovati nell'output:\n" + out[-800:])
    return ({"import_ocel": t["Import OCEL 2.0 from JSON"], "oc_pm_discovery": t["OC-PM Discovery"],
             "wall_total": round(wall, 3)}, {"peak_rss_mib": peak, "xmx": a.prom_xmx})


def run_ocean(ds: str, a) -> tuple[dict, dict]:
    src = ROOT / "versions" / "ocean-lib" / "datasets" / ds
    if not src.exists():
        raise SystemExit(f"dataset ocean-lib '{ds}' non trovato (disponibili: logistics, order-management, p2p, bpic17, soccer)")
    dst = ROOT / "ocean-run" / ds
    if not dst.exists():
        import shutil
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("eval_results"))
        txt = (dst / "log_config.yaml").read_text(encoding="utf-8")
        txt = re.sub(r'"/[^"]*/datasets/' + re.escape(ds) + "/", '"' + ds + "/", txt)
        (dst / "log_config.yaml").write_text(txt, encoding="utf-8")
        pw = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().split() if "=" in l)["NEO4J_EVAL_PASSWORD"]
        ek = (dst / "ekg_config.yaml").read_text(encoding="utf-8")
        ek = re.sub(r"URI:.*", "URI: 'bolt://localhost:7690'", ek)
        ek = re.sub(r"password:.*", f'password: "{pw}"', ek)
        (dst / "ekg_config.yaml").write_text(ek, encoding="utf-8")
    pw = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().split() if "=" in l)["NEO4J_EVAL_PASSWORD"]
    subprocess.run(["docker", "exec", "eval-neo4j", "cypher-shell", "-u", "neo4j", "-p", pw, "MATCH (n) DETACH DELETE n"], check=True, capture_output=True)
    for old in (dst / "validation").glob("*.csv") if (dst / "validation").exists() else []:
        old.unlink()
    out, wall, peak = run_proc([str(PY_OCEAN), "main.py"], cwd=dst)
    bm = sorted((dst / "validation").glob("benchmark_*.csv"))
    if not bm:
        raise RuntimeError("ocean-lib: nessun benchmark prodotto:\n" + out[-800:])
    steps = [float(r[-1]) for r in list(csv.reader(bm[-1].open(encoding="utf-8")))[1:]]
    ph = {f"step_{i}": s for i, s in enumerate(steps)}
    # TOTAL (step_5) contiene gia' i passi e la finalizzazione; RELATIONSHIPS (step_6) e' separata: aggregazione = TOTAL + RELATIONSHIPS
    # (le run del 2026-11-29 hanno aggregation_total = somma di tutte e 7 le voci, con doppio conteggio: summarize.py lo ricalcola)
    ph.update(aggregation_total=steps[5] + steps[6], wall_total=round(wall, 3))
    return ph, {"peak_rss_client_mib": peak}


_PARTIAL: dict = {}  # fasi gia' completate della run in corso (per scriverle anche se la run fallisce)


TOOLS = {"v2": run_v2, "v1": run_v1, "pm4py": run_pm4py, "prom": run_prom, "ocean": run_ocean}
CONTAINERS = {"v2": ["eval-v2-engine", "eval-v2-database"], "v1": ["eval-v1-engine", "soup-database"], "ocean": ["eval-neo4j"]}


def restart(tool: str):
    if tool in ("v2", "v1"):
        stack(tool, "down")
        for attempt in range(3):  # 'up-api' a volte fallisce subito dopo 'down' (rete/nome container ancora in rilascio)
            try:
                stack(tool, "up-api")
                break
            except subprocess.CalledProcessError:
                if attempt == 2:
                    raise
                time.sleep(10)
        wait_http(f"{API3}/health" if tool == "v2" else f"{API2}/welcome")
        if tool == "v1":
            wait_http(f"{API2}/memgraph-connect")
            for _ in range(60):  # Memgraph deve rispondere a una query reale (bolt pronto) prima di cronometrare
                r = subprocess.run(["docker", "exec", "soup-database", "bash", "-c", "echo 'RETURN 1;' | mgconsole"], capture_output=True, text=True)
                if r.returncode == 0 and "1" in r.stdout:
                    break
                time.sleep(2)
            time.sleep(10)  # assestamento (reloader Flask in modalita' debug)
    elif tool == "ocean":
        subprocess.run(["docker", "restart", "eval-neo4j"], check=True, capture_output=True)
        time.sleep(15)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tool", required=True, choices=TOOLS)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--mode", choices=["cold", "warm"], default="cold")
    ap.add_argument("--final", action="store_true", help="misure valide (altrimenti dry run di 1 run)")
    ap.add_argument("--v2-path", choices=["csv", "ocel", "oced"], default="csv", help="oced = ponte OCEL->OCED su Memgraph con attributi + OCEAN equivalente a ocean-lib (solo order-management)")
    ap.add_argument("--v2-ocean", action="store_true")
    ap.add_argument("--ignore-cols", default="", type=lambda s: set(filter(None, s.split(","))))
    ap.add_argument("--prom-xmx", default="4G")
    ap.add_argument("--tag", default="", help="etichetta di variante aggiunta a 'variant' (es. ram8g, notimeout)")
    ap.add_argument("--http-timeout", type=int, default=7200, help="timeout HTTP per richiesta in secondi (default 7200)")
    ap.add_argument("--pause", type=int, default=0, help="secondi di attesa dopo ogni run (fuori dalla misura): serve a lasciare intervenire il GC di Memgraph tra cicli ravvicinati di import+cancellazione")
    ap.add_argument("--warmup-ds", default=None, help="dataset del warm-up (solo warm): es. v1.0 su 100k, il warm-up su un DB nuovo supera il timeout Memgraph, quindi si usa un dataset piccolo che crea l'indice Entity(Value)")
    a = ap.parse_args()

    dry = not a.final
    runs = 1 if dry else a.runs
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{a.tool}-{a.dataset}"
    RAW.mkdir(parents=True, exist_ok=True)
    outp = RAW / f"bench_{run_id}.jsonl"
    meta = {"run_id": run_id, "tool": a.tool, "variant": a.tool + ("-" + a.v2_path if a.tool == "v2" else "") + ("-" + a.tag if a.tag else ""), "dataset": a.dataset, "mode": a.mode, "dry_run": dry, "host": host_info(),
            "args": {k: (sorted(v) if isinstance(v, set) else v) for k, v in vars(a).items()}}
    print(f"[bench] {run_id} dry_run={dry} runs={runs} mode={a.mode}")
    others = meta["host"].get("other_running_containers")
    if others:
        print(f"[bench] ATTENZIONE: altri container in esecuzione (falsano le misure): {others}")
    with outp.open("w", encoding="utf-8") as out:
        out.write(json.dumps({"type": "meta", **meta}) + "\n")
        total = runs + (1 if (a.mode == "warm" and a.tool in CONTAINERS and not dry) else 0)
        if a.mode == "warm" and a.tool in CONTAINERS:
            restart(a.tool)
        for i in range(total):
            warmup = a.mode == "warm" and a.tool in CONTAINERS and i == 0 and total > runs
            if a.mode == "cold" and a.tool in CONTAINERS:
                restart(a.tool)
            peak = DockerPeak(CONTAINERS[a.tool]) if a.tool in CONTAINERS else None
            if peak:
                peak.start()
            _PARTIAL.clear()
            row = {"type": "run", "run_id": run_id, "run": i - (1 if total > runs else 0) + 1, "warmup": warmup, "ts": datetime.now().isoformat(timespec="seconds")}
            try:
                phases, extra = TOOLS[a.tool]((a.warmup_ds if (warmup and a.warmup_ds) else a.dataset), a)
                row.update(ok=True, phases={k: round(v, 4) for k, v in phases.items()}, **extra)
            except (Exception, SystemExit) as e:  # noqa: BLE001
                row.update(ok=False, error=f"{type(e).__name__}: {e}"[:600])
                if _PARTIAL:
                    row["phases_partial"] = {k: round(v, 4) for k, v in _PARTIAL.items()}  # fasi completate prima del fallimento (la fase in corso e' la successiva)
            if peak:
                row["peak_mem_mib"] = peak.finish()
            if a.tool in ("v2", "v1"):
                row["engine_mem_limit_mib"] = engine_limit(a.tool)
            out.write(json.dumps(row) + "\n")
            out.flush()
            print("[bench]", json.dumps(row)[:400])
            if a.pause and i < total - 1:
                time.sleep(a.pause)
    print(f"[bench] scritto {outp}")


if __name__ == "__main__":
    main()
