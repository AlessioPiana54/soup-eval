"""H2 (parte 2) - il tempo di ProM scala male col numero di tipi di evento / di oggetto? Si parte da o2c_100k (781.276 eventi, 6 tipi di evento,
5 tipi di oggetto) e si producono due varianti con GLI STESSI eventi e relazioni, cambiando solo la cardinalita' dei tipi:
  _a480 : i tipi di evento diventano <attivita>__<k> con k = crc32(id ordine) % 80  -> 6*80 = 480 tipi di evento (come i 482 di aoe-medium-100)
  _t27  : il tipo di oggetto 'item' diventa item_<j> con j = crc32(id oggetto) % 23   -> 4 + 23 = 27 tipi di oggetto (come i 27 di aoe-medium-100)
Il processo risultante non e' quello di aoe-medium-100 (resta sintetico): serve a isolare l'effetto della cardinalita' dei tipi a parita' di eventi.
Uso: .venv-bench/Scripts/python.exe -I scripts/exp_h2_variants.py   (scrive datasets/synthetic/o2c_100k_a480.json e o2c_100k_t27.json)"""
import json, zlib
from pathlib import Path
R = Path(__file__).resolve().parent.parent
SYN = R / "datasets" / "synthetic"
d = json.load(open(SYN / "o2c_100k.json", encoding="utf-8"))

# variante a480
a = json.loads(json.dumps(d))
types = []
for e in a["events"]:
    order = next((r["objectId"] for r in e["relationships"] if r["qualifier"] == "order"), e["relationships"][0]["objectId"])
    e["type"] = f"{e['type']}__{zlib.crc32(order.encode()) % 80}"
    types.append(e["type"])
a["eventTypes"] = [{"name": t, "attributes": []} for t in sorted(set(types))]
json.dump(a, open(SYN / "o2c_100k_a480.json", "w", encoding="utf-8"), separators=(",", ":"))
print("a480: tipi di evento", len(a["eventTypes"]), "eventi", len(a["events"]), flush=True)
del a

# variante t27
t = d
for o in t["objects"]:
    if o["type"] == "item":
        o["type"] = f"item_{zlib.crc32(o['id'].encode()) % 23}"
ids = {o["id"]: o["type"] for o in t["objects"]}
for e in t["events"]:
    for r in e["relationships"]:
        if r["qualifier"] == "item":
            r["qualifier"] = ids[r["objectId"]]
t["objectTypes"] = [{"name": n, "attributes": []} for n in sorted({o["type"] for o in t["objects"]})]
json.dump(t, open(SYN / "o2c_100k_t27.json", "w", encoding="utf-8"), separators=(",", ":"))
print("t27: tipi di oggetto", len(t["objectTypes"]), flush=True)
