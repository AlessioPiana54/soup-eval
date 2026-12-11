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
def neo4j_heap(container: str) -> str | None:
    """Heap massimo di Neo4j letto dal server (verifica della configurazione effettivamente in uso)."""
    try:
        pw = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().split() if "=" in l)["NEO4J_EVAL_PASSWORD"]
        out = subprocess.run(["docker", "exec", container, "cypher-shell", "-u", "neo4j", "-p", pw, "--format", "plain",
                              "CALL dbms.listConfig('server.memory.heap.max_size') YIELD value RETURN value"],
                             capture_output=True, text=True, timeout=60).stdout.split()
        return out[-1] if out else None
    except Exception:  # noqa: BLE001
        return None


def power_overlay() -> str | None:
    """Modalita' di alimentazione di Windows 11 (overlay attivo con alimentatore): ded574b5-... = Prestazioni ottimali."""
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, "SYSTEM\\CurrentControlSet\\Control\\Power\\User\\PowerSchemes")
        return winreg.QueryValueEx(k, "ActiveOverlayAcPowerScheme")[0]
    except Exception:  # noqa: BLE001
        return None


def ac_power() -> bool | None:
    """True se il portatile e' alimentato dalla rete, False se va a batteria, None se non ha batteria."""
    b = psutil.sensors_battery()
    return None if b is None else bool(b.power_plugged)


def attendi_alimentatore() -> None:
    """Le misure in batteria sono falsate (limitazione della CPU): prima di ogni run si attende il caricatore."""
    avvisato = False
    while ac_power() is False:
        if not avvisato:
            print("[bench] ATTENZIONE: alimentatore scollegato, attendo il caricatore prima di continuare", flush=True)
            avvisato = True
        time.sleep(10)


def host_info() -> dict:
    info = {"ac_power": ac_power(), "power_overlay": power_overlay(), "platform": platform.platform(), "cpu": platform.processor(), "cores": psutil.cpu_count(logical=True),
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
        self.peak_total = 0.0  # picco della SOMMA simultanea dei container (e' quella che la VM Docker deve contenere)

    @staticmethod
    def _mib(s: str) -> float:
        m = re.match(r"([\d.]+)\s*([KMG]i?B)", s)
        v, u = float(m.group(1)), m.group(2)
        return v / 1024 if u.startswith("K") else v * 1024 if u.startswith("G") else v

    def run(self):
        while not self._halt.is_set():
            out = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}}|{{.MemUsage}}", *self.containers],
                                 capture_output=True, text=True).stdout
            tot = 0.0
            for line in out.splitlines():
                try:
                    n, u = line.split("|")
                    v = round(self._mib(u.split("/")[0].strip()), 1)
                    self.peak[n] = max(self.peak.get(n, 0), v)
                    tot += v
                except Exception:  # noqa: BLE001
                    pass
            self.peak_total = max(self.peak_total, tot)

    def finish(self) -> dict:
        self._halt.set()
        self.join(timeout=15)
        return {**self.peak, "_totale_simultaneo": round(self.peak_total, 1)}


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
BACKEND = "memgraph"  # --backend: "neo4j" = SOUP Studio su Neo4j Enterprise (stack v2n)


def stack(version: str, action: str):
    if version == "v2" and BACKEND == "neo4j":
        version = "v2n"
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
    famiglia = "om" if ds == "order-management" or ds.startswith("om_x") else "p2p" if ds == "ocean_p2p" else None
    if famiglia is None:
        raise SystemExit("--v2-path oced e' definito solo per order-management, om_x<k> (scalati) e ocean_p2p")
    f = find(ds, "json")
    ph: dict = {}
    ids: list[str] = []

    def post_import():
        with f.open("rb") as fh:
            r = requests.post(f"{API3}/imports", headers=HDR,
                              data={"importer_id": "ocel2_oced_bridge.ocel2_to_oced", "name": f"bench_{ds}_{uuid.uuid4().hex[:6]}",
                                    "options": json.dumps({"backend": BACKEND, "accept_semantic_loss": True})},
                              files={"file": (f.name, fh)}, timeout=a.http_timeout)
        if r.status_code >= 300:  # il corpo della risposta spiega la causa (es. HTTP 400 di un import fallito)
            raise RuntimeError(f"imports: {r.status_code} {r.text[:500]}")
        return r.json()["response_data"]["id"]

    src, ph["import"] = timed(post_import)
    ids.append(src)
    # proprieta' dell'OCED: Memgraph = Value / ActivityName; Neo4j = wyId / eventName
    ID_PROP, ACT_PROP = ("Value", "ActivityName") if BACKEND == "memgraph" else ("wyId", "eventName")
    cond = lambda op: [{"variant": "condition", "values": {"property": "attr_price", "operator": op, "value_type": "number", "value": "1000"}}]  # noqa: E731
    avg = [{"variant": "attribute", "values": {"name": "attr_price", "function": "AVG"}}]
    if famiglia == "om":
        steps = [{"variant": "ENTITIES", "values": {"ent_type": "obj_customers", "group_by": [ID_PROP]}},
                 {"variant": "ENTITIES", "values": {"ent_type": "obj_orders", "group_by": ["Type"], "filters": cond(">="), "attr_aggrs": avg}},
                 {"variant": "ENTITIES", "values": {"ent_type": "obj_orders", "group_by": ["Type"], "filters": cond("<"), "attr_aggrs": avg}},
                 {"variant": "EVENTS", "values": {"group_by": [ACT_PROP]}}]
    
    else:  # ocean_p2p: passi di ocean-lib/datasets/p2p/main.py (nomi SOUP: obj_<tipo>, attr_<proprieta'>, ActivityName)
        steps = [{"variant": "ENTITIES", "values": {"ent_type": "obj_material", "group_by": ["attr_Storage_Location_EKPO_LGORT"],
                                                    "attr_aggrs": [{"variant": "attribute", "values": {"name": "attr_Quantity_EKPO_MENGE", "function": "AVG"}},
                                                                   {"variant": "attribute", "values": {"name": "attr_Net_Price_EKPO_NETPR", "function": "SUM"}}]}},
                 {"variant": "ENTITIES", "values": {"ent_type": "obj_purchase_requisition", "group_by": ["attr_Purchasing_Group_EBAN_EKGRP"]}},
                 {"variant": "EVENTS", "values": {"group_by": [ACT_PROP]}}]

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
        out = subprocess.run(["docker", "inspect", "-f", "{{.HostConfig.Memory}}", f"eval-{tool}{'n' if (tool == 'v2' and BACKEND == 'neo4j') else ''}-engine"], capture_output=True, text=True, timeout=30).stdout.strip()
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


_NEO4J_AZZERATO = False  # in modalita' warm lo store viene azzerato solo alla prima run del processo


def neo4j_attendi(pw: str, tentativi: int = 150) -> None:
    for _ in range(tentativi):
        r = subprocess.run(["docker", "exec", "eval-neo4j", "cypher-shell", "-u", "neo4j", "-p", pw, "RETURN 1"], capture_output=True, text=True)
        if r.returncode == 0:
            return
        time.sleep(2)
    raise RuntimeError("Neo4j non risponde dopo il riavvio")


def neo4j_pulisci(mode: str, pw: str) -> None:
    """Svuota il database prima di una run (fuori dal tempo misurato).
    Cold, e prima run di una serie warm: si ferma Neo4j e si cancella lo store (indipendente dalla dimensione: la cancellazione con DETACH DELETE
    di un grafo da oltre un milione di eventi richiede piu' di 10 minuti ed e' risultata instabile). Run warm successive: Neo4j resta acceso
    (JVM e page cache caldi) e si cancella a blocchi, con nuovi tentativi; l'errore, se persiste, viene riportato."""
    global _NEO4J_AZZERATO
    if mode == "cold" or not _NEO4J_AZZERATO:
        subprocess.run(["docker", "stop", "-t", "300", "eval-neo4j"], check=True, capture_output=True)
        vol = subprocess.run(["docker", "inspect", "eval-neo4j", "--format", '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}'],
                             capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(["docker", "run", "--rm", "-v", f"{vol}:/data", "--entrypoint", "sh", "neo4j:5.26-community", "-c",
                        "rm -rf /data/databases/neo4j /data/transactions/neo4j"], check=True, capture_output=True)
        subprocess.run(["docker", "start", "eval-neo4j"], check=True, capture_output=True)
        neo4j_attendi(pw)
        _NEO4J_AZZERATO = True
        return
    ultimo = ""
    for _ in range(5):
        # prima le relazioni, poi i nodi, a blocchi grandi: su un grafo da 1 milione di eventi (7,6 milioni di relazioni) circa 11 minuti,
        # contro oltre 40 con DETACH DELETE a blocchi di 5.000 nodi
        for stmt in ("MATCH ()-[r]->() CALL { WITH r DELETE r } IN TRANSACTIONS OF 100000 ROWS",
                     "MATCH (n) CALL { WITH n DELETE n } IN TRANSACTIONS OF 100000 ROWS"):
            r = subprocess.run(["docker", "exec", "eval-neo4j", "cypher-shell", "-u", "neo4j", "-p", pw, stmt], capture_output=True, text=True)
            if r.returncode != 0:
                break
        if r.returncode == 0:
            return
        ultimo = (r.stderr or r.stdout or "")[-300:]
        time.sleep(30)
        neo4j_attendi(pw)
    raise RuntimeError("pulizia di Neo4j non riuscita: " + mask(ultimo))


def run_ocean(ds: str, a) -> tuple[dict, dict]:
    src = ROOT / "datasets" / "ocean_scale" / ds  # dataset generati da gen_ocean_scale.py (om_x<k>, ocean_p2p)
    if not src.exists():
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
    neo4j_pulisci(a.mode, pw)
    for old in (dst / "validation").glob("*.csv") if (dst / "validation").exists() else []:
        old.unlink()
    out, wall, peak = run_proc([str(PY_OCEAN), "main.py"], cwd=dst)
    bm = sorted((dst / "validation").glob("benchmark_*.csv"))
    if not bm:
        ultima = (out.strip().splitlines() or [""])[-1][:450]  # l'eccezione vera e' l'ultima riga dell'output, non l'inizio dello stack
        raise RuntimeError("ocean-lib: nessun benchmark prodotto. Errore: " + mask(ultima))
    steps = [float(r[-1]) for r in list(csv.reader(bm[-1].open(encoding="utf-8")))[1:]]
    ph = {f"step_{i}": s for i, s in enumerate(steps)}
    # TOTAL (penultima riga: step_5 con 4 passi) contiene gia' i passi e la finalizzazione; RELATIONSHIPS (ultima riga: step_6 con 4 passi) e' separata: aggregazione = TOTAL + RELATIONSHIPS
    # (le run del 2026-11-29 hanno aggregation_total = somma di tutte e 7 le voci, con doppio conteggio: summarize.py lo ricalcola)
    ph.update(aggregation_total=steps[-2] + steps[-1], wall_total=round(wall, 3))
    return ph, {"peak_rss_client_mib": peak}


def mask(txt: str) -> str:
    """Toglie dai messaggi salvati i valori segreti di .env (es. la password di Neo4j)."""
    f = ROOT / ".env"
    for l in (f.read_text().split() if f.exists() else []):
        if "=" in l and len(l.split("=", 1)[1]) >= 6:
            txt = txt.replace(l.split("=", 1)[1], "***")
    return txt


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
        if tool == "v2" and BACKEND == "neo4j":
            pw = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().split() if "=" in l)["NEO4J_EVAL_PASSWORD"]
            for _ in range(60):  # Neo4j deve rispondere a una query reale prima di cronometrare
                r = subprocess.run(["docker", "exec", "eval-v2n-database", "cypher-shell", "-u", "neo4j", "-p", pw, "RETURN 1"], capture_output=True, text=True)
                if r.returncode == 0:
                    break
                time.sleep(2)
            time.sleep(10)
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
        pw = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().split() if "=" in l)["NEO4J_EVAL_PASSWORD"]
        for _ in range(150):  # Neo4j deve rispondere a una query reale (con dataset grandi il recupero dura piu' di 15 s)
            r = subprocess.run(["docker", "exec", "eval-neo4j", "cypher-shell", "-u", "neo4j", "-p", pw, "RETURN 1"], capture_output=True, text=True)
            if r.returncode == 0:
                break
            time.sleep(2)
        time.sleep(5)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tool", required=True, choices=TOOLS)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--mode", choices=["cold", "warm"], default="cold")
    ap.add_argument("--final", action="store_true", help="misure valide (altrimenti dry run di 1 run)")
    ap.add_argument("--v2-path", choices=["csv", "ocel", "oced"], default="csv", help="oced = ponte OCEL->OCED su Memgraph con attributi + OCEAN equivalente a ocean-lib (order-management, om_x<k> e ocean_p2p)")
    ap.add_argument("--v2-ocean", action="store_true")
    ap.add_argument("--backend", choices=["memgraph", "neo4j"], default="memgraph", help="database di SOUP Studio per --v2-path oced: neo4j = Neo4j Enterprise (stack v2n, compose/v2n.override.yaml)")
    ap.add_argument("--ignore-cols", default="", type=lambda s: set(filter(None, s.split(","))))
    ap.add_argument("--prom-xmx", default="4G")
    ap.add_argument("--tag", default="", help="etichetta di variante aggiunta a 'variant' (es. ram8g, notimeout)")
    ap.add_argument("--http-timeout", type=int, default=7200, help="timeout HTTP per richiesta in secondi (default 7200)")
    ap.add_argument("--pause", type=int, default=0, help="secondi di attesa dopo ogni run (fuori dalla misura): serve a lasciare intervenire il GC di Memgraph tra cicli ravvicinati di import+cancellazione")
    ap.add_argument("--warmup-ds", default=None, help="dataset del warm-up (solo warm): es. v1.0 su 100k, il warm-up su un DB nuovo supera il timeout Memgraph, quindi si usa un dataset piccolo che crea l'indice Entity(Value)")
    a = ap.parse_args()
    global BACKEND
    BACKEND = a.backend
    if BACKEND == "neo4j":
        CONTAINERS["v2"] = ["eval-v2n-engine", "eval-v2n-database"]

    dry = not a.final
    runs = 1 if dry else a.runs
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{a.tool}-{a.dataset}"
    RAW.mkdir(parents=True, exist_ok=True)
    outp = RAW / f"bench_{run_id}.jsonl"
    meta = {"run_id": run_id, "tool": a.tool, "variant": a.tool + ("-" + a.v2_path if a.tool == "v2" else "") + ("-neo4j" if a.tool == "v2" and BACKEND == "neo4j" else "") + ("-" + a.tag if a.tag else ""), "dataset": a.dataset, "mode": a.mode, "dry_run": dry, "host": host_info(),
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
            attendi_alimentatore()
            if a.tool == "ocean" or (a.tool == "v2" and BACKEND == "neo4j"):
                heap = neo4j_heap("eval-neo4j" if a.tool == "ocean" else "eval-v2n-database")
            _PARTIAL.clear()
            row = {"type": "run", "run_id": run_id, "run": i - (1 if total > runs else 0) + 1, "warmup": warmup, "ts": datetime.now().isoformat(timespec="seconds")}
            try:
                phases, extra = TOOLS[a.tool]((a.warmup_ds if (warmup and a.warmup_ds) else a.dataset), a)
                row.update(ok=True, phases={k: round(v, 4) for k, v in phases.items()}, **extra)
            except (Exception, SystemExit) as e:  # noqa: BLE001
                row.update(ok=False, error=mask(f"{type(e).__name__}: {e}")[:600])
                if _PARTIAL:
                    row["phases_partial"] = {k: round(v, 4) for k, v in _PARTIAL.items()}  # fasi completate prima del fallimento (la fase in corso e' la successiva)
            if a.tool == "ocean" or (a.tool == "v2" and BACKEND == "neo4j"):
                row["neo4j_heap_max"] = heap
            row["ac_power_fine"] = ac_power()  # False = a un certo punto della run (o alla fine) il caricatore era scollegato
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
