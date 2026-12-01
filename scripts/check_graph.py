#!/usr/bin/env python
"""Controllo di equivalenza: confronta i conteggi del grafo presente in Memgraph con la "verita'" calcolata dal CSV piatto.

Verita' dal CSV (celle multi-valore separate da virgola, come fanno csv_ekg di v2.0 e la fase CORR di v1.0):
  eventi, entita' distinte per tipo, coppie distinte (evento, entita') = relazioni CORR attese.
Dal DB (un solo dataset caricato per volta): nodi :Event, nodi :Entity per `Type`, relazioni :CORR.

Uso:  python check_graph.py --csv <file.csv> --container <nome container Memgraph> [--ignore-cols Actor,Order_Details] [--json out.json]
Esempi di container: eval-v2-database (v2.0), soup-database (v1.0).
Exit code 0 = equivalente, 1 = differenze (elencate), 2 = errore.
Nota: normalizzazioni dichiarate di csv_ekg (spazi -> '_' nei valori) vengono applicate alla verita' con --underscore-spaces.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import subprocess
import sys

STD = {"event_id", "timestamp", "activity", "EventID", "Timestamp", "Activity"}


def truth(path: str, ignore: set[str], underscore: bool):
    ents: dict[str, set[str]] = {}
    corr: set[tuple[str, str, str]] = set()
    events = 0
    with open(path, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        cols = [c for c in r.fieldnames if c not in STD and c not in ignore]
        eid_col = next(c for c in r.fieldnames if c in ("event_id", "EventID"))
        for row in r:
            events += 1
            for c in cols:
                v = (row[c] or "").strip()
                if not v or v.lower() in ("null", "nan"):
                    continue
                for x in v.split(","):
                    x = x.strip()
                    if not x:
                        continue
                    if underscore:
                        x = "_".join(x.split())
                    ents.setdefault(c, set()).add(x)
                    corr.add((row[eid_col], c, x))
    return events, {k: len(v) for k, v in sorted(ents.items())}, len(corr)


def cypher(container: str, q: str):
    out = subprocess.run(["docker", "exec", container, "sh", "-c", f"echo \"{q}\" | mgconsole --output-format=csv"],
                         capture_output=True, text=True, timeout=300)
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or out.stdout.strip())
    return list(csv.reader(io.StringIO(out.stdout)))[1:]


def db_counts(container: str):
    ev = int(cypher(container, "MATCH (e:Event) RETURN count(e);")[0][0])
    ents = {r[0].strip('"'): int(r[1]) for r in cypher(container, "MATCH (n:Entity) RETURN n.Type, count(*);")}
    corr = int(cypher(container, "MATCH (:Event)-[c:CORR]->(:Entity) RETURN count(c);")[0][0])
    return ev, dict(sorted(ents.items())), corr


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--container", required=True)
    ap.add_argument("--ignore-cols", default="")
    ap.add_argument("--underscore-spaces", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()
    try:
        te, tents, tcorr = truth(a.csv, set(filter(None, a.ignore_cols.split(","))), a.underscore_spaces)
        de, dents, dcorr = db_counts(a.container)
    except Exception as e:  # noqa: BLE001
        print("ERRORE:", e, file=sys.stderr)
        sys.exit(2)
    diffs = []
    if te != de:
        diffs.append(f"eventi: verita' {te} vs DB {de}")
    for t in sorted(set(tents) | set(dents)):
        if tents.get(t, 0) != dents.get(t, 0):
            diffs.append(f"entita' {t}: verita' {tents.get(t, 0)} vs DB {dents.get(t, 0)}")
    if tcorr != dcorr:
        diffs.append(f"relazioni CORR: verita' {tcorr} vs DB {dcorr}")
    res = {"csv": a.csv, "container": a.container, "truth": {"events": te, "entities": tents, "corr": tcorr},
           "db": {"events": de, "entities": dents, "corr": dcorr}, "equivalent": not diffs, "differences": diffs}
    if a.json:
        open(a.json, "w", encoding="utf-8").write(json.dumps(res, indent=2))
    print("EQUIVALENTE" if not diffs else "DIFFERENZE:\n  " + "\n  ".join(diffs))
    print(json.dumps({"truth_entities_total": sum(tents.values()), "db_entities_total": sum(dents.values())}))
    sys.exit(0 if not diffs else 1)


if __name__ == "__main__":
    main()
