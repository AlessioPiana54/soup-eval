"""Analisi dei log del GC di ProM (JDK 8, Parallel GC): dimensioni delle generazioni dell'heap e stato all'ultimo Full GC.
Ipotesi: con -Xmx16G il garbage collector parallelo riserva alla generazione 'old' (dati che restano a lungo) circa due terzi dell'heap
(NewRatio=2, ~10.900 MiB) e l'OutOfMemoryError arriva quando la old e' piena anche se la young ha spazio: per questo l'RSS resta a ~13 GB.
Uso: .venv-bench/Scripts/python.exe -I scripts/exp_h6_gc_parse.py <gc.log> ...   -> stampa JSON per file"""
import json, re, sys
OLD = re.compile(r"\[ParOldGen: (\d+)K->(\d+)K\((\d+)K\)\]")
YNG = re.compile(r"\[PSYoungGen: (\d+)K->(\d+)K\((\d+)K\)\]")
TOT = re.compile(r"(\d+)K->(\d+)K\((\d+)K\), [\d.]+ secs\]")  # riepilogo heap totale (ultimo gruppo prima di 'secs')
for path in sys.argv[1:]:
    txt = open(path, encoding="utf-8", errors="replace").read()
    old = [tuple(map(int, m.groups())) for m in OLD.finditer(txt)]
    yng = [tuple(map(int, m.groups())) for m in YNG.finditer(txt)]
    full = [l for l in txt.splitlines() if "Full GC" in l]
    last = full[-1] if full else ""
    lo, ly = OLD.search(last), YNG.search(last)
    mib = lambda k: round(k / 1024, 1)
    res = {"file": path, "righe_gc": len(txt.splitlines()), "full_gc": len(full),
           "old_capacita_max_mib": mib(max((c for *_, c in old), default=0)), "young_capacita_max_mib": mib(max((c for *_, c in yng), default=0)),
           "old_usata_max_mib": mib(max((u for _, u, _ in old), default=0)), "young_usata_max_mib": mib(max((u for _, u, _ in yng), default=0)),
           "ultimo_full_gc": last[:300],
           "ultimo_full_gc_old": {"prima_mib": mib(int(lo.group(1))), "dopo_mib": mib(int(lo.group(2))), "capacita_mib": mib(int(lo.group(3)))} if lo else None,
           "ultimo_full_gc_young": {"prima_mib": mib(int(ly.group(1))), "dopo_mib": mib(int(ly.group(2))), "capacita_mib": mib(int(ly.group(3)))} if ly else None,
           "xmx_16g_mib": 16384, "due_terzi_di_16g_mib": round(16384 * 2 / 3, 1)}
    print(json.dumps(res, ensure_ascii=False, indent=1))
