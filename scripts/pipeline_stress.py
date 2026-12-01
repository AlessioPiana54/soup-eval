"""Orchestratore della prova di rottura PM4Py e ProM, con raffinamento a 50k ordini (come per SOUP v2.0: 250k -> 300k -> 350k).
Metodo (scelta di progetto): un gradino fallisce SOLO se la RAM (RSS) supera 15.856 MiB (RAM della VM Docker) o il processo muore per memoria.
 - PM4Py: stress.py --ram-limit-mib 15856 (il driver ferma il processo se supera il limite)
 - ProM : -Xmx16G (stessa configurazione di tutte le misure), sforamento di RSS solo annotato
Per ogni strumento: scala grossolana crescente fino al primo fallimento F; poi bisezione fra l'ultimo ok L e F fino a F - L <= 50k ordini.
Uso: .venv-bench/Scripts/python.exe -u scripts/pipeline_stress.py   (scrive results/stress_limits.json)"""
import glob, json, re, subprocess, sys, time
from pathlib import Path

R = Path(__file__).resolve().parent.parent
PY = R / ".venv-bench" / "Scripts" / "python.exe"
STEP = 50_000
SYN = R / "datasets" / "synthetic"
LADDER = {"pm4py": [350_000, 500_000, 750_000, 1_000_000, 1_500_000, 2_000_000, 3_000_000, 4_000_000],
          "prom": [750_000, 1_000_000, 1_500_000, 2_000_000, 3_000_000, 4_000_000, 6_000_000]}
OPTS = {"pm4py": ["--ram-limit-mib", "15856"], "prom": ["--xmx", "16G"]}
VALID_FROM = "20261130-034311"  # primo run PM4Py col metodo finale (i precedenti col tetto rigido sono in superseded_hardcap)


def name(n): return f"o2c_{n // 1000}k"


def known():
    """Esiti gia' misurati col metodo finale: {(tool, n): (ok, peak_rss, file)}."""
    out = {}
    for f in sorted(glob.glob(str(R / "results" / "raw" / "bench_20261130-*.jsonl"))):
        m = re.match(r"bench_(\d{8}-\d{6})-(pm4py|prom)-o2c_(\d+)k\.jsonl", Path(f).name)
        if not m or m.group(1) < VALID_FROM[:15] and m.group(2) == "pm4py":
            continue
        run = [json.loads(l) for l in open(f, encoding="utf-8")][-1]
        out[(m.group(2), int(m.group(3)) * 1000)] = (run["ok"], run.get("peak_rss_mib"), Path(f).name)
    return out


def ensure(n):
    f = SYN / f"{name(n)}.json"
    if not f.exists():
        print(f"GEN {name(n)}", flush=True)
        subprocess.run([str(PY), str(R / "scripts" / "gen_ocel.py"), "--orders", str(n), "--out", str(SYN / name(n)), "--seed", "42"], check=True)


def cleanup(n):
    if n > 500_000:  # rigenerabili (seed 42): si liberano i file piu' grandi
        for ext in ("json", "csv"):
            (SYN / f"{name(n)}.{ext}").unlink(missing_ok=True)


def run(tool, n):
    ensure(n)
    print(f"RUN {tool} {name(n)}", flush=True)
    subprocess.run([str(PY), "-u", str(R / "scripts" / "stress.py"), "--tool", tool, "--dataset", name(n), *OPTS[tool]])
    res = known().get((tool, n))
    cleanup(n)
    if res is None:
        raise SystemExit(f"nessun risultato per {tool} {name(n)}")
    print(f"RESULT {tool} {name(n)} ok={res[0]} rss={res[1]}", flush=True)
    return res[0]


def search(tool):
    kn = {n: v[0] for (t, n), v in known().items() if t == tool}
    L = max([n for n, ok in kn.items() if ok], default=0)
    F = None
    for n in LADDER[tool]:
        if n <= L:
            continue
        ok = kn[n] if n in kn else run(tool, n)
        if ok:
            L = n
        else:
            F = n
            break
    while F is not None and F - L > STEP:
        mid = round((L + F) / 2 / STEP) * STEP
        if mid <= L: mid = L + STEP
        if mid >= F: mid = F - STEP
        if run(tool, mid):
            L = mid
        else:
            F = mid
    return L, F


if __name__ == "__main__":
    limits = {}
    for tool in ("pm4py", "prom"):
        L, F = search(tool)
        limits[tool] = {"ultimo_ok_ordini": L, "primo_fallito_ordini": F, "gap_ordini": (F - L) if F else None}
        print(f"LIMIT {tool}: ultimo ok {L:,} ordini, primo fallito {F if F is None else format(F, ',')} ordini", flush=True)
        (R / "results" / "stress_limits.json").write_text(json.dumps({"known": {f"{t}:{n}": list(v) for (t, n), v in known().items()}, "limits": limits}, indent=1), encoding="utf-8")
    print("STRESS-DONE", flush=True)
