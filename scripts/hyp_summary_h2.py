"""Riepilogo H2 (varianti): tempi per strumento e variante, da results/raw/bench_20261130-*-{prom,pm4py}-o2c_100k*.jsonl."""
import collections, glob, json, os, re, statistics as st
rows = collections.defaultdict(list)
for f in sorted(glob.glob(os.path.join("results", "raw", "bench_20261130-*-o2c_100k*.jsonl"))):
    m = re.match(r"bench_(\d{8}-\d{6})-(pm4py|prom)-(o2c_100k\w*)\.jsonl", os.path.basename(f))
    if not m:
        continue
    r = [json.loads(l) for l in open(f, encoding="utf-8")][-1]
    rows[(m.group(2), m.group(3))].append((m.group(1), r))
for k in sorted(rows):
    for ts, r in rows[k]:
        ph = r.get("phases") or r.get("phases_partial")
        print(k, ts, "ok" if r["ok"] else "FALLITO", "rss", r["peak_rss_mib"], ph, (r.get("error") or "")[:90])
print()
for (tool, ds), lst in sorted(rows.items()):
    oks = [r["phases"] for _, r in lst if r["ok"]]
    if oks:
        keys = [k for k in oks[0] if k != "wall_total"]
        print(tool, ds, {k: round(st.median(p[k] for p in oks), 1) for k in keys}, "n", len(oks))
