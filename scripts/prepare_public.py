#!/usr/bin/env python
"""Converte i dataset pubblici in OCEL 2.0 JSON (datasets/converted/) e produce datasets/catalog.json con i conteggi reali.
Uso (venv PM4Py): python scripts/prepare_public.py
Nessun dato viene modificato: la conversione di formato (XML/SQLite -> JSON) passa da PM4Py."""
import json, time, warnings
from pathlib import Path
warnings.filterwarnings("ignore")
import pm4py

ROOT = Path(__file__).resolve().parent.parent / "datasets"
RAW, OUT = ROOT / "raw" / "zenodo", ROOT / "converted"
OUT.mkdir(parents=True, exist_ok=True)

SOURCES = {  # nome: (file, lettore, record Zenodo, licenza)
    "order-management": (RAW/"order-management/order-management.sqlite", pm4py.read_ocel2_sqlite, "zenodo.8337464", "CC-BY-4.0"),
    "o2c":              (RAW/"o2c-p2p-hiring-hospital/01_o2c.xml",       pm4py.read_ocel2_xml,    "zenodo.13879980", "CC-BY-4.0"),
    "p2p":              (RAW/"o2c-p2p-hiring-hospital/02_p2p.xml",       pm4py.read_ocel2_xml,    "zenodo.13879980", "CC-BY-4.0"),
    "hiring":           (RAW/"o2c-p2p-hiring-hospital/03_hiring.xml",    pm4py.read_ocel2_xml,    "zenodo.13879980", "CC-BY-4.0"),
    "hospital":         (RAW/"o2c-p2p-hiring-hospital/04_hospital.xml",  pm4py.read_ocel2_xml,    "zenodo.13879980", "CC-BY-4.0"),
    "aoe-small-1":      (RAW/"age-of-empires/aoe_small_1_match.json",    pm4py.read_ocel2_json,   "zenodo.11506366", "CC-BY-4.0"),
    "aoe-medium-100":   (RAW/"age-of-empires/aoe_medium_100_matches.json", pm4py.read_ocel2_json, "zenodo.11506366", "CC-BY-4.0"),
}
catalog = {}
for name, (path, reader, src, lic) in SOURCES.items():
    if not path.exists():
        print("MANCA", path); continue
    t0 = time.perf_counter()
    o = reader(str(path))
    read_s = time.perf_counter() - t0
    dst = OUT / f"{name}.json"
    if path.suffix != ".json":
        pm4py.write_ocel2_json(o, str(dst))
    else:
        dst = path  # gia' OCEL 2.0 JSON: nessuna riscrittura
    catalog[name] = {
        "source": src, "license": lic, "origin_file": str(path.relative_to(ROOT)), "ocel2_json": str(dst.relative_to(ROOT)),
        "events": int(len(o.events)), "objects": int(len(o.objects)), "event_object_relations": int(len(o.relations)),
        "o2o_relations": int(len(o.o2o)) if getattr(o, "o2o", None) is not None else 0,
        "event_types": sorted(o.events["ocel:activity"].unique().tolist()),
        "object_types": sorted(o.objects["ocel:type"].unique().tolist()),
        "json_mb": round(dst.stat().st_size / 1e6, 2), "pm4py_read_s": round(read_s, 2),
    }
    print(name, {k: catalog[name][k] for k in ("events", "objects", "o2o_relations", "json_mb", "pm4py_read_s")}, flush=True)
(ROOT / "catalog.json").write_text(json.dumps(catalog, indent=2), encoding="utf-8")
