"""H5 - riga 266 del capitolo: a 250k la somma dei picchi di motore (12.646 MiB) e Memgraph (6.325 MiB) supera la VM (15,5 GiB): picchi non simultanei? swap?
Ripete la run v2.0 csv cold su o2c_250k (1 run) con un campionatore sincrono: a ogni ciclo legge UNA volta la memoria di entrambi i container
(docker stats) e la memoria/swap della VM (/proc/meminfo di un container). Calcola il picco della SOMMA simultanea contro la somma dei picchi singoli.
Uso: .venv-bench/Scripts/python.exe -u scripts/exp_h5_sync.py [dataset=o2c_250k]   -> results/hyp/h5_sync_<dataset>.csv/.json (+ run in results/raw con tag sync)"""
import csv, json, re, subprocess, sys, threading, time
from pathlib import Path
R = Path(__file__).resolve().parent.parent
ds = sys.argv[1] if len(sys.argv) > 1 else "o2c_250k"
rows, stop = [], threading.Event()


def mib(s):
    m = re.match(r"([\d.]+)\s*([KMG]i?B)", s)
    v, u = float(m.group(1)), m.group(2)
    return v / 1024 if u.startswith("K") else v * 1024 if u.startswith("G") else v


def meminfo():
    r = subprocess.run(["docker", "exec", "eval-v2-engine", "cat", "/proc/meminfo"], capture_output=True, text=True)
    d = {k: int(v) / 1024 for k, v in re.findall(r"^(\w+):\s+(\d+) kB", r.stdout, re.M)}
    return d.get("MemTotal"), d.get("MemAvailable"), d.get("SwapTotal"), d.get("SwapFree")


def sampler():
    t0 = time.time()
    while not stop.is_set():
        s = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}}|{{.MemUsage}}", "eval-v2-engine", "eval-v2-database"], capture_output=True, text=True).stdout
        v = {}
        for line in s.splitlines():
            try:
                n, u = line.split("|"); v[n] = mib(u.split("/")[0].strip())
            except Exception:  # noqa: BLE001
                pass
        mt, ma, st, sf = meminfo() if "eval-v2-engine" in v else (None,) * 4
        rows.append({"t": round(time.time() - t0, 1), "engine": v.get("eval-v2-engine"), "db": v.get("eval-v2-database"),
                     "sum": (v.get("eval-v2-engine", 0) + v.get("eval-v2-database", 0)) if v else None,
                     "vm_available": ma, "swap_used": (st - sf) if st is not None else None})


th = threading.Thread(target=sampler, daemon=True); th.start()
p = subprocess.run([str(R / ".venv-bench/Scripts/python.exe"), "-u", str(R / "scripts/bench.py"), "--tool", "v2", "--dataset", ds, "--mode", "cold",
                    "--runs", "1", "--final", "--v2-path", "csv", "--tag", "sync"], capture_output=True, text=True)
stop.set(); th.join(timeout=30)
out = R / "results" / "hyp"; out.mkdir(parents=True, exist_ok=True)
with open(out / f"h5_sync_{ds}.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["t", "engine", "db", "sum", "vm_available", "swap_used"]); w.writeheader(); w.writerows(rows)
valid = [r for r in rows if r["sum"] is not None]
res = {"dataset": ds, "campioni": len(valid), "picco_motore": max((r["engine"] or 0 for r in valid), default=None), "picco_db": max((r["db"] or 0 for r in valid), default=None),
       "somma_dei_picchi_singoli": None, "picco_somma_simultanea": max((r["sum"] for r in valid), default=None),
       "swap_massimo_usato_mib": max((r["swap_used"] or 0 for r in valid), default=None), "ram_vm_disponibile_minima_mib": min((r["vm_available"] for r in valid if r["vm_available"] is not None), default=None),
       "bench_tail": (p.stdout + p.stderr)[-400:]}
if valid:
    res["somma_dei_picchi_singoli"] = round(res["picco_motore"] + res["picco_db"], 1)
json.dump(res, open(out / f"h5_sync_{ds}.json", "w", encoding="utf-8"), indent=1)
print(json.dumps(res, ensure_ascii=False))
