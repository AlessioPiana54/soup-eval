#!/usr/bin/env python
"""Tabella unica del confronto OCEAN su piu' dataset: ocean-lib (Neo4j), SOUP Studio su Memgraph, SOUP Studio su Neo4j.

Legge results/raw/bench_*.jsonl, raggruppa per (serie, dataset, modalita') e riporta la MEDIA dei tempi e il picco di RAM (media dei picchi
delle run); nel CSV ci sono anche deviazione standard, mediana, minimo e massimo. Le run di riscaldamento sono escluse. Se tutte le run
falliscono la cella e' "fallita"; le celle senza misure restano "--". Nessun valore viene inventato.
Scrive in results/tables/: ocean_scala.csv (statistiche per cella), ocean_scala_run.csv (UNA RIGA PER OGNI RUN con tempi e RAM),
ocean_scala.md e tab_ocean_scala.tex (cold e warm per dataset); per il crash test (una run per gradino, serie *-stress):
ocean_stress.csv, ocean_stress.md e tab_ocean_stress.tex.

Serie: ocean = ocean-lib su Neo4j; v2-oced-ocean = SOUP Studio su Memgraph (cold e warm senza pausa);
v2-oced-ocean-pausa = SOUP Studio su Memgraph, warm con 150 s di pausa (e' la warm usata nella tabella);
v2-oced-neo4j-ocean = SOUP Studio su Neo4j Enterprise.
RAM: ocean-lib = picco di Neo4j; SOUP Studio = picco del motore / picco del database (non vanno sommati: non sono simultanei).

Uso:  python scripts/tabella_ocean_scala.py [--since 20261210] [--datasets om_x1 om_x5 ... ocean_p2p]
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "results" / "raw"
OUT = ROOT / "results" / "tables"
# per software: variante usata per cold e per warm nella tabella
SERIE = [("ocean-lib (Neo4j)", {"cold": "ocean", "warm": "ocean"}),
         ("SOUP Studio (Memgraph)", {"cold": "v2-oced-ocean", "warm": "v2-oced-ocean-pausa"}),
         ("SOUP Studio (Neo4j)", {"cold": "v2-oced-neo4j-ocean", "warm": "v2-oced-neo4j-ocean"})]
VARIANTI = ["ocean", "v2-oced-ocean", "v2-oced-ocean-pausa", "v2-oced-neo4j-ocean"]
STRESS = [("ocean-lib (Neo4j)", "ocean-stress"), ("SOUP Studio (Memgraph)", "v2-oced-stress"), ("SOUP Studio (Neo4j)", "v2-oced-neo4j-stress")]
CON_PROVE = False  # --con-prove: include anche le run di prova
GRANDEZZE = ["import_s", "ocean_s", "interno_s", "aggregazione_s", "totale_s", "ram_db_mib", "ram_motore_mib", "ram_totale_mib"]


def totale_sim(r):
    """Picco della SOMMA simultanea dei container (quella che la VM Docker deve contenere); assente nelle serie piu' vecchie."""
    return (r.get("peak_mem_mib") or {}).get("_totale_simultaneo")


def carica(since: str):
    """{(variante, dataset, modo): {"ok": [...], "ko": [...], "prova": bool}}"""
    dati: dict = {}
    for f in sorted(RAW.glob("bench_*.jsonl")):
        if f.name.split("_", 1)[1] < since:
            continue
        righe = [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines() if x.strip()]
        if not righe:  # serie ancora in corso
            continue
        meta = righe[0]
        if meta.get("type") != "meta" or meta["variant"] not in VARIANTI + [v for _, v in STRESS]:
            continue
        if meta.get("dry_run") and not CON_PROVE:  # le run di prova (una run, marcate dry_run) non entrano nelle medie delle serie vere
            continue
        d = dati.setdefault((meta["variant"], meta["dataset"], meta["mode"]), {"ok": [], "ko": [], "prova": True, "tutte": []})
        d["prova"] &= bool(meta.get("dry_run"))
        for r in righe[1:]:
            if r.get("type") == "run":
                if r.get("ac_power_fine") is False or (meta.get("host") or {}).get("ac_power") is False:
                    continue  # run in batteria: non valida (CPU limitata)
                d["tutte"].append(r)
                if not r.get("warmup"):
                    d["ok" if r.get("ok") else "ko"].append(r)
    return dati


def stat(rows, f):
    v = [f(r) for r in rows]
    v = [x for x in v if x is not None]
    if not v:
        return None
    return {"media": st.mean(v), "dev": st.stdev(v) if len(v) > 1 else 0.0, "mediana": st.median(v), "min": min(v), "max": max(v)}


def picco(r, fine):
    return next((v for k, v in r.get("peak_mem_mib", {}).items() if k.endswith(fine)), None)


def per_run(var: str, r: dict) -> dict:
    """Tempi (s) e picchi di RAM (MiB) di una run."""
    ph = r.get("phases") or {}
    if var.startswith("ocean"):
        return {"import_s": "", "ocean_s": "", "interno_s": "", "aggregazione_s": ph.get("aggregation_total", ""), "totale_s": ph.get("wall_total", ""),
                "ram_db_mib": picco(r, "neo4j") or "", "ram_motore_mib": r.get("peak_rss_client_mib", ""), "ram_totale_mib": totale_sim(r) or ""}
    imp, oc = ph.get("import"), ph.get("ocean")
    return {"import_s": imp if imp is not None else "", "ocean_s": oc if oc is not None else "", "interno_s": r.get("ocean_internal_total_s", ""),
            "aggregazione_s": "", "totale_s": (imp + oc) if imp is not None and oc is not None else "",
            "ram_db_mib": picco(r, "database") or "", "ram_motore_mib": picco(r, "engine") or "", "ram_totale_mib": totale_sim(r) or ""}


def metriche(var: str, d: dict) -> dict:
    ok = d["ok"]
    if not ok:
        if not d["ko"]:
            return {"stato": None}
        ko = d["ko"]  # run fallite: si conserva la RAM al momento del fallimento
        return {"stato": "fallita", "n": len(ko), "prova": d["prova"], "ram_totale_mib": stat(ko, totale_sim),
                "ram_db_mib": stat(ko, lambda r: picco(r, "neo4j") or picco(r, "database"))}
    m = {"n": len(ok), "prova": d["prova"], "stato": "ok"}
    if var == "ocean":
        m["aggregazione_s"] = stat(ok, lambda r: r["phases"].get("aggregation_total"))
        m["totale_s"] = stat(ok, lambda r: r["phases"].get("wall_total"))
        m["ram_db_mib"] = stat(ok, lambda r: picco(r, "neo4j"))
        m["ram_motore_mib"] = stat(ok, lambda r: r.get("peak_rss_client_mib"))
        m["ram_totale_mib"] = stat(ok, totale_sim)
    else:
        m["import_s"] = stat(ok, lambda r: r["phases"].get("import"))
        m["ocean_s"] = stat(ok, lambda r: r["phases"].get("ocean"))
        m["interno_s"] = stat(ok, lambda r: r.get("ocean_internal_total_s"))
        m["totale_s"] = stat(ok, lambda r: r["phases"].get("import", 0) + r["phases"].get("ocean", 0))
        m["ram_db_mib"] = stat(ok, lambda r: picco(r, "database"))
        m["ram_motore_mib"] = stat(ok, lambda r: picco(r, "engine"))
        m["ram_totale_mib"] = stat(ok, totale_sim)
    return m


def num(v):
    if v is None:
        return "--"
    s = f"{v:.3f}" if v < 0.1 else f"{v:.2f}" if v < 10 else f"{v:.1f}" if v < 1000 else f"{v:.0f}"
    return s.replace(".", ",")


def mean(m, k):
    return m[k]["media"] if m.get(k) else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", default="20261210", help="prefisso data dei file bench_<aaaammgg-hhmmss>... da considerare")
    ap.add_argument("--datasets", nargs="*", default=["om_x1", "om_x5", "om_x10", "om_x25", "om_x50", "ocean_p2p"])
    ap.add_argument("--con-prove", action="store_true", help="include anche le run di prova (dry run)")
    a = ap.parse_args()
    global CON_PROVE
    CON_PROVE = a.con_prove
    dati = carica(a.since)
    eventi = {}
    for ds in a.datasets:
        m = ROOT / "datasets" / "synthetic" / f"{ds}.meta.json"
        eventi[ds] = json.loads(m.read_text(encoding="utf-8"))["events"] if m.exists() else None
    tab = {(v, ds, mo): metriche(v, dati[(v, ds, mo)]) if (v, ds, mo) in dati else {}
           for v in VARIANTI for ds in a.datasets for mo in ("cold", "warm")}

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "ocean_scala.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dataset", "eventi", "serie", "modalita", "stato", "run", "prova", "grandezza", "media", "dev_std", "mediana", "min", "max"])
        for ds in a.datasets:
            for v in VARIANTI:
                for mo in ("cold", "warm"):
                    m = tab[(v, ds, mo)]
                    if m.get("stato") == "fallita":
                        w.writerow([ds, eventi[ds], v, mo, "fallita", 0, "", "", "", "", "", "", ""])
                    for g in GRANDEZZE:
                        if m.get(g):
                            x = m[g]
                            w.writerow([ds, eventi[ds], v, mo, m["stato"], m["n"], m["prova"], g, x["media"], x["dev"], x["mediana"], x["min"], x["max"]])

    with (OUT / "ocean_scala_run.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        campi = ["import_s", "ocean_s", "interno_s", "aggregazione_s", "totale_s", "ram_db_mib", "ram_motore_mib", "ram_totale_mib"]
        w.writerow(["dataset", "eventi", "serie", "modalita", "run", "riscaldamento", "esito", "prova"] + campi)
        for ds in a.datasets:
            for v in VARIANTI:
                for mo in ("cold", "warm"):
                    d = dati.get((v, ds, mo))
                    for r in (d["tutte"] if d else []):
                        x = per_run(v, r) if r.get("ok") else {}
                        w.writerow([ds, eventi[ds], v, mo, r.get("run"), r.get("warmup"), "ok" if r.get("ok") else "fallita", d["prova"]] + [x.get(c, "") for c in campi])

    # crash test: una run per gradino (serie *-stress) e, come gradini gia' misurati, le serie finali cold
    ordini = lambda ds: int(ds[4:]) * 2000 if ds.startswith("om_x") else None  # noqa: E731
    gradini = sorted({ds for (v, ds, mo) in dati if v in [x for _, x in STRESS] and mo == "cold"} | {"om_x25", "om_x50"}, key=lambda x: ordini(x) or 0)
    with (OUT / "ocean_stress.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["dataset", "ordini", "serie", "esito", "totale_s", "ram_db_mib", "ram_motore_mib", "ram_totale_mib", "errore"])
        for ds in gradini:
            for nome, v in STRESS:
                for r in dati.get((v, ds, "cold"), {"tutte": []})["tutte"]:
                    x = per_run(v, r) if r.get("ok") else {"ram_db_mib": picco(r, "neo4j") or picco(r, "database") or "", "ram_totale_mib": totale_sim(r) or ""}
                    w.writerow([ds, ordini(ds), v, "ok" if r.get("ok") else "fallita", x.get("aggregazione_s") or x.get("totale_s", ""),
                                x.get("ram_db_mib", ""), x.get("ram_motore_mib", ""), x.get("ram_totale_mib", ""), (r.get("error") or "")[:120]])
    if gradini:
        SERIE_CONTESTO = {"ocean-stress": "ocean", "v2-oced-stress": "v2-oced-ocean", "v2-oced-neo4j-stress": "v2-oced-neo4j-ocean"}
        RAM_LIMITE = 15856  # RAM della VM Docker: oltre = fallimento (stesso criterio delle altre prove di scala)

        def cs(v, ds):
            """Cella del crash test: la run del gradino (serie *-stress); per i gradini gia' coperti dalle serie (om_x25, om_x50) la media delle run cold."""
            rr = dati.get((v, ds, "cold"), {"tutte": []})["tutte"]
            if not rr:
                v = SERIE_CONTESTO[v]
                rr = dati.get((v, ds, "cold"), {"tutte": []})["tutte"]
            rr = [r for r in rr if not r.get("warmup")]
            if not rr:
                return ["--", "--", "--"]
            if not all(r.get("ok") for r in rr):
                return ["fallita", "--", "--"]
            xs = [per_run(v, r) for r in rr]
            tot = st.mean(((r.get("peak_mem_mib") or {}).get("_totale_simultaneo") or sum(x for k, x in (r.get("peak_mem_mib") or {}).items() if not k.startswith("_"))) for r in rr)
            if tot > RAM_LIMITE:
                return ["fallita (RAM)", "--", num(tot)]
            ok_ocean = v.startswith("ocean")
            t = st.mean(x["aggregazione_s"] if ok_ocean else x["totale_s"] for x in xs)
            ram_db = st.mean(x["ram_db_mib"] for x in xs)
            ram_mot = st.mean(x["ram_motore_mib"] for x in xs)
            return ["ok", num(t), num(ram_db) if ok_ocean else f"{num(ram_mot)} / {num(ram_db)}"]
        hs = ["Dataset", "Ordini"] + [f"{n} {c}" for n, _ in STRESS for c in ("esito", "tempo (s)", "RAM (MiB)")]
        rs = [[ds, f"{ordini(ds):,}".replace(",", ".")] + [c for _, v in STRESS for c in cs(v, ds)] for ds in gradini]
        md_s = ["| " + " | ".join(hs) + " |", "|" + "---|" * len(hs)] + ["| " + " | ".join(r) + " |" for r in rs]
        piede = []
        lim = ROOT / "results" / "stress_limits_ocean.json"
        if lim.exists():
            L = json.loads(lim.read_text(encoding="utf-8"))
            nomi = {"ocean": "ocean-lib (Neo4j, heap 10 GB)", "memgraph": "SOUP Studio (Memgraph)", "neo4j": "SOUP Studio (Neo4j, heap 10 GB)"}
            piede = ["", "Limiti trovati (scala grossolana e bisezione, scarto massimo 50.000 ordini; fallimento = errore della run o RAM oltre 15.856 MiB):"]
            mig = lambda n: f"{n:,}".replace(",", ".")  # noqa: E731  (solo i numeri: separatore delle migliaia all'italiana)
            piede += [f"- {nomi[k]}: ultimo ok {mig(v['ultimo_ok_ordini'])} ordini, primo fallito {mig(v['primo_fallito_ordini'])} ordini." for k, v in L.items() if k in nomi]
        (OUT / "ocean_stress.md").write_text("\n".join(md_s + piede) + "\n", encoding="utf-8")
        tx = ["\\scriptsize", "\\renewcommand{\\arraystretch}{1.2}", "\\setlength{\\tabcolsep}{2.5pt}", "\\begin{tabular}{lr|rrr|rrr|rrr}", "\\hline",
              "& & \\multicolumn{3}{c|}{ocean-lib (Neo4j)} & \\multicolumn{3}{c|}{SOUP Studio (Memgraph)} & \\multicolumn{3}{c}{SOUP Studio (Neo4j)} \\\\",
              "Dataset & Ordini & esito & tempo & RAM & esito & tempo & RAM & esito & tempo & RAM \\\\", "\\hline"]
        tx += [" & ".join(["\\texttt{" + r[0].replace("_", "\\_") + "}"] + r[1:]) + " \\\\" for r in rs] + ["\\hline", "\\end{tabular}"]
        (OUT / "tab_ocean_stress.tex").write_text("\n".join(tx) + "\n", encoding="utf-8")

    def tempo(var, ds, mo):
        m = tab[(var, ds, mo)]
        if m.get("stato") == "fallita":
            return "fallita"
        return num(mean(m, "aggregazione_s" if var == "ocean" else "totale_s")) if m else "--"

    def ram(var, ds, mo):
        m = tab[(var, ds, mo)]
        if not m or m.get("stato") != "ok":
            return "--"
        db, mot = mean(m, "ram_db_mib"), mean(m, "ram_motore_mib")
        return num(db) if var == "ocean" else f"{num(mot)} / {num(db)}"

    righe = []
    for ds in a.datasets:
        ev = f"{eventi[ds]:,}".replace(",", ".") if eventi[ds] else "--"
        for mo in ("cold", "warm"):
            r = [ds, ev, mo]
            for _, var in SERIE:
                r += [tempo(var[mo], ds, mo), ram(var[mo], ds, mo)]
            righe.append(r)
    intest = ["Dataset", "Eventi", "Modo"] + [f"{n} {c}" for n, _ in SERIE for c in ("tempo (s)", "RAM (MiB)")]
    md = ["| " + " | ".join(intest) + " |", "|" + "---|" * len(intest)] + ["| " + " | ".join(r) + " |" for r in righe]
    n_run = sorted({m["n"] for m in tab.values() if m.get("n")})
    prove = any(m.get("prova") for m in tab.values())
    nota = (f"Media dei tempi in secondi e dei picchi di RAM in MiB (run per cella: {n_run}); "
            + ("alcune celle vengono da run di prova (una run), non da serie da 5. " if prove else "")
            + "Tempo: ocean-lib = TOTAL + RELATIONSHIPS (aggregazione); SOUP Studio = import + chiamata ocean. "
              "RAM: ocean-lib = picco di Neo4j; SOUP Studio = picco del motore / picco del database. Warm di Memgraph: serie con pausa di 150 s.")
    (OUT / "ocean_scala.md").write_text("\n".join(md) + "\n\n" + nota + "\n", encoding="utf-8")

    tex = ["\\scriptsize", "\\renewcommand{\\arraystretch}{1.2}", "\\setlength{\\tabcolsep}{2.5pt}", "\\begin{tabular}{llr|rr|rr|rr}", "\\hline",
           "& & & \\multicolumn{2}{c|}{ocean-lib (Neo4j)} & \\multicolumn{2}{c|}{SOUP Studio (Memgraph)} & \\multicolumn{2}{c}{SOUP Studio (Neo4j)} \\\\",
           "Dataset & Modo & Eventi & tempo & RAM & tempo & RAM & tempo & RAM \\\\", "\\hline"]
    for r in righe:
        tex.append(" & ".join(["\\texttt{" + r[0].replace("_", "\\_") + "}", r[2], r[1]] + r[3:]) + " \\\\")
    tex += ["\\hline", "\\end{tabular}"]
    (OUT / "tab_ocean_scala.tex").write_text("\n".join(tex) + "\n", encoding="utf-8")
    print("\n".join(md))
    print("\n" + nota)


if __name__ == "__main__":
    main()
