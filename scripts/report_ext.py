"""Sezione 13 di DOCUMENTO-DATI.md: prova di rottura di PM4Py e ProM e verifica delle ipotesi del capitolo (2026-11-30).
Chiamata da make_report.py: report_ext.add(w, runs, fails, fmt, table, ROOT). Ogni numero e' letto da results/raw (run) o results/hyp (verifiche)."""
import glob
import json
import re
import statistics as st
from pathlib import Path


def _j(p):
    p = Path(p)
    return json.load(open(p, encoding="utf-8")) if p.exists() else None


def _ev(ROOT, n):
    m = _j(ROOT / "datasets" / "synthetic" / f"o2c_{n}k.meta.json")
    return m["events"] if m else None


def _it(x):
    return f"{x:,}".replace(",", ".") if isinstance(x, int) else ("—" if x is None else str(x))


def _gc(path):
    t = open(path, encoding="utf-8", errors="replace").read()
    old = [tuple(map(int, m.groups())) for m in re.finditer(r"\[ParOldGen: (\d+)K->(\d+)K\((\d+)K\)\]", t)]
    yng = [tuple(map(int, m.groups())) for m in re.finditer(r"\[PSYoungGen: (\d+)K->(\d+)K\((\d+)K\)\]", t)]
    return {"full": t.count("Full GC"), "old_cap": max((c for *_, c in old), default=0) / 1024, "old_used": max((u for _, u, _ in old), default=0) / 1024,
            "yng_cap": max((c for *_, c in yng), default=0) / 1024}


def add(w, runs, fails, fmt, table, ROOT):
    HYP = ROOT / "results" / "hyp"
    w("## 13. Prova di rottura di PM4Py e ProM e verifica delle ipotesi del capitolo (2026-11-30)")
    w("")
    w("Questa sezione riporta i dati della sessione del 2026-11-30: i limiti di PM4Py e ProM, e le prove fatte per chiarire le ipotesi formulate nel capitolo sulle prestazioni. Le ipotesi, con enunciato, esperimento, esito e limiti, sono discusse in `soup-eval/ipotesi.md`; qui ci sono i dati. Ogni tabella è calcolata dai file `results/raw/bench_20261130-*.jsonl` e `results/hyp/`.")
    w("")
    w("### 13.1 Metodo e condizioni")
    w("")
    w("- **Criterio di fallimento (deciso dall'utente):** un gradino fallisce solo se la RAM (RSS dell'albero di processi) supera **15.856 MiB**, cioè la RAM della VM Docker di SOUP Studio v2.0; PM4Py è fermato dal driver (`scripts/stress.py --ram-limit-mib 15856`) appena la supera. ProM gira con `-Xmx16G` (come in tutte le sue misure, impostato da noi; il default di ProM 6.16 è `-Xmx4G`) e può fallire prima per esaurimento dell'heap (`OutOfMemoryError`): la causa è registrata per ogni run. Una prova ulteriore con `-Xmx24G` e stop alla RAM oltre 15.856 MiB dice quando ProM supera i 16 GB.")
    w("- **Ricerca del limite:** scala grossolana crescente fino al primo fallimento, poi bisezione tra l'ultimo ok e il primo fallito a multipli di 50.000 ordini (range finale di 50k, come per SOUP v2.0: 250k, 300k, 350k). Una run per gradino (processo nuovo).")
    w("- **Scartati:** una prima serie con un tetto rigido sulla memoria impegnata (Job Object di Windows) fermava PM4Py a ~10,4 GB di RSS: sono in `results/raw/superseded_hardcap/` e non entrano in nessuna tabella. Anche un confronto ProM/PM4Py su `aoe-medium-100` fatto per errore sul file di `aoe-small-1` è stato scartato e rifatto.")
    w("- **Condizioni:** PC a corrente, piano \"Prestazioni eccellenti\" per le misure di tempo (la ripetizione del 550k a 16G con log del GC è stata fatta col piano Bilanciato e Docker acceso: **i suoi tempi non sono confrontabili**, l'RSS sì), applicazioni pesanti chiuse. Una misura alla volta.")
    w("")

    # ------------------------------------------------------------ 13.2 limiti
    w("### 13.2 Limiti trovati")
    w("")
    recs = []
    for src in (runs, fails):
        for (variant, ds, mode), lst in src.items():
            m = re.match(r"o2c_(\d+)k$", ds)
            if not (variant.startswith("pm4py-stress") or variant.startswith("prom-stress")) or not m or int(m.group(1)) < 250:
                continue
            for r in lst:
                recs.append((variant, int(m.group(1)) * 1000, r))
    def conf(v):
        if v.startswith("pm4py"):
            return ("PM4Py", "RAM ≤ 15.856 MiB")
        return ("ProM", "-Xmx24G, stop RAM > 15.856 MiB" if "xmx24G" in v else "-Xmx16G")
    rows = []
    for variant, n, r in sorted(recs, key=lambda x: (conf(x[0]), x[1], x[2]["ts"])):
        ph = r.get("phases") or {}
        if r.get("ok"):
            esito, causa = "ok", "—"
            tempi = ("lettura " + fmt(ph.get("read")) + "; OC-DFG " + fmt(ph.get("ocdfg")) + "; OC-PN " + fmt(ph.get("ocpn"))) if "read" in ph else ("import " + fmt(ph.get("import_ocel")) + "; discovery " + fmt(ph.get("oc_pm_discovery")))
        else:
            e = r.get("error", "")
            esito = "**fallito**"
            causa = "RAM oltre 15.856 MiB" if "RAM oltre il limite" in e else ("heap JVM (`OutOfMemoryError`)" if "OutOfMemoryError" in e else e[:60])
            tempi = "—"
        t, c = conf(variant)
        rows.append([t, c, f"{n // 1000}k", _it(_ev(ROOT, n // 1000)), esito, _it(round(r.get("peak_rss_mib") or 0)), causa, tempi, r["ts"][:16].replace("T", " ")])
    w(table(["Strumento", "Configurazione", "Gradino (ordini)", "Eventi", "Esito", "Picco RSS (MiB)", "Causa del fallimento", "Tempi (s)", "Inizio"], rows))
    w("")
    w("Il campo `ts` è l'ora di inizio. Le righe ripetute (550k e 600k a 16G) sono le ripetizioni con il log del GC; i tempi della ripetizione del 550k non sono confrontabili (§13.1).")
    w("")
    lim = {}
    for variant, n, r in recs:
        k = conf(variant)
        d = lim.setdefault(k, {"ok": [], "ko": []})
        d["ok" if r.get("ok") else "ko"].append(n)
    rows = []
    for (t, c), d in sorted(lim.items()):
        ok = max(d["ok"], default=None)
        ko = min([n for n in d["ko"] if ok is None or n > ok], default=None)
        rows.append([t, c, f"{ok // 1000}k ({_it(_ev(ROOT, ok // 1000))} eventi)" if ok else "—", f"{ko // 1000}k ({_it(_ev(ROOT, ko // 1000))} eventi)" if ko else "nessuno", f"{(ko - ok) // 1000}k" if ok and ko else "—"])
    rows.append(["SOUP Studio v2.0", "VM Docker 16,6 GB + 4 GB di swap", "250k (1.953.220 eventi)", "300k (2.342.946 eventi)", "50k (vedi §8)"])
    w(table(["Strumento", "Configurazione", "Ultimo gradino ok", "Primo gradino fallito", "Range"], rows))
    w("")

    # ------------------------------------------------------------ 13.3 GC
    w("### 13.3 ProM a 16G: la generazione old del garbage collector")
    w("")
    w("Log del GC (`-XX:+PrintGCDetails`, JDK 8, Parallel GC) di ProM a `-Xmx16G` su un gradino riuscito (550k) e uno fallito (600k). Per `-Xmx16G` due terzi dell'heap sono 10.922,7 MiB.")
    w("")
    rows = []
    for n in (550, 600):
        p = HYP / f"h6_gc_{n}k_16g.log"
        if p.exists():
            g = _gc(p)
            rows.append([f"{n}k", fmt(g["old_cap"]), fmt(g["old_used"]), f"{100 * g['old_used'] / g['old_cap']:.1f}%".replace(".", ","), fmt(g["yng_cap"]), g["full"]])
    if rows:
        w(table(["Gradino", "Capacità max old (MiB)", "Old usata al massimo (MiB)", "Quota", "Capacità max young (MiB)", "Full GC"], rows))
        w("")
    w("Su `aoe-medium-100` e `o2c_100k` (log del GC della prova H2):")
    w("")
    rows = []
    for n in ("aoe-medium-100", "o2c_100k"):
        d = _j(HYP / f"h2_gc_{n}.json")
        if d:
            rows.append([n, fmt(d["plugin_s"].get("OC-PM Discovery")), fmt(d["gc_pause_total_s"]), f"{100 * (d['gc_share_of_discovery'] or 0):.1f}%".replace(".", ","), d["full_gc"]])
    w(table(["Dataset", "Discovery ProM (s)", "Pausa GC totale (s)", "Quota sulla discovery", "Full GC"], rows))
    w("")

    # ------------------------------------------------------------ 13.4 varianti
    w("### 13.4 Varianti sintetiche: tipi di evento e di oggetto (ProM contro PM4Py)")
    w("")
    w("Da `o2c_100k` (781.276 eventi, 6 tipi di evento, 5 di oggetto) due varianti con gli stessi eventi e relazioni: `a480` (480 tipi di evento) e `t27` (27 tipi di oggetto). Mediana (e run) in secondi, processo nuovo a ogni run, solo le run della prova (inizio prima delle 09:00).")
    w("")
    def sel(tool, ds):
        out = []
        for src in (runs,):
            for (variant, d2, mode), lst in src.items():
                if variant.startswith(f"{tool}-stress") and d2 == ds:
                    out += [r for r in lst if r["ts"] < "2026-11-30T09:00:00"]
        return out
    rows = []
    base = {}
    for ds, lab in (("o2c_100k", "base (6 tipi di evento, 5 di oggetto)"), ("o2c_100k_a480", "`a480` (480 tipi di evento)"), ("o2c_100k_t27", "`t27` (27 tipi di oggetto)")):
        pr, pm = sel("prom", ds), sel("pm4py", ds)
        v = lambda L, k: [r["phases"][k] for r in L if k in r.get("phases", {})]
        if not pr:
            continue
        d = {"prom": st.median(v(pr, "oc_pm_discovery")), "ocdfg": st.median(v(pm, "ocdfg")), "ocpn": st.median(v(pm, "ocpn"))}
        base = base or d
        rows.append([lab, f"{fmt(d['prom'])} (×{fmt(d['prom'] / base['prom'])}; run: {', '.join(fmt(x) for x in v(pr, 'oc_pm_discovery'))})", f"{fmt(d['ocdfg'])} (×{fmt(d['ocdfg'] / base['ocdfg'])})", f"{fmt(d['ocpn'])} (×{fmt(d['ocpn'] / base['ocpn'])})"])
    w(table(["Variante", "ProM `oc_pm_discovery`", "PM4Py OC-DFG", "PM4Py OC-PN"], rows))
    w("")
    s = _j(HYP / "h2_structure.json")
    if s:
        w("Struttura dei dataset (`scripts/exp_h2_structure.py`):")
        w("")
        w(table(["Dataset", "Eventi", "Tipi di evento", "Tipi di oggetto", "Relazioni evento-oggetto", "Relazioni oggetto-oggetto"],
                [[k, _it(v["eventi"]), v["tipi_evento_usati"], v["tipi_oggetto"], _it(v["relazioni_evento_oggetto"]), _it(v["relazioni_oggetto_oggetto"])] for k, v in s.items()]))
        w("")

    # ------------------------------------------------------------ 13.5 H3
    w("### 13.5 PM4Py in un processo già avviato: oggetto OCEL completo e minimale")
    w("")
    w("`scripts/exp_h3_pm4py_inprocess.py`: in un solo processo si chiama 3 volte la scoperta su un oggetto OCEL completo (`read_ocel2_json`) e su uno minimale (costruito come fa SOUP Studio: senza qualifier e relazioni oggetto-oggetto), nei due ordini. Secondi per chiamata.")
    w("")
    rows = []
    for f in sorted(glob.glob(str(HYP / "h3_*.json"))):
        d = _j(f)
        name = Path(f).stem[3:]
        for fn in ("ocdfg", "ocpn"):
            for var in ("full", "minimal"):
                cs = [c["s"] for c in d["calls"] if c["fn"] == fn and c["variant"] == var]
                if cs:
                    rows.append([name, fn, var, " / ".join(fmt(x) for x in cs)])
    w(table(["Dataset e ordine", "Funzione", "Oggetto", "Chiamate 1 / 2 / 3"], rows))
    w("")

    # ------------------------------------------------------------ 13.6 H1
    w("### 13.6 ProM contro PM4Py: equivalenza del modello e regola di spareggio degli eventi simultanei")
    w("")
    w("Archi dell'OC-DFG (`scripts/prom_vs_pm4py.py`, `results/prom_model/`, dettagli in `results/hyp/h1_detail_*.json`):")
    w("")
    rows = []
    for ds in ("o2c_100k", "o2c_250k", "aoe-medium-100", "aoe-small-1"):
        d = _j(HYP / f"h1_detail_{ds}.json")
        P, M = _j(ROOT / "results" / "prom_model" / f"{ds}.prom.json"), _j(ROOT / "results" / "prom_model" / f"{ds}.pm4py.json")
        if d and P and M:
            key = lambda e: (e["source"], e["target"], e["object_type"])
            kp, km = {key(e) for e in P["edges"]}, {key(e) for e in M["edges"]}
            rows.append([ds, _it(d["eventi"]), _it(d["archi_prom"]), _it(d["archi_pm4py"]), f"{_it(len(kp - km))} / {_it(len(km - kp))}", _it(d["n_event_couples_diversi"]), f"{_it(d['somma_event_couples_prom'])} / {_it(d['somma_event_couples_pm4py'])}"])
    w(table(["Dataset", "Eventi", "Archi ProM", "Archi PM4Py", "Archi solo di ProM / solo di PM4Py", "Archi in comune con event_couples diversi", "Somma event_couples ProM / PM4Py"], rows))
    w("")
    w("Ricostruzione dell'OC-DFG dal file OCEL con due regole di spareggio per gli eventi di uno stesso oggetto con lo stesso timestamp (`scripts/exp_h1_ties.py`): numero di archi con conteggi diversi dal modello dello strumento. ProM ordina per identificativo dell'evento (stringa), PM4Py lascia l'ordine del file.")
    w("")
    rows = []
    for f in sorted(glob.glob(str(HYP / "h1_ties_*.json"))):
        d = _j(f)
        a, b = d["regole"]["timestamp, poi ordine nel file"], d["regole"]["timestamp, poi id evento (stringa)"]
        rows.append([d["dataset"], f"{_it(d['oggetti_con_eventi_simultanei'])} / {_it(d['oggetti'])}", a["archi_diversi_da_pm4py"], a["archi_diversi_da_prom"], b["archi_diversi_da_pm4py"], b["archi_diversi_da_prom"]])
    w(table(["Dataset", "Oggetti con eventi simultanei", "Ordine nel file: diversi da PM4Py", "Ordine nel file: diversi da ProM", "Id stringa: diversi da PM4Py", "Id stringa: diversi da ProM"], rows))
    w("")

    # ------------------------------------------------------------ 13.7 H4
    w("### 13.7 Ordine degli identificativi dei nodi (Memgraph 3.13.2 e Neo4j 5.26)")
    w("")
    h4 = _j(HYP / "h4_ids.json")
    if h4:
        w(f"`scripts/exp_h4_ids.py`: {_it(h4['nodi_per_prova'])} nodi creati con un valore progressivo; inversioni = quante volte il valore decresce ordinando per `id(n)`.")
        w("")
        w(table(["Database", "Prova", "Inversioni", "Nodi"], [[p["db"], p["prova"], p.get("inversioni", "—"), _it(p.get("nodi"))] for p in h4["prove"]]))
        w("")

    # ------------------------------------------------------------ 13.8 H5
    w("### 13.8 Picchi simultanei e swap, SOUP Studio v2.0 su `o2c_250k` (csv, cold)")
    w("")
    h5 = _j(HYP / "h5_sync_o2c_250k.json")
    if h5:
        w(table(["Misura", "Valore"], [["Campioni sincroni", h5["campioni"]], ["Picco motore (MiB)", fmt(h5["picco_motore"])], ["Picco Memgraph (MiB)", fmt(h5["picco_db"])],
                                         ["Somma dei picchi singoli (MiB)", fmt(h5["somma_dei_picchi_singoli"])], ["Picco della somma simultanea (MiB)", fmt(h5["picco_somma_simultanea"])],
                                         ["Swap massimo usato (MiB)", fmt(h5["swap_massimo_usato_mib"])], ["RAM disponibile minima della VM (MiB)", fmt(h5["ram_vm_disponibile_minima_mib"])]]))
        w("")
        k = [(v, ds, m) for (v, ds, m) in runs if ds == "o2c_250k" and v.startswith("v2-csv") and "sync" in v]
        for key in k:
            for r in runs[key]:
                w(f"Fasi della run con campionatore (`{r['_file']}`): " + "; ".join(f"{a} {fmt(b)} s" for a, b in r["phases"].items()) + ".")
        w("")
    w("Discussione, limiti ed errori di metodo di tutte queste prove: nel testo della tesi.")
    w("")
