"""ProM: (1) log del GC a 16G su un gradino riuscito (550k) e uno fallito (600k) per verificare la dimensione della generazione 'old';
(2) ProM con -Xmx24G per vedere QUANDO la RAM (RSS dell'albero di processi) supera 15.856 MiB (i 16 GB della VM Docker): il driver ferma il
processo oltre il limite, il gradino e' 'fallito per RAM'. Scala grossolana crescente, poi bisezione a multipli di 50k ordini.
Uso: .venv-bench/Scripts/python.exe -u scripts/pipeline_prom24.py   -> results/hyp/prom24.json"""
import glob, json, re, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
PY = R / ".venv-bench" / "Scripts" / "python.exe"
SYN = R / "datasets" / "synthetic"
STEP = 50_000
LADDER = [750_000, 1_000_000, 1_500_000, 2_000_000]  # scala classica (scala crescente): 500k ok -> 750k -> 1M ..., al primo fallimento bisezione a 50k
out = {"gc16": {}, "prom24": {"punti": {}}}


def name(n): return f"o2c_{n // 1000}k"


def ensure(n):
    if not (SYN / f"{name(n)}.json").exists():
        print(f"GEN {name(n)}", flush=True)
        subprocess.run([str(PY), str(R / "scripts" / "gen_ocel.py"), "--orders", str(n), "--out", str(SYN / name(n)), "--seed", "42"], check=True)


def latest(n):
    f = sorted(glob.glob(str(R / "results" / "raw" / f"bench_*-prom-{name(n)}.jsonl")))[-1]
    return Path(f).name, [json.loads(l) for l in open(f, encoding="utf-8")][-1]


def run(n, xmx, extra):
    ensure(n)
    print(f"RUN prom {name(n)} xmx{xmx} {' '.join(extra)}", flush=True)
    subprocess.run([str(PY), "-u", str(R / "scripts" / "stress.py"), "--tool", "prom", "--dataset", name(n), "--xmx", xmx, *extra])
    fn, r = latest(n)
    print(f"RESULT prom {name(n)} xmx{xmx} ok={r['ok']} rss={r['peak_rss_mib']} {(r.get('error') or '')[:70]}", flush=True)
    return fn, r


def save():
    (R / "results" / "hyp" / "prom24.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")


# 1) log del GC a 16G
for n in (550_000, 600_000):
    gl = R / "results" / "hyp" / f"h6_gc_{n // 1000}k_16g.log"
    fn, r = run(n, "16G", ["--gc-log", str(gl)])
    out["gc16"][name(n)] = {"file": fn, "ok": r["ok"], "rss": r["peak_rss_mib"], "gc_log": gl.name}
    save()

# 2) 24G con limite di RAM 15.856 MiB
L, F = 500_000, None  # 500k: gia' riuscito a 16G con 13.728 MiB (assunto ok anche a 24G, non rimisurato)
for n in LADDER:
    fn, r = run(n, "24G", ["--ram-limit-mib", "15856"])
    out["prom24"]["punti"][name(n)] = {"file": fn, "ok": r["ok"], "rss": r["peak_rss_mib"], "errore": (r.get("error") or "")[:120]}
    save()
    if r["ok"]:
        L = n
    else:
        F = n
        break
while F is not None and F - L > STEP:
    mid = round((L + F) / 2 / STEP) * STEP
    if mid <= L: mid = L + STEP
    if mid >= F: mid = F - STEP
    fn, r = run(mid, "24G", ["--ram-limit-mib", "15856"])
    out["prom24"]["punti"][name(mid)] = {"file": fn, "ok": r["ok"], "rss": r["peak_rss_mib"], "errore": (r.get("error") or "")[:120]}
    save()
    if r["ok"]: L = mid
    else: F = mid
out["prom24"]["limite"] = {"ultimo_ok_ordini": L, "primo_fallito_ordini": F}
save()
for ext in ("json", "csv"):
    for g in glob.glob(str(SYN / f"o2c_*k.{ext}")):
        m = re.search(r"o2c_(\d+)k\.", g)
        if m and int(m.group(1)) > 500 and not re.search(r"_(sv|a480|t27)", g):
            Path(g).unlink(missing_ok=True)
print(f"LIMIT prom24: ultimo ok {L:,} ordini, primo fallito {F if F is None else format(F, ',')} ordini", flush=True)
print("PROM24-DONE", flush=True)
