"""Prova di rottura per PM4Py e ProM (una run cold per gradino, processo nuovo, nessun tetto salvo RAM host / -Xmx).
Uso: .venv-bench/Scripts/python.exe -u scripts/stress.py --tool pm4py|prom --dataset <nome> [--xmx 16G] [--timeout 14400]
Scrive results/raw/bench_<ts>-<tool>-<dataset>.jsonl nello stesso formato del banco (variant = <tool>-stress...),
con phases (se completa) o phases_partial + error (se fallisce). Registra il picco RSS dell'albero di processi e la RAM libera di sistema."""
import argparse, json, re, subprocess, sys, threading, time, datetime as dt
from pathlib import Path
import psutil
sys.path.insert(0, str(Path(__file__).parent))
import bench  # noqa: E402  (solo helper: find, ROOT, PY_PM4PY, BASH)

ap = argparse.ArgumentParser()
ap.add_argument("--tool", required=True, choices=["pm4py", "prom"])
ap.add_argument("--dataset", required=True)
ap.add_argument("--xmx", default="16G")
ap.add_argument("--timeout", type=int, default=14400)
ap.add_argument("--cap-mib", type=int, default=0, help="(NON USATO nel metodo finale) tetto rigido di memoria impegnata via Job Object; 0 = nessun tetto")
ap.add_argument("--ram-limit-mib", type=int, default=0, help="limite di RAM (RSS dell'albero di processi, MiB): se lo supera il processo viene fermato e la run e' un fallimento 'RAM oltre il limite'; 0 = nessun limite (solo annotazione). Riferimento: RAM della VM Docker = 15856")
ap.add_argument("--gc-log", default="", help="(solo prom) file dove salvare il log del GC")
a = ap.parse_args()

R = bench.ROOT
f = bench.find(a.dataset, "json")
if a.tool == "pm4py":
    cmd = [str(bench.PY_PM4PY), "-I", str(R / "scripts" / "stress_pm4py_worker.py"), str(f)]
else:
    script = R / "tools" / "scripts" / "gen" / f"{a.dataset}.txt"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(f'log = import_ocel_2_0_from_json("{f.as_posix()}");\nmodel = oc_pm_discovery(log);\n', encoding="utf-8")
    cmd = [bench.BASH, (R / "tools" / "scripts" / "prom_run.sh").as_posix(), script.as_posix(), a.xmx]
    if a.gc_log:  # log del garbage collector (JDK 8: PrintGCDetails) per analizzare le dimensioni delle generazioni dell'heap
        Path(a.gc_log).parent.mkdir(parents=True, exist_ok=True)
        cmd = [bench.BASH, (R / "tools" / "scripts" / "prom_run_gc.sh").as_posix(), script.as_posix(), a.xmx, Path(a.gc_log).resolve().as_posix()]

if a.cap_mib > 0:  # tetto (Job Object) solo al processo figlio, tramite lanciatore: il driver resta fuori e puo' registrare il fallimento
    cmd = [sys.executable, str(Path(__file__).parent / "capped_run.py"), str(a.cap_mib), *cmd]
start = dt.datetime.now()
t0 = time.perf_counter()
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
chunks = []


def _reader():
    for line in p.stdout:  # lettura incrementale: serve a vedere un OutOfMemoryError mentre la JVM e' ancora appesa
        chunks.append(line)


th = threading.Thread(target=_reader, daemon=True); th.start()
oom_seen_at = None
root = psutil.Process(p.pid)
peak, peak_commit, minfree, timed_out, over_limit = 0.0, 0.0, 1e9, False, False
while p.poll() is None:
    try:
        procs = [root, *root.children(recursive=True)]
        cur = sum(c.memory_info().rss for c in procs) / 2**20
        peak = max(peak, cur)
        peak_commit = max(peak_commit, sum(c.memory_info().private for c in procs) / 2**20)  # solo informativo
        if a.ram_limit_mib and cur > a.ram_limit_mib:  # la RAM serve piu' del limite: il gradino e' un fallimento
            over_limit = True
            for c in root.children(recursive=True):
                c.kill()
            p.kill(); break
    except (psutil.Error, OSError):
        pass
    if a.tool == "prom":  # dopo un OutOfMemoryError la JVM di ProM puo' restare appesa (osservato su o2c_750k): 120 s di tolleranza, poi si chiude
        if oom_seen_at is None and any("OutOfMemoryError" in c for c in chunks[-200:]):
            oom_seen_at = time.perf_counter()
        if oom_seen_at is not None and time.perf_counter() - oom_seen_at > 120:
            for c in root.children(recursive=True):
                c.kill()
            p.kill(); break
    minfree = min(minfree, psutil.virtual_memory().available / 2**20)
    if time.perf_counter() - t0 > a.timeout:
        timed_out = True
        for c in root.children(recursive=True):
            c.kill()
        p.kill(); break
    time.sleep(0.5)
th.join(timeout=30)
wall = time.perf_counter() - t0
out = "".join(chunks)
if a.tool == "pm4py":
    ph = {m.group(1): float(m.group(2)) for m in re.finditer(r"^PHASE (\w+) ([\d.]+)$", out, re.M)}
    ph.pop("start", None); done = ph.pop("done", None) is not None
else:
    ph = {m.group(1): int(m.group(2)) / 1000 for m in re.finditer(r"End plug-in (.+?), took (\d+) milliseconds", out)}
    ph = {{"Import OCEL 2.0 from JSON": "import_ocel", "OC-PM Discovery": "oc_pm_discovery"}.get(k, k): v for k, v in ph.items()}
    done = "oc_pm_discovery" in ph and "OutOfMemoryError" not in out
ok = done and p.returncode == 0 and not timed_out and not over_limit
ph["wall_total"] = round(wall, 3)
err = None
if not ok:
    kind = f"RAM oltre il limite di {a.ram_limit_mib} MiB (RSS {peak:.0f} MiB), processo fermato dal driver" if over_limit else "timeout" if timed_out else ("OutOfMemoryError (JVM)" if "OutOfMemoryError" in out else
           "MemoryError (Python)" if "MemoryError" in out else f"exit code {p.returncode}")
    err = f"{kind}; coda output: " + out[-600:].replace("\n", " | ")
tag = f"{a.tool}-stress-ram{a.ram_limit_mib or 'none'}" + (f"-cap{a.cap_mib}" if a.cap_mib else "") +(f"-xmx{a.xmx}" if a.tool == "prom" else "")
rid = f"{start:%Y%m%d-%H%M%S}-{a.tool}-{a.dataset}"
host = {"platform": sys.platform, "cores": psutil.cpu_count(), "ram_gb": round(psutil.virtual_memory().total / 2**30, 1),
        "ram_available_mib_at_start": None}
meta = {"type": "meta", "run_id": rid, "tool": a.tool, "variant": tag, "dataset": a.dataset, "mode": "cold", "dry_run": False,
        "host": host, "cap_mib": a.cap_mib, "args": vars(a), "file_bytes": f.stat().st_size}
run = {"type": "run", "run_id": rid, "run": 1, "warmup": False, "ts": start.isoformat(timespec="seconds"), "ok": ok,
       "peak_rss_mib": round(peak, 1), "peak_commit_mib": round(peak_commit, 1),"min_available_ram_mib": round(minfree, 1), "xmx": a.xmx if a.tool == "prom" else None}
REF = 15856  # RAM della VM Docker
if not a.ram_limit_mib and peak > REF:  # criterio: solo la RAM (RSS); PM4Py ha ram_limit e viene fermato, qui resta ProM
    run["note"] = f"picco RSS {peak:.0f} MiB oltre i {REF} MiB della VM Docker (limite non imposto, heap -Xmx{a.xmx})"
run["phases" if ok else "phases_partial"] = ph
if err:
    run["error"] = err
if oom_seen_at is not None:
    run["note"] = "OutOfMemoryError dell'heap della JVM; processo chiuso dal driver 120 s dopo l'errore (la JVM resta appesa): wall_total include l'attesa, i tempi delle fasi non sono significativi"
(R / "results" / "raw" / f"bench_{rid}.jsonl").write_text(json.dumps(meta) + "\n" + json.dumps(run) + "\n", encoding="utf-8")
print(json.dumps({k: run[k] for k in run if k not in ("type", "run_id")}, ensure_ascii=False))
