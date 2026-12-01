#!/usr/bin/env python
"""Generatore sintetico di log object-centric (order-to-cash) a scala configurabile.

Produce lo STESSO log in due formati:
  - OCEL 2.0 JSON  (per ProM, PM4Py, SOUP v2.0 `ocel.*`)
  - CSV piatto     (per SOUP v1.0 e `csv_ekg`: header senza spazi, timestamp ISO senza timezone,
                    attivita' senza spazi, UTF-8, virgola, riferimenti multipli separati da virgola)

Tipi di oggetto: order, item, package, customer, invoice. Attivita' (senza spazi):
  create_order, pick_item, pack_items, ship_package, send_invoice, receive_payment.
Scrittura in streaming (memoria costante): regge milioni di eventi.
Deterministico: stesso --seed e --orders => file identici.

Uso: python gen_ocel.py --orders 10000 --out ../datasets/synthetic/o2c_10k [--seed 42]
Crea <out>.json, <out>.csv e <out>.meta.json (conteggi reali di eventi/oggetti).
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

ACTIVITIES = ["create_order", "pick_item", "pack_items", "ship_package", "send_invoice", "receive_payment"]
OBJECT_TYPES = ["order", "item", "package", "customer", "invoice"]
EPOCH = datetime(2024, 1, 1, 8, 0, 0)


def iso(dt: datetime, z: bool) -> str:
    s = dt.strftime("%Y-%m-%dT%H:%M:%S")
    return s + "Z" if z else s


def generate(n_orders: int, seed: int, single_valued: bool = False):
    """Genera (eventi, oggetti) come iteratori; un evento = (id, activity, datetime, {tipo: [object ids]})."""
    rnd = random.Random(seed)
    n_customers = max(10, n_orders // 20)
    t = EPOCH
    events = []  # ordinati per tempo alla fine di ciascun ordine; l'ordinamento globale e' fatto da sort
    objects: dict[str, str] = {}
    for c in range(n_customers):
        objects[f"c{c}"] = "customer"
    eid = 0
    for o in range(n_orders):
        t += timedelta(seconds=rnd.randint(30, 600))
        oid = f"o{o}"
        objects[oid] = "order"
        cust = f"c{rnd.randrange(n_customers)}"
        n_items = 1 if single_valued else rnd.choice([1, 1, 2, 2, 3, 4, 5])
        items = [f"i{o}_{k}" for k in range(n_items)]
        for it in items:
            objects[it] = "item"
        eid += 1
        events.append((eid, "create_order", t, {"order": [oid], "customer": [cust], "item": items}))
        tt = t
        for it in items:
            tt += timedelta(minutes=rnd.randint(5, 240))
            eid += 1
            events.append((eid, "pick_item", tt, {"item": [it], "order": [oid]}))
        # imballo: gli item sono divisi in 1-2 pacchi
        n_pk = 1 if single_valued or n_items < 3 or rnd.random() < 0.6 else 2
        groups = [items[i::n_pk] for i in range(n_pk)]
        pk_times = []
        for g, grp in enumerate(groups):
            pid = f"p{o}_{g}"
            objects[pid] = "package"
            tt += timedelta(minutes=rnd.randint(10, 180))
            eid += 1
            events.append((eid, "pack_items", tt, {"package": [pid], "item": grp}))
            pk_times.append((pid, tt))
        for pid, ptime in pk_times:
            eid += 1
            events.append((eid, "ship_package", ptime + timedelta(hours=rnd.randint(1, 48)), {"package": [pid], "order": [oid]}))
        inv = f"inv{o}"
        objects[inv] = "invoice"
        tinv = tt + timedelta(hours=rnd.randint(1, 72))
        eid += 1
        events.append((eid, "send_invoice", tinv, {"invoice": [inv], "order": [oid], "customer": [cust]}))
        if rnd.random() < 0.9:  # il 10% degli ordini non viene pagato: varianti diverse
            eid += 1
            events.append((eid, "receive_payment", tinv + timedelta(days=rnd.randint(1, 40)), {"invoice": [inv], "order": [oid]}))
    # ordina per tempo (e id come tie-break) e rinumera: gli ID restano stabili e crescenti nel tempo
    events.sort(key=lambda e: (e[2], e[0]))
    events = [(i + 1, a, tm, refs) for i, (_, a, tm, refs) in enumerate(events)]
    return events, objects


def write_json(path: Path, events, objects):
    # Le relazioni O2O (item->order) sono incluse per fedelta' a OCEL 2.0.
    item_order = {}
    for _, a, _, refs in events:
        if a == "create_order":
            for it in refs["item"]:
                item_order[it] = refs["order"][0]
    with path.open("w", encoding="utf-8") as f:
        f.write('{"objectTypes":[' + ",".join(json.dumps({"name": t, "attributes": []}) for t in OBJECT_TYPES) + "],")
        f.write('"eventTypes":[' + ",".join(json.dumps({"name": a, "attributes": []}) for a in ACTIVITIES) + "],")
        f.write('"objects":[')
        first = True
        for oid, typ in objects.items():
            rel = [{"objectId": item_order[oid], "qualifier": "part_of"}] if typ == "item" and oid in item_order else []
            f.write(("" if first else ",") + json.dumps({"id": oid, "type": typ, "attributes": [], "relationships": rel}))
            first = False
        f.write('],"events":[')
        first = True
        for eid, act, tm, refs in events:
            rels = [{"objectId": oid, "qualifier": typ} for typ, ids in refs.items() for oid in ids]
            f.write(("" if first else ",") + json.dumps({"id": f"e{eid}", "type": act, "time": iso(tm, True), "attributes": [], "relationships": rels}))
            first = False
        f.write("]}")


def write_csv(path: Path, events):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["event_id", "timestamp", "activity"] + OBJECT_TYPES)
        for eid, act, tm, refs in events:
            w.writerow([f"e{eid}", iso(tm, False), act] + [",".join(refs.get(t, [])) for t in OBJECT_TYPES])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--orders", type=int, required=True)
    ap.add_argument("--out", required=True, help="prefisso del percorso di output, senza estensione")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--single-valued", action="store_true", help="un solo item e un solo pacco per ordine: nessuna cella multi-valore (equivalente per la v1.0, che non separa le virgole nelle entità)")
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    events, objects = generate(a.orders, a.seed, a.single_valued)
    write_json(out.with_suffix(".json"), events, objects)
    write_csv(out.with_suffix(".csv"), events)
    meta = {"orders": a.orders, "seed": a.seed, "single_valued": a.single_valued, "events": len(events), "objects": len(objects),
            "objects_per_type": {t: sum(1 for v in objects.values() if v == t) for t in OBJECT_TYPES},
            "event_object_relations": sum(len(ids) for _, _, _, r in events for ids in r.values())}
    out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
