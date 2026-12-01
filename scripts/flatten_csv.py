#!/usr/bin/env python
"""OCEL 2.0 JSON -> CSV piatto per SOUP v1.0 / csv_ekg (una riga per evento, una colonna per tipo di oggetto, id multipli separati da virgola).
Perdite DICHIARATE: qualifier evento-oggetto, relazioni O2O, attributi di eventi e oggetti non sono rappresentati.
Adattamenti: spazi e caratteri non [A-Za-z0-9_] in nomi di colonna e attivita' -> '_' (header senza spazi richiesto dalla v1.0);
timestamp -> UTC senza timezone (csv_ekg rifiuta gli offset). La mappatura dei nomi e' scritta in <out>.mapping.json.
Uso: python flatten_csv.py <ocel2.json> <out.csv>"""
import json, re, sys, warnings
from pathlib import Path
warnings.filterwarnings("ignore")
import pandas as pd, pm4py

src, out = Path(sys.argv[1]), Path(sys.argv[2])
o = pm4py.read_ocel2_json(str(src))
san = lambda s: re.sub(r"[^A-Za-z0-9_]", "_", str(s))
types = sorted(o.objects["ocel:type"].unique())
cols = {t: san(t) for t in types}
assert len(set(cols.values())) == len(cols), "collisione di nomi colonna dopo la sanificazione"
acts = {a: san(a) for a in o.events["ocel:activity"].unique()}
ev = o.events[["ocel:eid", "ocel:timestamp", "ocel:activity"]].copy()
ts = pd.to_datetime(ev["ocel:timestamp"], utc=True).dt.tz_localize(None)
ev["timestamp"] = ts.dt.strftime("%Y-%m-%dT%H:%M:%S.%f").str.replace(r"\.?0+$", "", regex=True)
ev["activity"] = ev["ocel:activity"].map(acts)
rel = o.relations[["ocel:eid", "ocel:oid", "ocel:type"]].drop_duplicates()
piv = rel.groupby(["ocel:eid", "ocel:type"])["ocel:oid"].agg(",".join).unstack("ocel:type")
df = ev.set_index("ocel:eid").join(piv).reset_index()
df = df.rename(columns={"ocel:eid": "event_id"}).rename(columns=cols)
df = df.sort_values(["timestamp", "event_id"])[["event_id", "timestamp", "activity"] + [cols[t] for t in types]]
bad = [i for i in df["event_id"].astype(str) if "," in i]
assert not bad, "ID evento con virgole"
df.to_csv(out, index=False, encoding="utf-8")
out.with_suffix(".mapping.json").write_text(json.dumps({"columns": cols, "activities": acts, "events": len(df)}, indent=1), encoding="utf-8")
print(out.name, len(df), "righe,", len(types), "tipi oggetto")
