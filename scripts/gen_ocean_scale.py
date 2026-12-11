#!/usr/bin/env python
"""Dataset per il confronto OCEAN su piu' dimensioni: ocean-lib (CSV + yaml) e SOUP Studio (OCEL 2.0 JSON) dagli STESSI dati.

Parte da un dataset di ocean-lib (versions/ocean-lib/datasets/<src>/) e ne produce una versione <nome>:
  datasets/ocean_scale/<nome>/        cartella per ocean-lib (eventi, entities/, log_config.yaml, ekg_config.yaml, main.py)
  datasets/synthetic/<nome>.json      OCEL 2.0 JSON per SOUP Studio (ponte OCEL -> OCED)
  datasets/synthetic/<nome>.meta.json conteggi

Scalatura (solo per i dataset con tipi replicabili, vedi REPLICATED): il dataset viene copiato k volte.
  - gli oggetti dei tipi replicati (es. orders, items, packages) e gli eventi ricevono il suffisso _r<c> (c = 1..k-1; la copia 0 resta invariata);
  - gli oggetti degli altri tipi (customers, employees, products) sono condivisi tra le copie;
  - i timestamp della copia c sono spostati di c * (durata del log + 1 giorno): nessun evento simultaneo tra copie.
Con k = 1 il dataset e' quello originale. Lo schema e i passi di aggregazione restano gli stessi a ogni k.

Il JSON e' ricavato dai CSV: contiene tipi, attributi dichiarati in log_config.yaml, eventi e relazioni evento-oggetto (qualificatore =
nome della colonna). Non contiene le relazioni oggetto-oggetto, che ocean-lib non legge.

Uso:  .venv-ocean/Scripts/python.exe scripts/gen_ocean_scale.py --src order-management --factor 5 --name om_x5
      .venv-ocean/Scripts/python.exe scripts/gen_ocean_scale.py --src p2p --factor 1 --name ocean_p2p
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
from datetime import datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT / "versions" / "ocean-lib" / "datasets"
OUT_OCEAN = ROOT / "datasets" / "ocean_scale"
OUT_JSON = ROOT / "datasets" / "synthetic"
RUN_DIR = ROOT / "ocean-run"
REPLICATED = {"order-management": ["orders", "items", "packages"], "p2p": []}
TIPI = {"Float": float, "Integer": int, "String": str, "Datetime": str}
TIPI_OCEL = {"Float": "float", "Integer": "integer", "String": "string", "Datetime": "string"}


def read_csv(p: Path) -> tuple[list[str], list[list[str]]]:
    with p.open(encoding="utf-8", newline="") as f:
        r = csv.reader(f)
        h = next(r)
        return h, list(r)


def write_csv(p: Path, h: list[str], rows) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(h)
        w.writerows(rows)


def sfx(v: str, s: str) -> str:
    return ",".join(x + s for x in v.split(",")) if v else v


def materialize(src: str, name: str, k: int) -> Path:
    """Scrive la cartella per ocean-lib con il dataset replicato k volte."""
    rep = REPLICATED[src]
    if k > 1 and not rep:
        raise SystemExit(f"{src}: nessun tipo replicabile definito, usare --factor 1")
    d = SRC_DIR / src
    cfg = yaml.safe_load((d / "log_config.yaml").read_text(encoding="utf-8"))
    idc, tsc = cfg["event_id"], cfg["event_timestamp"]
    h, rows = read_csv(d / f"{src}.csv")
    ii, ti = h.index(idc), h.index(tsc)
    ci = [h.index(c) for c in rep if c in h]
    ts = [datetime.fromisoformat(r[ti]) for r in rows]
    passo = (max(ts) - min(ts)) + timedelta(days=1)
    out = OUT_OCEAN / name
    if out.exists():
        shutil.rmtree(out)
    if (RUN_DIR / name).exists():
        shutil.rmtree(RUN_DIR / name)  # la copia di lavoro di bench.py va rigenerata

    def eventi():
        for c in range(k):
            s = f"_r{c}" if c else ""
            for r, t in zip(rows, ts):
                n = list(r)
                n[ii] += s
                n[ti] = (t + c * passo).isoformat()
                for j in ci:
                    n[j] = sfx(n[j], s)
                yield n

    write_csv(out / f"{name}.csv", h, eventi())
    for f in sorted((d / "entities").glob("*.csv")):
        eh, er = read_csv(f)
        if f.stem in rep:
            def ent(er=er):
                for c in range(k):
                    s = f"_r{c}" if c else ""
                    for r in er:
                        yield [r[0] + s] + r[1:]
            write_csv(out / "entities" / f.name, eh, ent())
        else:
            (out / "entities").mkdir(parents=True, exist_ok=True)
            shutil.copy(f, out / "entities" / f.name)
    for fn in ("log_config.yaml", "ekg_config.yaml", "main.py"):
        t = (d / fn).read_text(encoding="utf-8")
        t = t.replace(f"/datasets/{src}/{src}.csv", f"/datasets/{name}/{name}.csv").replace(f"/datasets/{src}/", f"/datasets/{name}/")
        (out / fn).write_text(t, encoding="utf-8")
    return out


def to_ocel(d: Path, name: str) -> dict:
    """Converte la cartella ocean-lib in OCEL 2.0 JSON (scrittura a flusso). Ritorna i conteggi."""
    cfg = yaml.safe_load((d / "log_config.yaml").read_text(encoding="utf-8"))
    idc, actc, tsc = cfg["event_id"], cfg["event_activity"], cfg["event_timestamp"]
    h, rows = read_csv(d / f"{name}.csv")
    ii, ai, ti = h.index(idc), h.index(actc), h.index(tsc)
    refs = [(j, c) for j, c in enumerate(h) if c not in (idc, actc, tsc)]
    ent = cfg["entities"]
    tipo_col = {c: next((e["type"] for e in ent.values() if e["type"] == c), c) for _, c in refs}
    obj_types: dict[str, dict[str, str]] = {}
    for key, e in ent.items():
        at = e.get("attr_types") or {}
        obj_types[e["type"]] = {a: TIPI_OCEL.get(at.get(a, "String"), "string") for a in e["attr"] if a != cfg["entity_id"]}
    for t in tipo_col.values():
        obj_types.setdefault(t, {})
    out_json = OUT_JSON / f"{name}.json"
    OUT_JSON.mkdir(parents=True, exist_ok=True)
    visti: dict[str, str] = {}
    n_obj: dict[str, int] = {}
    ev_types = sorted({r[ai] for r in rows})
    with out_json.open("w", encoding="utf-8") as f:
        f.write('{"objectTypes":' + json.dumps([{"name": t, "attributes": [{"name": a, "type": ty} for a, ty in at.items()]} for t, at in obj_types.items()]))
        f.write(',"eventTypes":' + json.dumps([{"name": t, "attributes": []} for t in ev_types]))
        f.write(',"objects":[')
        primo = True

        def scrivi(o):
            nonlocal primo
            f.write(("" if primo else ",") + json.dumps(o, ensure_ascii=False))
            primo = False
            n_obj[o["type"]] = n_obj.get(o["type"], 0) + 1

        for key, e in ent.items():
            eh, er = read_csv(d / "entities" / f"{key}.csv")
            tipi = e.get("attr_types") or {}
            for r in er:
                oid = r[eh.index(cfg["entity_id"])]
                attrs = []
                for a in e["attr"]:
                    if a == cfg["entity_id"] or a not in eh or r[eh.index(a)] == "":
                        continue
                    v = r[eh.index(a)]
                    try:
                        v = TIPI.get(tipi.get(a, "String"), str)(v)
                    except ValueError:
                        v = str(v)
                    attrs.append({"name": a, "time": "1970-01-01T00:00:00Z", "value": v})
                visti[oid] = e["type"]
                scrivi({"id": oid, "type": e["type"], "attributes": attrs, "relationships": []})
        # oggetti citati dagli eventi ma assenti dalle tabelle delle entita'
        mancanti = {}
        for r in rows:
            for j, c in refs:
                for oid in filter(None, r[j].split(",")):
                    if oid not in visti and oid not in mancanti:
                        mancanti[oid] = tipo_col[c]
        for oid, t in mancanti.items():
            scrivi({"id": oid, "type": t, "attributes": [], "relationships": []})
        f.write('],"events":[')
        for i, r in enumerate(rows):
            rel = [{"objectId": oid, "qualifier": c} for j, c in refs for oid in filter(None, r[j].split(","))]
            t = r[ti]
            ev = {"id": r[ii], "type": r[ai], "time": t if t.endswith("Z") else t + "Z", "relationships": rel}
            f.write(("," if i else "") + json.dumps(ev, ensure_ascii=False))
        f.write("]}")
    meta = {"name": name, "events": len(rows), "objects": sum(n_obj.values()), "objects_by_type": n_obj}
    (OUT_JSON / f"{name}.meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--src", required=True, choices=list(REPLICATED))
    ap.add_argument("--factor", type=int, default=1)
    ap.add_argument("--name", required=True)
    a = ap.parse_args()
    d = materialize(a.src, a.name, a.factor)
    m = to_ocel(d, a.name)
    print(json.dumps(m))


if __name__ == "__main__":
    main()
