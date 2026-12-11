"""Prova di rottura dell'aggregazione OCEAN: ocean-lib (Neo4j), SOUP Studio su Memgraph, SOUP Studio su Neo4j.
Stesso metodo delle prove di scala di PM4Py, ProM e SOUP Studio (pipeline_stress.py): una run cold per gradino; scala grossolana crescente
fino al primo fallimento F; poi bisezione fra l'ultimo gradino riuscito L e F fino a F - L <= 50.000 ordini.
Il dataset e' order-management replicato k volte (om_x<k>): una copia = 2.000 ordini, quindi 50.000 ordini = 25 copie (om_x25 = 50k ordini).
Un gradino fallisce se la run termina con errore (memoria esaurita, processo ucciso, timeout) OPPURE se il picco di RAM dei container supera quella
della VM Docker (15.856 MiB): e' lo stesso criterio delle prove di PM4Py, ProM e SOUP Studio.
Gli esiti gia' misurati (serie finali e gradini precedenti) non vengono ripetuti.
Uso: .venv-bench/Scripts/python.exe -u scripts/pipeline_stress_ocean.py [--tools ocean memgraph neo4j]   (scrive results/stress_limits_ocean.json)"""
import argparse
import glob
import json
import re
import shutil
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parent.parent
PY = R / ".venv-bench" / "Scripts" / "python.exe"
PY_GEN = R / ".venv-ocean" / "Scripts" / "python.exe"
STEP = 50_000                 # scarto massimo ammesso tra ultimo ok e primo fallito, in ordini (come per gli altri strumenti)
ORDINI_PER_COPIA = 2_000      # ordini di order-management
LADDER = [150_000, 200_000, 300_000, 500_000, 750_000, 1_000_000, 1_500_000, 2_000_000, 3_000_000]  # tutti multipli di 50.000
TOOLS = {  # nome -> (argomenti di bench.py, variante base nei file raw)
    "ocean": (["--tool", "ocean"], "ocean"),
    "memgraph": (["--tool", "v2", "--v2-path", "oced"], "v2-oced"),
    "neo4j": (["--tool", "v2", "--v2-path", "oced", "--backend", "neo4j"], "v2-oced-neo4j"),
}


def nome(n):
    return f"om_x{n // ORDINI_PER_COPIA}"


def known(base):
    """{ordini: ok} dalle serie cold gia' misurate (qualsiasi run non di riscaldamento): ok se almeno una run e' riuscita."""
    out = {}
    for f in sorted(glob.glob(str(R / "results" / "raw" / "bench_*.jsonl"))):
        righe = [json.loads(x) for x in open(f, encoding="utf-8") if x.strip()]
        if not righe or righe[0].get("type") != "meta":
            continue
        meta = righe[0]
        if meta.get("mode") != "cold" or not (meta["variant"] == base + "-ocean" or meta["variant"] == base + "-stress" or (base == "ocean" and meta["variant"] in ("ocean", "ocean-stress"))):
            continue
        m = re.fullmatch(r"om_x(\d+)", meta["dataset"])
        runs = [r for r in righe[1:] if r.get("type") == "run" and not r.get("warmup")]
        if not m or not runs or meta.get("dry_run"):
            continue
        n = int(m.group(1)) * ORDINI_PER_COPIA
        out[n] = out.get(n, True) and gradino_ok(runs)
    return out


RAM_LIMITE_MIB = 15_856  # RAM della VM Docker: stesso criterio delle prove di PM4Py, ProM e SOUP Studio (oltre = fallimento)


def ram_totale(run):
    """Picco di RAM dei container della run (MiB): somma simultanea se registrata, altrimenti somma dei picchi (stima per eccesso)."""
    pm = run.get("peak_mem_mib") or {}
    if "_totale_simultaneo" in pm:
        return pm["_totale_simultaneo"]
    return sum(v for k, v in pm.items() if not k.startswith("_"))


def gradino_ok(runs):
    """Un gradino riesce se tutte le run terminano senza errore E la RAM media dei container non supera quella della VM Docker."""
    if not runs or not all(r.get("ok") for r in runs):
        return False
    rams = [ram_totale(r) for r in runs]
    return (sum(rams) / len(rams)) <= RAM_LIMITE_MIB


def ensure(n):
    if not (R / "datasets" / "synthetic" / f"{nome(n)}.json").exists():
        print(f"GEN {nome(n)}", flush=True)
        subprocess.run([str(PY_GEN), str(R / "scripts" / "gen_ocean_scale.py"), "--src", "order-management", "--factor", str(n // ORDINI_PER_COPIA), "--name", nome(n)], check=True)


def cleanup(n):
    if n > 500_000:  # rigenerabili in modo deterministico: si liberano i file piu' grandi
        (R / "datasets" / "synthetic" / f"{nome(n)}.json").unlink(missing_ok=True)
        shutil.rmtree(R / "datasets" / "ocean_scale" / nome(n), ignore_errors=True)
        shutil.rmtree(R / "ocean-run" / nome(n), ignore_errors=True)


def run(tool, n):
    args, base = TOOLS[tool]
    ensure(n)
    print(f"RUN {tool} {nome(n)}", flush=True)
    subprocess.run([str(PY), "-u", str(R / "scripts" / "bench.py"), *args, "--dataset", nome(n), "--mode", "cold", "--runs", "1", "--final", "--tag", "stress"])
    ok = known(base).get(n)
    cleanup(n)
    if ok is None:
        raise SystemExit(f"nessun risultato per {tool} {nome(n)}")
    print(f"RESULT {tool} {nome(n)} ok={ok}", flush=True)
    return ok


def search(tool):
    kn = known(TOOLS[tool][1])
    L = max([n for n, ok in kn.items() if ok], default=0)
    F = min([n for n, ok in kn.items() if not ok and n > L], default=None)
    if F is None:
        for n in LADDER:
            if n <= L:
                continue
            if run(tool, n):
                L = n
            else:
                F = n
                break
    while F is not None and F - L > STEP:
        mid = round((L + F) / 2 / STEP) * STEP
        if mid <= L:
            mid = L + STEP
        if mid >= F:
            mid = F - STEP
        if run(tool, mid):
            L = mid
        else:
            F = mid
    return L, F


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tools", nargs="*", default=list(TOOLS), choices=list(TOOLS))
    a = ap.parse_args()
    out = R / "results" / "stress_limits_ocean.json"
    limits = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    for tool in a.tools:
        subprocess.run(["docker", "stop", "eval-neo4j", "eval-v2-engine", "eval-v2-database", "eval-v2n-engine", "eval-v2n-database"], capture_output=True)
        L, F = search(tool)
        limits[tool] = {"ultimo_ok_ordini": L, "primo_fallito_ordini": F, "gap_ordini": (F - L) if F else None}
        print(f"LIMIT {tool}: ultimo ok {L:,} ordini, primo fallito {F if F is None else format(F, ',')} ordini", flush=True)
        out.write_text(json.dumps(limits, indent=1), encoding="utf-8")
    print("STRESS-OCEAN-DONE", flush=True)
