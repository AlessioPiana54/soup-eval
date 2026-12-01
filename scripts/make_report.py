#!/usr/bin/env python
"""Genera results/DOCUMENTO-DATI.md dai file results/raw/bench_*.jsonl (solo misure valide: no dry run, no warm-up,
no sottocartelle aborted*/superseded_4gb). Tutti i numeri delle tabelle sono calcolati qui: mediana [min-max] e n run.
Uso: .venv-bench/Scripts/python.exe scripts/make_report.py"""
from __future__ import annotations

import glob
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results" / "DOCUMENTO-DATI.md"

# ------------------------------------------------------------------ lettura
runs = defaultdict(list)   # (variante, dataset, modalita') -> [record run ok]
fails = defaultdict(list)  # idem -> [record run falliti]
metas = {}
for f in sorted(glob.glob(str(ROOT / "results/raw/bench_*.jsonl"))):
    rows = [json.loads(l) for l in open(f, encoding="utf-8") if l.strip()]
    if not rows or rows[0].get("dry_run"):
        continue
    m = rows[0]
    key = (m["variant"], m["dataset"], m["mode"])
    metas[key] = m
    for r in rows[1:]:
        if r.get("type") != "run" or r.get("warmup"):
            continue
        r = dict(r, _file=Path(f).name)
        (runs if r.get("ok") else fails)[key].append(r)


def vals(variant, ds, mode, phase, fn=None):
    out = []
    for r in runs.get((variant, ds, mode), []):
        p = r.get("phases", {})
        if fn:
            v = fn(r)
        else:
            v = p.get(phase)
        if v is not None:
            out.append(v)
    return out


def fmt(x):
    if x is None:
        return "—"
    s = f"{x:.3f}" if x < 0.1 else (f"{x:.2f}" if x < 100 else f"{x:.1f}")
    return s.replace(".", ",")


def cell(v):
    if not v:
        return "—"
    return f"{fmt(st.median(v))} [{fmt(min(v))}–{fmt(max(v))}] (n={len(v)})"


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def peak(variant, ds, mode, container):
    v = [r["peak_mem_mib"][container] for r in runs.get((variant, ds, mode), []) if r.get("peak_mem_mib") and container in r["peak_mem_mib"]]
    return v


def rss(variant, ds, mode):
    return [r.get("peak_rss_mib", r.get("peak_rss_client_mib")) for r in runs.get((variant, ds, mode), [])
            if r.get("peak_rss_mib", r.get("peak_rss_client_mib")) is not None]


def mem_cell(v):
    return "—" if not v else f"{st.median(v):.0f} (max {max(v):.0f})"


OCEL_DS = ["o2c_sv_1k", "o2c_sv_10k", "o2c_sv_100k", "o2c_1k", "o2c_10k", "o2c_100k", "aoe-small-1", "p2p", "hospital",
           "hiring", "order-management", "o2c", "aoe-medium-100"]
CAT = {  # dal catalogo dei dataset e dai meta dei generatori
    "o2c_sv_1k": (5895, "sintetico a valore singolo"), "o2c_sv_10k": (59019, "sintetico a valore singolo"),
    "o2c_sv_100k": (590098, "sintetico a valore singolo"), "o2c_1k": (7903, "sintetico"), "o2c_10k": (78052, "sintetico"),
    "o2c_100k": (781276, "sintetico"), "aoe-small-1": (823, "pubblico (Zenodo 11506366)"), "p2p": (8300, "pubblico (Zenodo 13879980)"),
    "hospital": (14642, "pubblico (Zenodo 13879980)"), "hiring": (18119, "pubblico (Zenodo 13879980)"),
    "order-management": (21008, "pubblico (Zenodo 8337464)"), "o2c": (28278, "pubblico (Zenodo 13879980)"),
    "aoe-medium-100": (188833, "pubblico (Zenodo 11506366)"), "o2c_250k": (1953220, "sintetico (scala 250k)"), "o2c_300k": (2342946, "sintetico (scala 300k)"), "o2c_350k": (2736052, "sintetico (scala 350k)"), "o2c_500k": (3909255, "sintetico (scala 500k)"),
    "order_process": (21, "esempio SOUP (21 eventi)"),
}
L = []
w = L.append

# ------------------------------------------------------------------ testo
w("# SOUP Studio v2.0 — documento dati della valutazione sperimentale")
w("")
w("Generato da `soup-eval/scripts/make_report.py` a partire da `soup-eval/results/raw/bench_*.jsonl` (misure del 2026-11-28/29; ultimo aggiornamento 2026-11-30: aggiunta la §13 con la prova di rottura di PM4Py e ProM e la verifica delle ipotesi, dai file `results/hyp/`). "
  "Ogni numero delle tabelle è calcolato da quei file (una riga JSON per run). Nelle celle: **mediana [min–max] (n = numero di run valide)**, "
  "in secondi salvo diversa indicazione. Dove un numero non è una misura ma una deduzione o una stima è scritto esplicitamente. "
  "Questo documento raccoglie i dati e le spiegazioni; non è il capitolo di tesi.")
w("")
w("## 1. Cosa è stato misurato e perché")
w("")
w("Obiettivo: valutare funzionamento e prestazioni di SOUP Studio v2.0 (branch `plugin-based`, tag `v2.0`, commit 988ee48) confrontandolo con:")
w("")
w("- **SOUP v1.0** (tag `v1.0`, commit 274c37a, monolitico, solo CSV, Memgraph): confronto sull'*import* CSV → EKG.")
w("- **PM4Py 2.7.17** e **ProM 6.16** (CLI, senza GUI): confronto solo sulla *discovery* object-centric.")
w("- **ocean-lib** (branch `main`, commit 034006b, successivo di un commit al tag `v1.1` (2978b05), quindi più recente) come applicazione standalone su Neo4j 5.26 Community, contro il pacchetto `ocean_aggregation` di SOUP v2.0 (Memgraph): confronto sull'*aggregazione OCEAN*.")
w("")
w("Backend di SOUP: solo Memgraph (v2.0: 3.13.2; v1.0: immagine memgraph-platform 2.14.1, mentre il README della v1.0 riporta un badge Memgraph 3.3.0 e il suo compose non fissa la versione). Neo4j Enterprise e strumenti commerciali sono fuori ambito.")
w("")
w("Il confronto funzionale (formati, analisi, piattaforma) è in `results/MATRICE-FUNZIONALE.md`; questo documento riguarda i dati di prestazione.")
w("")
w("## 2. Condizioni di misura (da dichiarare sempre)")
w("")
w("- **Macchina**: Intel i9-13900HX, 31,7 GB RAM, Windows 11, Docker Desktop con VM WSL2 da **16,6 GB di RAM**, 4 GB di swap, 32 CPU. PC alimentato a corrente, profilo del produttore su Performance, piano energetico Windows \"Prestazioni eccellenti\", sospensione disattivata, altri container fermi, applicazioni utente pesanti chiuse. Le misure fatte a batteria/modalità Office sono state scartate (`results/raw/aborted_battery/`).")
w("- **Nessun limite di memoria sui container** (scelta di progetto): il tetto effettivo è la VM Docker. Memgraph dichiara come proprio limite 15,49 GiB, cioè la memoria vista dalla VM. I picchi sono registrati senza distinguere tetti. Due serie v2.0 che in una prima passata toccarono un tetto di 4 GB (`o2c_sv_100k`, `o2c_100k`, csv) sono state **ripetute senza limite**; i vecchi file sono in `results/raw/superseded_4gb/` e non entrano in nessuna tabella.")
w("- **Protocollo**: 5 run per serie. **Cold** = stack riavviato prima di *ogni* run (per gli strumenti Docker; PM4Py e ProM partono sempre da un processo nuovo, per cui per loro non esiste una serie warm: il banco la prevede solo per gli strumenti con uno stack persistente, cioè v1.0, v2.0 e ocean-lib; la cache dei file del sistema operativo non è stata isolata). **Warm** = un solo riavvio, 1 run di riscaldamento scartata, poi 5 run sullo stesso stack. Una sola misura alla volta. Il campo `ts` di una run è l'ora di *inizio*.")
w("- **Tempi**: `perf_counter` del banco (`scripts/bench.py`) per le chiamate API; per ProM i tempi stampati dai plugin più il tempo totale dello script. **Memoria**: picco per run campionato con `docker stats` (circa 1–2 s: può mancare picchi più brevi) per i container, `psutil` (0,2 s) per i processi PM4Py/ProM.")
w("- **Il codice dei tool non è stato modificato**; gli script del banco stanno in `soup-eval/scripts/`.")
w("")
w("## 3. Dataset")
w("")
w("Pubblici (CC-BY-4.0, convertiti in OCEL 2.0 JSON e in CSV piatto) e sintetici (generatore deterministico `scripts/gen_ocel.py`, seed 42, order-to-cash con 5 tipi di oggetto e 6 attività). I CSV piatti perdono qualifier, relazioni oggetto-oggetto e attributi, quindi v1.0 e il percorso `csv_ekg` ricevono meno informazione dei percorsi OCEL.")
w("")
w(table(["Dataset", "Eventi", "Origine"], [[d, f"{CAT[d][0]:,}".replace(",", "."), CAT[d][1]] for d in OCEL_DS + ["o2c_250k", "o2c_300k", "o2c_350k", "o2c_500k"]]))
w("")
w("`order_process` (esempio incluso in SOUP) è stato misurato solo come CSV; la v1.0 lo importa con 22 entità contro le 16 della v2.0 perché non separa le celle multi-valore, quindi non è usato per confronti di prestazioni fra versioni.")
w("")

# ------------------------------------------------------------------ 4. v1 vs v2
w("## 4. SOUP v1.0 contro v2.0: import CSV → grafo")
w("")
w("**Cosa si misura.** v1.0: `POST /api/v2/graph` (CSV → EKG su Memgraph). v2.0 (percorso `csv_ekg`): `import` = `POST /api/v3/imports`; `rebuild` = `ekg.load` con `force` (ricostruisce il grafo dai file). Se l'import v2.0 includa già tutta la costruzione del grafo non è chiarito: per questo `rebuild` è riportato a parte e **non** va sommato a `import` senza ulteriori verifiche. Il confronto è valido solo dove i grafi sono equivalenti (verificato con `check_graph.py`: `hospital`, `o2c_sv_1k`, `o2c_sv_10k`, `o2c_sv_100k`; 0 % di celle multi-valore).")
w("")
rows = []
for ds in ["hospital", "o2c_sv_1k", "o2c_sv_10k", "o2c_sv_100k"]:
    r = [ds]
    for var, mode in [("v1", "cold"), ("v1", "warm")]:
        v = vals(var, ds, mode, "import")
        r.append(cell(v) if v else ("**fallita** (timeout Memgraph 600 s)" if fails.get((var, ds, mode)) else "—"))
    for mode in ("cold", "warm"):
        r.append(cell(vals("v2-csv", ds, mode, "import")))
    r.append(cell(vals("v2-csv", ds, "cold", "rebuild")))
    rows.append(r)
w(table(["Dataset", "v1.0 import cold", "v1.0 import warm", "v2.0 import cold", "v2.0 import warm", "v2.0 rebuild cold"], rows))
w("")
w("**Perché la v1.0 in cold cresce quasi quadraticamente.** La v1.0 crea le entità con `MERGE (e:Entity {Value, Type})` e solo *dopo* crea l'indice `:Entity(Value)`. In cold lo stack riparte da zero (senza persistenza) e il `MERGE` confronta ogni riga con le entità già create. Con l'indice presente (warm) gli stessi import durano una frazione. Su `o2c_sv_100k` in cold il `MERGE` supera il timeout di 600 s per transazione di Memgraph (default) e l'API risponde 400: **1 run, fallita**; la stessa cosa era successa in una prova manuale e in un tentativo precedente. Una run senza timeout **non è stata eseguita**: una stima per legge di potenza dai punti 1k e 10k (calcolo, non misura) dà circa 9–10 ore per una run (`notes/v1-100k-cold-stima.md`). La v1.0 warm su 100k richiede un warm-up su `o2c_sv_1k` per creare l'indice (`--warmup-ds`), perché il warm-up sullo stesso dataset in DB nuovo andrebbe in timeout.")
w("")
w("**Limiti della misura.** Memgraph differisce fra le versioni (2.14.1 contro 3.13.2); la v1.0 richiede il container Memgraph chiamato esattamente `soup-database` (rinominato temporaneamente quello dell'utente, poi ripristinato); il banco passa alla v1.0 tutte le colonne entità anche come `valuesColumn` (workaround, vedi §9); la v1.0 non ha un equivalente di `rebuild`.")
w("")

# ------------------------------------------------------------------ 5. v2 scala
for path, title, phases in [("v2-csv", "percorso CSV (`csv_ekg` → EKG su Memgraph)", ["import", "rebuild", "ocdfg", "ocpn"]),
                            ("v2-ocel", "percorso OCEL 2.0 (`ocel.tables`, senza Memgraph per l'import)", ["import", "ocdfg", "ocpn"])]:
    if path == "v2-csv":
        w("## 5. SOUP v2.0: tutte le fasi su tutti i dataset")
        w("")
        w("`ocdfg` = `pm4py_ocdfg.discover`, `ocpn` = `pm4py_ocpn.discover`, entrambe su tutti i tipi di oggetto del dataset; leggono l'EKG in memoria con pandas, sotto lock di sessione. Nel percorso OCEL `import` memorizza tabelle su file (nessun grafo Memgraph, nessun `rebuild`).")
        w("")
    w(f"### 5.{'1' if path == 'v2-csv' else '2'} {title}, cold")
    w("")
    dss = OCEL_DS + (["order_process"] if path == "v2-csv" else [])
    w(table(["Dataset"] + phases, [[d] + [cell(vals(path, d, "cold", p)) for p in phases] for d in dss]))
    w("")
    w(f"### 5.{'1' if path == 'v2-csv' else '2'}b {title}, warm")
    w("")
    w(table(["Dataset"] + phases, [[d] + [cell(vals(path, d, "warm", p)) for p in phases] for d in dss]))
    w("")

# ------------------------------------------------------------------ 6. discovery
w("## 6. Discovery object-centric: v2.0 contro PM4Py e ProM (cold)")
w("")
w("**Cosa si confronta e cosa no.** PM4Py: `read` = lettura OCEL 2.0 JSON, `ocdfg` = `discover_ocdfg`, `ocpn` = `discover_oc_petri_net` (processo Python nuovo per ogni run, lettura inclusa nel processo ma cronometrata a parte). SOUP v2.0 usa **PM4Py 2.7.17 dentro il motore**, quindi le colonne `ocdfg`/`ocpn` misurano la stessa libreria con un contorno diverso (lettura dell'EKG da Memgraph o dalle tabelle, API HTTP, lock). **ProM** (eseguito da riga di comando, senza GUI: script di due righe `import_ocel_2_0_from_json` + `oc_pm_discovery` lanciato da `tools/scripts/prom_run.sh`, JVM con `-Xmx16G`): `import_ocel` e `oc_pm_discovery` sono i tempi dei plugin. `oc_pm_discovery` restituisce un `AnnotatedModel`; il plugin esegue solo `new AnnotatedModel(log)` e il costruttore calcola tutto (attività, archi per tipo di oggetto, misure, attività iniziali e finali), quindi il tempo misurato è un calcolo completo. Il modello è stato **esportato e confrontato con l'OC-DFG di PM4Py** (§6.4): è un OC-DFG, quindi la colonna ProM è confrontabile con `ocdfg` (con le riserve di §6.4); **ProM non ha un plugin OC-PN**, quindi per OC-PN il confronto è solo fra PM4Py e SOUP.")
w("")
hdr = ["Dataset", "v2.0-OCEL ocdfg", "v2.0-CSV ocdfg", "PM4Py ocdfg", "ProM oc_pm_discovery (OC-DFG)"]
w("### 6.1 OC-DFG (v2.0, PM4Py, ProM)")
w("")
w(table(hdr, [[d, cell(vals("v2-ocel", d, "cold", "ocdfg")), cell(vals("v2-csv", d, "cold", "ocdfg")), cell(vals("pm4py", d, "cold", "ocdfg")),
               cell(vals("prom", d, "cold", "oc_pm_discovery"))] for d in OCEL_DS]))
w("")
w("### 6.2 OC-PN")
w("")
w(table(["Dataset", "v2.0-OCEL ocpn", "v2.0-CSV ocpn", "PM4Py ocpn"], [[d, cell(vals("v2-ocel", d, "cold", "ocpn")), cell(vals("v2-csv", d, "cold", "ocpn")), cell(vals("pm4py", d, "cold", "ocpn"))] for d in OCEL_DS]))
w("")
w("### 6.3 Caricamento del log")
w("")
w(table(["Dataset", "v2.0-OCEL import", "v2.0-CSV import", "v2.0-CSV rebuild", "PM4Py read", "ProM import_ocel", "ProM wall_total"],
        [[d, cell(vals("v2-ocel", d, "cold", "import")), cell(vals("v2-csv", d, "cold", "import")), cell(vals("v2-csv", d, "cold", "rebuild")),
          cell(vals("pm4py", d, "cold", "read")), cell(vals("prom", d, "cold", "import_ocel")), cell(vals("prom", d, "cold", "wall_total"))] for d in OCEL_DS]))
w("")
w("`wall_total` di ProM include l'avvio e la chiusura della JVM (heap `-Xmx16G`); **16 GB è la configurazione usata in tutte le misure di ProM, impostata da noi (`--prom-xmx 16G`), non il default di ProM**: i lanciatori forniti con ProM 6.16 (`ProM616.bat`, `ProM616.sh`, `ProM616.l4j.ini`) impostano `-Xmx4G`, e il banco stesso usa 4G se l'opzione manca. 16G è stato scelto per avvicinare la memoria disponibile a ProM a quella della VM Docker di SOUP (15,5 GiB) senza penalizzarlo con lo scarto del default; il tetto Docker è un limite del processo intero, il `-Xmx` è solo l'heap Java (la JVM usa memoria in più per metaspace e buffer nativi). Per questo supera la somma dei tempi dei plugin. Le colonne v2.0-CSV usano il CSV piatto (meno informazione dell'OCEL), quindi non sono equivalenti per contenuto alle altre.")
w("")

# ------------------------------------------------------------------ 6.4 verifica del modello di ProM
import json as _json
PM = ROOT / "results" / "prom_model"
CMP = ["p2p", "hospital", "hiring", "o2c", "order-management", "o2c_sv_1k", "o2c_1k", "o2c_sv_10k", "o2c_10k", "aoe-small-1"]
rows6 = []
tot_same_edges = tot_same_ec = tot_same_se = 0
for ds in CMP:
    fp, fm = PM / f"{ds}.prom.json", PM / f"{ds}.pm4py.json"
    if not (fp.exists() and fm.exists()):
        continue
    P = _json.load(open(fp, encoding="utf-8")); M = _json.load(open(fm, encoding="utf-8"))
    k_ = lambda e: (e["source"], e["target"], e["object_type"])  # noqa: E731
    pe = {k_(e): e for e in P["edges"]}; me = {k_(e): e for e in M["edges"]}
    common = set(pe) & set(me)
    only = len(set(pe) ^ set(me))
    d_ec = sum(1 for k in common if pe[k]["event_couples"] != me[k]["event_couples"])
    sum_p = sum(e["event_couples"] for e in pe.values()); sum_m = sum(e["event_couples"] for e in me.values())
    se = 0
    for pk, mk in (("start_activities", "start_activities_objects"), ("end_activities", "end_activities_objects")):
        for ot in set(P[pk]) | set(M[mk]):
            pa, ma = P[pk].get(ot, {}), M[mk].get(ot, {})
            se += sum(1 for a in set(pa) | set(ma) if pa.get(a) != ma.get(a))
    tot_same_edges += (only == 0); tot_same_ec += (only == 0 and d_ec == 0); tot_same_se += (se == 0)
    rows6.append([ds, f"{P['n_events']:,}".replace(",", "."), len(pe), len(me), only, d_ec, f"{sum_p:,} / {sum_m:,}".replace(",", "."), se])
w("### 6.4 Verifica del modello di ProM contro l'OC-DFG di PM4Py")
w("")
w("Per verificare che `oc_pm_discovery` produca lo stesso oggetto di `discover_ocdfg` ho scritto un piccolo programma Java (`tools/scripts/PromExport.java`, lanciato da `prom_export.sh`, JDK 8) che importa l'OCEL con `OCEL2JSONImporter`, costruisce l'`AnnotatedModel` (lo stesso del plugin) e lo scrive in JSON; lo stesso log è stato letto da PM4Py (`discover_ocdfg`) e i due modelli confrontati arco per arco. Un arco è (attività sorgente, attività destinazione, tipo di oggetto); `event_couples` è il numero di coppie di eventi che lo realizzano. File in `results/prom_model/`. Sono **dataset piccoli e medi** (fino a 78.052 eventi): non ho esportato il modello sui dataset grandi.")
w("")
w(table(["Dataset", "Eventi", "Archi ProM", "Archi PM4Py", "Archi presenti in uno solo", "Archi con event_couples diversi", "Somma event_couples (ProM / PM4Py)", "Voci iniziali/finali diverse"], rows6))
w("")
w(f"**Risultato.** L'insieme degli archi coincide in {tot_same_edges} dataset su {len(rows6)}, e in {tot_same_ec} dataset su {len(rows6)} coincidono anche tutti i conteggi `event_couples`. Dove differiscono (tranne `aoe-small-1`), le differenze sono di ±1 fra archi fratelli (es. `p2p`, tipo `Purchase Requisition`: ProM 599, 301, 194, 142 contro PM4Py 598, 302, 195, 141, somma 1.236 in entrambi; in `order-management` la somma totale differisce di 1), compatibili con il caso in cui eventi dello stesso oggetto hanno lo stesso timestamp e i due strumenti li ordinano in modo diverso (stessa causa trovata fra SOUP e ocean-lib in §7: **ipotesi coerente con i dati, non verificata per questi due strumenti**). L'unico dataset con archi presenti in uno solo è `aoe-small-1`: 976 archi in ProM e 984 in PM4Py, di cui 163 solo in ProM e 171 solo in PM4Py, con 150 conteggi diversi sui 813 archi comuni; non ho analizzato in dettaglio quel log (ipotizzo molti eventi simultanei, non verificato). Le attività iniziali e finali (contate per numero di **oggetti**) coincidono in {tot_same_se} dataset su {len(rows6)}; nei restanti, `p2p` ha 2 voci diverse di ±1 oggetto (249 contro 248 e 718 contro 719) e `aoe-small-1` ne ha 13.")
w("")
w("**Cosa non coincide per definizione**: `unique_objects` e `total_objects` degli archi sono calcolati in modo diverso (es. `hospital`, arco `Registration → Initial Evaluation` per `Patient`: ProM 2.399 e 4.000, PM4Py 2.000 e 2.000, con 2.000 coppie di eventi in entrambi); non vanno confrontati. Per le attività iniziali e finali PM4Py espone sia gli eventi sia gli oggetti: va usato il conteggio per oggetti, che è quello di ProM.")
w("")
w("**Conclusione per il confronto.** `oc_pm_discovery` calcola un OC-DFG equivalente a quello di PM4Py (stesso insieme di archi in 9 dataset su 10 e stessi conteggi in 7 su 10; le differenze residue sono piccole e compatibili con eventi simultanei, tranne `aoe-small-1` che differisce di più). La colonna ProM di §6.1 è quindi **confrontabile con OC-DFG**; con OC-PN no (ProM non lo offre). L'equivalenza è verificata sui dataset elencati; **aggiornamento 2026-11-30 (§13.6):** sui sintetici grandi (`o2c_100k`, `o2c_250k`) i modelli sono identici, ma su `aoe-medium-100` non coincidono (23.094 contro 24.471 archi) e la differenza, come quella di `aoe-small-1`, `p2p` e `order-management`, è interamente spiegata dalla regola con cui i due strumenti ordinano gli eventi con lo stesso timestamp. Resta il fatto che ProM (Java) e PM4Py (Python) sono implementazioni diverse, quindi il confronto dei tempi è fra implementazioni, non solo fra piattaforme.")
w("")

# ------------------------------------------------------------------ 7. OCEAN
w("## 7. Aggregazione OCEAN: ocean-lib standalone contro SOUP v2.0")
w("")
w("**Dataset e specifica.** `order-management` (21.008 eventi, 10.840 oggetti). Stessa specifica di `ocean-lib/datasets/order-management/main.py`, 4 passi in quest'ordine: (1) ENTITIES `customers` per `id`; (2) ENTITIES `orders` per `Type` con `price >= 1000` e AVG di `price`; (3) idem con `price < 1000`; (4) EVENTS per attività. In SOUP: import con il ponte `ocel2_oced_bridge.ocel2_to_oced` su Memgraph (conserva `price` come numero; non conserva qualifier e relazioni oggetto-oggetto), tipi `obj_customers`/`obj_orders`, proprietà `attr_price`, raggruppamento `Value` (= id) e `ActivityName`.")
w("")
w("**Equivalenza del grafo (verificata una volta, fuori dalle misure)** confrontando il grafo lasciato da ocean-lib in Neo4j con quello di SOUP in Memgraph. **Identici**: i nodi (8.913 `Class`, 10.840 `Entity`, 21.008 `Event`), le relazioni `CORR` (147.385), `CORR_C` (64.934), `OBS` (31.848), il numero di relazioni `DF` (136.545), i nodi `Class` per tipo (customers 15, employees 18, items 7.659, orders 2, packages 1.128, products 20, 71 di evento), la ripartizione degli ordini (1.462 con prezzo ≥ 1000, media 3062,44; 538 con prezzo < 1000, media 529,03) e le somme dei conteggi `DF_C` per tipo. **Differenze**: (1) **archi `DF`**: pur essendo lo stesso numero (136.545), 867 archi per parte (0,64 %) hanno estremi diversi, in 59 oggetti dei tipi `products`, `employees` e `items`. In tutti e 59 gli oggetti ci sono almeno due eventi con lo **stesso timestamp** (nel log 2.131 eventi su 21.008 condividono il timestamp con un altro evento), che i due strumenti ordinano in modo diverso nella sequenza dell'oggetto: per il prodotto `iPad_Pro`, SOUP ordina `create_p-660007` prima di `pick_i-880050`, ocean-lib il contrario, con identico istante. (2) Di conseguenza le relazioni `DF_C` sono 4.223 in SOUP contro 4.219 in ocean-lib, tutte nel tipo `items` (549 contro 545), con la stessa somma dei conteggi (53.276). La regola è nel codice ed è la stessa: SOUP (`ekg/server/schema.py`: `ORDER BY e.Timestamp, ID(e)`) e ocean-lib (`query/init_query.py`: `ORDER BY e.eventDatetime, ID(e)`) ordinano per timestamp e, a parità, per identificativo interno del nodo, che di norma segue l'ordine di inserimento (assunzione non verificata sui due database). Quello che cambia è l'ordine di caricamento: i due file di partenza elencano gli eventi simultanei in ordine diverso (su 1.064 gruppi di eventi con lo stesso timestamp, 536 hanno ordine diverso fra il CSV di ocean-lib e l'OCEL JSON importato da SOUP) e nei casi esaminati l'ordine osservato negli archi `DF` coincide con quello del rispettivo file. Nei due database i timestamp degli stessi eventi differiscono inoltre di 2 ore in valore assoluto (SOUP 09:58:42, ocean-lib 07:58:42Z negli eventi controllati): è la differenza di fuso già annotata per i dataset convertiti e non cambia l'ordine relativo. Il grafo di classi è quindi **equivalente per dimensioni e struttura, ma non identico negli archi `DF`/`DF_C`** per via dell'ordinamento degli eventi simultanei.")
w("")
oc = ("ocean", "order-management")
def ocv(mode, f):
    return [f(r) for r in runs.get(("ocean", "order-management", mode), [])]
w("### 7.1 ocean-lib standalone (Neo4j 5.26 Community)")
w("")
w("Voci del file `benchmark` di ocean-lib, nell'ordine: `step_0`–`step_3` = i quattro passi; `step_4` = FINALIZATION; `step_5` = TOTAL; `step_6` = RELATIONSHIPS. Nel codice (`aggregate_ekg.py`) **TOTAL è il tempo dell'intera `aggregate()`**, cioè contiene già i quattro passi, la finalizzazione e il contatore sulle classi; RELATIONSHIPS (inferenza di `DF_C`/`CORR_C`) è separata. Il tempo di aggregazione corretto è quindi **TOTAL + RELATIONSHIPS** (colonna `agg.`). `wall_total` comprende anche l'avvio del processo Python e il **caricamento dell'EKG dai CSV** (`first_load=True`) e va quindi confrontato con import + aggregazione di SOUP.")
w("")
rows = []
for mode in ("cold", "warm"):
    g = lambda ph: cell(vals("ocean", "order-management", mode, ph))
    agg = [r["phases"]["step_5"] + r["phases"]["step_6"] for r in runs.get(("ocean", "order-management", mode), [])]
    rows.append([mode, g("step_0"), g("step_1"), g("step_2"), g("step_3"), g("step_4"), g("step_5"), g("step_6"), cell(agg), g("wall_total")])
w(table(["Modo", "passo 1", "passo 2", "passo 3", "passo 4", "FINALIZATION", "TOTAL", "RELATIONSHIPS", "agg. = TOTAL+REL.", "wall_total"], rows))
w("")
w("*Correzione di un mio errore*: il campo `aggregation_total` scritto dal banco nei file grezzi è la somma di tutte e sette le voci, quindi **conta due volte** passi e finalizzazione (già inclusi in TOTAL). Non va usato; in questo documento non compare, e nel riepilogo `summary.md`/`runs.csv` è ricalcolato come TOTAL + RELATIONSHIPS (i file grezzi non sono stati modificati).")
w("")
w("### 7.2 SOUP v2.0 (`ocean_aggregation`, Memgraph)")
w("")
w("`import` = `POST /imports` con il ponte OCEL→OCED; `ocean` = durata della chiamata `POST /operations/ocean_aggregation.aggregate/run` (include validazione, `EXPLAIN` delle query, aggregazione e salvataggio dell'oggetto); `TOTAL interno` = il campo `TOTAL` del benchmark restituito da SOUP (la stessa definizione di TOTAL di ocean-lib, perché il pacchetto contiene la `ocean_lib` originale non modificata). Di SOUP non sono stati registrati i tempi di RELATIONSHIPS né dei singoli passi.")
w("")
rows = []
for label, var, mode in [("cold", "v2-oced-ocean", "cold"), ("warm, senza pausa", "v2-oced-ocean", "warm"), ("warm, pausa di 150 s tra le run", "v2-oced-ocean-pausa", "warm")]:
    k = (var, "order-management", mode)
    internal = [r["ocean_internal_total_s"] for r in runs.get(k, []) if r.get("ocean_internal_total_s") is not None]
    tot = [r["phases"]["import"] + r["phases"]["ocean"] for r in runs.get(k, [])]
    rows.append([label, cell(vals(var, "order-management", mode, "import")), cell(vals(var, "order-management", mode, "ocean")), cell(internal), cell(tot)])
w(table(["Serie", "import", "ocean (chiamata API)", "TOTAL interno", "import + ocean"], rows))
w("")
w("**Serie warm di SOUP: deriva dovuta a Memgraph.** In warm il tempo cresce a ogni run (vedi la tabella per run in appendice). Causa verificata: dopo la cancellazione dell'oggetto il grafo è vuoto (0 nodi) ma gli *indici* di Memgraph conservano le voci dei nodi cancellati (65.040 su `Entity`, 126.048 su `Event` dopo 6 cicli = 6 × 10.840 e 6 × 21.008), e il garbage collector le libera solo dopo circa 2 minuti (dopo l'attesa gli indici sono tornati a 0). Con cicli di pochi secondi le voci si accumulano. Nelle serie warm v2.0 csv che ho controllato run per run (`o2c_10k`, `o2c_sv_10k`, `hospital`, `p2p`; cicli più lunghi) non si vede una deriva evidente; le altre serie non sono state esaminate una per una. La serie **cold non è toccata** (lo stack riparte da zero ad ogni run). Per averne anche una warm pulita è stata aggiunta la serie **con pausa di 150 s tra le run** (`--pause 150`, variante `v2-oced-ocean-pausa`, 5 run più il warm-up scartato), che lascia al garbage collector il tempo di liberare gli indici: i suoi valori per run (Appendice A) restano nell'intervallo [min–max] della tabella, senza la crescita della serie senza pausa. Il confronto warm con ocean-lib va fatto con questa serie.")
w("")
w("### 7.3 Lettura del confronto")
w("")
w("I numeri non sono omogenei e vanno letti per fase: ocean-lib carica l'EKG dai CSV dentro lo stesso processo (nel `wall_total`), SOUP lo importa a parte e poi esegue l'aggregazione tramite API. Il confronto più stretto è **TOTAL contro TOTAL interno** (stessa definizione, stesso codice di generazione delle query, motori diversi: Neo4j 5.26 Community contro Memgraph 3.13.2). Il confronto ampio è `wall_total` (ocean-lib) contro `import + ocean` (SOUP). Le due basi dati hanno configurazioni diverse (Neo4j: heap 4 GB e page cache 2 GB come configurazione interna del tool; Memgraph: nessuna).")
w("")
w("Picchi di memoria (MiB, mediana dei picchi per run, tra parentesi il massimo): ")
w("")
mrows = []
for mode in ("cold", "warm"):
    mrows.append([f"ocean-lib {mode}", f"Neo4j: {mem_cell(peak('ocean', 'order-management', mode, 'eval-neo4j'))}", f"client Python: {mem_cell(rss('ocean', 'order-management', mode))}"])
    mrows.append([f"SOUP v2.0 {mode}", f"database: {mem_cell(peak('v2-oced-ocean', 'order-management', mode, 'eval-v2-database'))}", f"engine: {mem_cell(peak('v2-oced-ocean', 'order-management', mode, 'eval-v2-engine'))}"])
mrows.append(["SOUP v2.0 warm con pausa", f"database: {mem_cell(peak('v2-oced-ocean-pausa', 'order-management', 'warm', 'eval-v2-database'))}", f"engine: {mem_cell(peak('v2-oced-ocean-pausa', 'order-management', 'warm', 'eval-v2-engine'))}"])
w(table(["Serie", "DB", "Altro"], mrows))
w("")

# ------------------------------------------------------------------ 8. scala
w("## 8. Scala: oltre `o2c_100k` (gradini a 250k, 350k e 500k ordini)")
w("")
w("Per scelta la scala è stata spinta oltre il massimo della matrice con pochi gradini, SOUP v2.0, percorso CSV, cold. Ordine cronologico: `o2c_500k` (500.000 ordini, 3.909.255 eventi, CSV da 267 MB) fallito alla prima run; `o2c_250k` (250.000 ordini, 1.953.220 eventi, CSV da 131 MB) come gradino intermedio, completato; poi, su richiesta, una seconda run del 500k (fallita di nuovo) e un gradino `o2c_350k` (350.000 ordini, 2.736.052 eventi, CSV da 185 MB). Infine, per localizzare la soglia fra 250k e 350k, `o2c_300k` (300.000 ordini, 2.342.946 eventi, CSV da 158 MB). Ogni gradino è **1 run** (il 500k 2). AoE 1000 partite era condizionato al successo del 500k e **non è stato tentato**.")
w("")
SC = [("o2c_100k", "v2-csv", 5), ("o2c_250k", "v2-csv-scale250k", 1), ("o2c_300k", "v2-csv-scale300k", 1), ("o2c_350k", "v2-csv-scale350k", 1), ("o2c_500k", "v2-csv-scale500k", 2)]
def esito(r):
    err = r.get("error", "")
    pp = r.get("phases_partial") or {}
    if "Memory limit exceeded" in err:
        return "**fallito**: Memgraph esaurisce la memoria in `ekg.load`"
    if "ConnectionError" in err or "RemoteDisconnected" in err:
        if "rebuild" in pp and "ocdfg" not in pp:
            where = " durante OC-DFG"
        elif pp:
            where = " dopo " + ", ".join(pp)
        else:
            where = ""
        return "**fallito**: connessione al motore caduta" + where + " (motore ucciso per memoria, evento Docker `oom`)"
    return "**fallito**"
rows = []
for ds, var, nruns in SC:
    key = (var, ds, "cold")
    ev = f"{CAT[ds][0]:,}".replace(",", ".")
    if runs.get(key):
        eng = [r["peak_mem_mib"]["eval-v2-engine"] for r in runs[key]]
        dbm = [r["peak_mem_mib"]["eval-v2-database"] for r in runs[key]]
        rows.append([ds, ev, cell(vals(var, ds, "cold", "import")), cell(vals(var, ds, "cold", "rebuild")),
                     cell(vals(var, ds, "cold", "ocdfg")), cell(vals(var, ds, "cold", "ocpn")),
                     f"{max(eng):.0f}", f"{max(dbm):.0f}", f"completato ({len(runs[key])}/{nruns})"])
    elif fails.get(key):
        fl = fails[key]
        eng = [r["peak_mem_mib"]["eval-v2-engine"] for r in fl if r.get("peak_mem_mib")]
        dbm = [r["peak_mem_mib"]["eval-v2-database"] for r in fl if r.get("peak_mem_mib")]
        rows.append([ds, ev, "—", "—", "—", "—", f"{max(eng):.0f}", f"{max(dbm):.0f}", f"{esito(fl[0])} ({len(fl)}/{len(fl)} run)"])
w(table(["Dataset", "Eventi", "import", "rebuild", "ocdfg", "ocpn", "picco motore (MiB, max)", "picco Memgraph (MiB, max)", "Esito"], rows))
w("")
w("Per `o2c_100k` i tempi sono la mediana di 5 run cold e i picchi il massimo fra le 5; per gli altri gradini sono i valori dell'unica run (o il massimo fra le 2 del 500k). I picchi sono campionati ogni 1–2 s e motore e Memgraph sono campionati separatamente (non sono contemporanei); per i gradini falliti il picco finale non è stato visto. Le fasi di una run fallita non vengono scritte dal banco: **non so in quale fase** sia avvenuto il fallimento del 350k.")
w("")
fl = fails.get(("v2-csv-scale500k", "o2c_500k", "cold"), [])
if fl:
    w(f"**`o2c_500k`: fallimento in {len(fl)} run su {len(fl)}.** `ekg.load` (costruzione del grafo) risponde HTTP 500: *«event creation failed … Memory limit exceeded! Current use is 15.49GiB, while the maximum allowed size for allocation is set to 15.49GiB»*. È Memgraph che esaurisce il proprio limite (pari alla memoria della VM) mentre crea gli eventi (`OOMKilled` dei container: falso; errore applicativo di Memgraph, non processo ucciso). Dopo il fallimento Memgraph resta in uno stato in cui anche semplici interrogazioni vengono rifiutate per lo stesso motivo. File: " + ", ".join(f"`results/raw/{r['_file']}`" for r in fl) + ".")
    w("")
fl = fails.get(("v2-csv-scale300k", "o2c_300k", "cold"), [])
if fl:
    r = fl[0]
    pp = r.get("phases_partial") or {}
    w(f"**`o2c_300k`: fallimento (1 run).** Stessa modalità del 350k: `ConnectionError: Remote end closed connection without response`. Il banco ha registrato le fasi completate prima del fallimento (import {fmt(pp.get('import'))} s, rebuild {fmt(pp.get('rebuild'))} s), quindi il motore è stato ucciso **durante OC-DFG**. Gli eventi di Docker mostrano sul container `eval-v2-engine` un evento `oom` seguito da `die` con codice 137 circa 854 secondi dopo l'avvio dello stack (18:50:28 → 19:04:42), cioè circa 690 s dentro OC-DFG (calcolo: 854 − {pp.get('import', 0) + pp.get('rebuild', 0):.0f} s di import e rebuild); per confronto OC-DFG a 250k è durato 619 s e ha chiuso. Picco campionato del motore {r['peak_mem_mib']['eval-v2-engine']:.0f} MiB, di Memgraph {r['peak_mem_mib']['eval-v2-database']:.0f} MiB. File: `results/raw/{r['_file']}`.")
    w("")
fl = fails.get(("v2-csv-scale350k", "o2c_350k", "cold"), [])
if fl:
    r = fl[0]
    w(f"**`o2c_350k`: fallimento (1 run), di natura diversa dal 500k.** Il banco riceve `ConnectionError: Remote end closed connection without response`: il motore ha chiuso la connessione. Gli eventi di Docker per l'intervallo della run mostrano sul container `eval-v2-engine` un evento **`oom`** seguito da `die` con codice 137 circa 971 secondi dopo il riavvio dello stack (poi riavviato dalla policy del container). Il motore è quindi stato **ucciso per memoria** (picco campionato {r['peak_mem_mib']['eval-v2-engine']:.0f} MiB per il motore e {r['peak_mem_mib']['eval-v2-database']:.0f} MiB per Memgraph; il solo motore supera l'80 % della VM). La fase in corso non è determinata (non registrata, e i log del container sono andati perduti al riavvio). File: `results/raw/{r['_file']}`.")
    w("")
k2 = ("v2-csv-scale250k", "o2c_250k", "cold")
if runs.get(k2):
    ph2 = runs[k2][0]["phases"]
    w(f"**`o2c_250k`: completato.** Tutte e quattro le fasi hanno terminato senza errori; OC-DFG richiede {fmt(ph2['ocdfg'])} s e OC-PN {fmt(ph2['ocpn'])} s. Picco del motore {max(r['peak_mem_mib']['eval-v2-engine'] for r in runs[k2]):.0f} MiB e di Memgraph {max(r['peak_mem_mib']['eval-v2-database'] for r in runs[k2]):.0f} MiB: la loro somma supera i 16,6 GB della VM, quindi o i due picchi non sono contemporanei (probabile: Memgraph costruisce il grafo, il motore lo legge in pandas durante la discovery) oppure è intervenuto lo swap da 4 GB; **non l'ho verificato**. Il solo motore arriva a circa l'80 % della memoria della VM (12.646 su 15.856 MiB).")
    w("")
w("**Punto di rottura.** Sulla configurazione misurata (VM Docker da 16,6 GB, nessun limite sui container) la v2.0 completa 1.953.220 eventi (250k) e fallisce già a 2.342.946 (300k): il motore viene ucciso per OOM durante OC-DFG. Il 350k fallisce allo stesso modo (fase non registrata, il banco allora non scriveva le fasi parziali); a 3.909.255 (500k) fallisce prima, nella costruzione del grafo, perché Memgraph esaurisce la memoria. La soglia sta quindi **fra 1,95 M e 2,34 M eventi** (+20 % di dati fra i due gradini) ed è il **motore (PM4Py legge l'EKG in pandas)** il primo a cedere, durante la discovery, non Memgraph. Ogni gradino è una sola run (il 500k due), quindi la riproducibilità del 250k, del 300k e del 350k non è verificata; l'esito dipende dalla memoria della VM (16,6 GB), non è una proprietà assoluta del tool. AoE 1000 partite (stimate nell'ordine di 1,9 M eventi, deduzione dal rapporto con `aoe-medium-100`) non è stato misurato.")
w("")

# ------------------------------------------------------------------ 9. findings
w("## 9. Findings verificati (con fonte)")
w("")
F = [
    ("v1.0", "`valuesColumn` vuoto genera una query Cypher con virgola finale (errore di sintassi Memgraph).", "smoke test 2026-11-27, `notes/smoke-test-2026-11-27.md`"),
    ("v1.0", "Le relazioni CORR si costruiscono da `e.<colonna>`: ogni colonna entità deve comparire anche in `valuesColumn` (il banco le passa tutte: workaround).", "`scripts/bench.py` `run_v1`, prove manuali"),
    ("v1.0", "L'API di cancellazione dataset non svuota i nodi in Memgraph; il banco svuota con `mgconsole` fuori dalla misura.", "prove manuali"),
    ("v1.0", "L'indice `:Entity(Value)` è creato dopo il `MERGE` delle entità: import cold quasi quadratico; 100k cold supera il timeout Memgraph da 600 s. L'indice sopravvive a `DETACH DELETE`, quindi il \"warm\" della v1.0 è \"indice presente\".", "`notes/v1-100k-cold-stima.md`, `Services/generic_graph_service.py` della v1.0"),
    ("v1.0", "Non separa le celle multi-valore (`order_process`: 22 entità contro 16): equivalenza dei grafi solo su `hospital` e `o2c_sv_*`.", "`scripts/check_graph.py`"),
    ("v2.0", "Con tetto di 4 GB il motore (PM4Py legge l'EKG in pandas) toccava il limite su `o2c_100k` e `o2c_sv_100k`; in warm su `o2c_100k` 2 run su 5 sono fallite. L'OOM è **dedotto** (connessione caduta e riavvio), `OOMKilled` non verificato.", "`results/raw/superseded_4gb/`"),
    ("v2.0", "A 1,95 M eventi (`o2c_250k`) la matrice completa tutte le fasi; a 2,34 M (`o2c_300k`) e a 2,74 M (`o2c_350k`) il motore viene ucciso per OOM (evento Docker `oom`, exit 137): nel 300k durante OC-DFG, dopo ~690 s; a 3,9 M (`o2c_500k`, 2 run su 2) `ekg.load` esaurisce la memoria di Memgraph (15,49 GiB) e fallisce con HTTP 500.", "§8, eventi Docker"),
    ("v2.0", "Dopo cancellazione di un oggetto, gli indici di Memgraph conservano voci dei nodi cancellati finché il GC non interviene (~2 min); cicli ravvicinati di import+aggregazione+cancellazione allungano i tempi.", "§7.2, misura diretta con `SHOW INDEX INFO`"),
    ("v2.0", "`ocean_aggregation` su Memgraph funziona su EKG importati dal ponte OCEL→OCED (con attributi numerici); l'adapter accetta per ENTITIES solo proprietà esistenti nel nodo (sul grafo importato dal ponte: `Type`, `Value`, `wyId`, `attr_*`); il raggruppamento per `id` di ocean-lib è stato reso con `Value`, che contiene lo stesso identificativo.", "§7, `contributions.py`"),
    ("v2.0", "`SUM`/`AVG` richiedono proprietà numeriche; le proprietà extra del CSV EKG sono testo e vengono rifiutate; `MINMAX` è dichiarato non disponibile.", "README di `ocean_aggregation`"),
    ("v2.0 / ocean-lib", "Con eventi dello stesso oggetto che hanno lo stesso timestamp (2.131 eventi su 21.008 in `order-management`) l'ordine nelle sequenze `DF` dipende dallo strumento: 867 archi `DF` su 136.545 differiscono, 59 oggetti coinvolti, tutti con pareggi di timestamp; ne deriva una differenza di 4 archi `DF_C`. La regola (`ORDER BY timestamp, ID(e)`) è identica nei due strumenti; cambia l'ordine di caricamento (536 gruppi su 1.064 con ordine diverso nei due file).", "§7, confronto diretto dei grafi, codice di `ekg/server/schema.py` e `ocean_lib/query/init_query.py`"),
    ("ProM", "`oc_pm_discovery` costruisce un `AnnotatedModel` completo nel costruttore e produce un OC-DFG: stesso insieme di archi di `discover_ocdfg` di PM4Py in 9 dataset su 10 e stessi `event_couples` in 7 su 10 (differenze di ±1 fra archi fratelli, compatibili con eventi simultanei; `aoe-small-1` differisce di più); ProM non ha un plugin OC-PN.", "§6.4, `tools/scripts/PromExport.java`, `results/prom_model/`"),
    ("ocean-lib", "Il file `benchmark` contiene la riga TOTAL che include i passi: sommare tutte le righe conta due volte.", "`ocean_lib/aggregation/aggregate_ekg.py`"),
    ("Documentazione SOUP", "La documentazione ufficiale non contiene benchmark né confronti con altri tool; l'unico confronto è col SOUP originale, in chiave architetturale. Ammette che equivalenza completa del grafo e velocità rispetto a PromG standalone non sono state misurate (pacchetto `promg_bpic17`).", "`notes/soup-docs-extract.md`"),
]
w(table(["Ambito", "Finding", "Fonte"], F))
w("")
w("**Errori miei emersi durante la valutazione** (per trasparenza): ho letto `ts` come ora di fine; ho lasciato per un tratto due job in parallelo (risultati scartati); ho riportato come \"in corso\" run già finite; ho sommato le voci di ocean-lib contando due volte TOTAL; ho avuto un bug in `summarize.py` per la chiave del RSS di ocean-lib (corretto).")
w("")

# ------------------------------------------------------------------ 10. memoria
w("## 10. Picchi di memoria")
w("")
w("Mediana dei picchi per run (MiB) e, tra parentesi, il massimo. SOUP: container `eval-v2-engine` (Flask + PM4Py) e `eval-v2-database` (Memgraph) per v2.0, `eval-v1-engine` e `soup-database` per v1.0; PM4Py e ProM: RSS del processo (ProM: JVM con heap massimo 16 GB). Memgraph e il motore sono campionati separatamente, la somma dei massimi non è il picco simultaneo.")
w("")
rows = []
for d in OCEL_DS:
    rows.append([d,
                 mem_cell(peak("v2-csv", d, "cold", "eval-v2-engine")), mem_cell(peak("v2-csv", d, "cold", "eval-v2-database")),
                 mem_cell(peak("v2-ocel", d, "cold", "eval-v2-engine")), mem_cell(peak("v2-ocel", d, "cold", "eval-v2-database")),
                 mem_cell(rss("pm4py", d, "cold")), mem_cell(rss("prom", d, "cold"))])
w(table(["Dataset", "v2.0-CSV motore", "v2.0-CSV Memgraph", "v2.0-OCEL motore", "v2.0-OCEL Memgraph", "PM4Py RSS", "ProM RSS"], rows))
w("")
rows = []
for d in ["hospital", "o2c_sv_1k", "o2c_sv_10k", "o2c_sv_100k"]:
    for mode in ("cold", "warm"):
        rows.append([d, mode, mem_cell(peak("v1", d, mode, "eval-v1-engine")), mem_cell(peak("v1", d, mode, "soup-database"))])
w("Nel percorso OCEL Memgraph non è usato per l'import: il valore di ~62 MiB è il container a riposo.")
w("")
w("v1.0 (solo import):")
w("")
w(table(["Dataset", "Modo", "v1.0 motore", "v1.0 Memgraph"], rows))
w("")

# ------------------------------------------------------------------ 11. limiti
w("## 11. Limiti e cosa non è verificato")
w("")
for t in [
    "Una sola macchina, 5 run per serie; la dispersione è riportata come [min–max], non come intervallo di confidenza. I gradini 250k, 350k e 500k di SOUP v2.0 sono una o due run (il 250k è stato ripetuto una volta con esito coerente, §13.8); i limiti di PM4Py e ProM (§13.2) sono una run per gradino, con ripetizione solo di 550k e 600k di ProM a 16G.",
    "Il modello di ProM coincide con l'OC-DFG di PM4Py (stessi archi e conteggi) sui dataset sintetici fino a 1,95 M eventi, ma **non** su `aoe-medium-100` (23.094 contro 24.471 archi), `aoe-small-1`, `p2p` e `order-management`: la differenza è interamente spiegata dalla regola di spareggio degli eventi con lo stesso timestamp (ProM: id evento come stringa; PM4Py: ordine nel file, §13.6); `unique_objects`/`total_objects` sono definiti diversamente e non confrontati; ProM non ha un OC-PN, quindi per OC-PN il confronto è solo PM4Py contro SOUP. Il confronto dei tempi è fra implementazioni diverse (Java contro Python) e, su dataset con molti tipi di evento, i tempi di ProM crescono molto (§13.4).",
    "Il confronto OCEAN usa un solo dataset (`order-management`), un solo gruppo di specifiche e il ponte OCEL→OCED di SOUP (che perde qualifier e relazioni oggetto-oggetto); di SOUP non sono stati registrati i tempi dei singoli passi né di RELATIONSHIPS; la serie warm di SOUP deriva per un effetto di Memgraph (§7.2); il grafo `DF` differisce in 867 archi (0,64 %) per l'ordinamento di eventi con lo stesso timestamp (§7), con effetti su 4 archi `DF_C`; la causa è il diverso ordine di caricamento degli eventi simultanei, a parità di regola di ordinamento (§7).",
    "v1.0 e v2.0 hanno versioni diverse di Memgraph; i dataset CSV perdono informazione rispetto all'OCEL.",
    "Il campionamento della memoria a 1–2 s può mancare picchi brevi: i picchi sono limiti inferiori. Sul gradino 500k il picco reale (~15,5 GiB, dal messaggio d'errore) non è nei dati campionati.",
    "Se l'import v2.0 includa già la costruzione del grafo (e quindi quanto valga `rebuild` rispetto a `import`) non è chiarito.",
    "Non sono stati testati: frontend, filtri/analisi, aggregazione della v1.0; esecuzioni concorrenti; la Wiki di ocean-lib con la valutazione dell'autore non è stata letta.",
    "Non è stato misurato AoE 1000 partite; la soglia di rottura di SOUP v2.0 è fra 1,95 M (250k, completa) e 2,34 M eventi (300k, fallisce) senza altri gradini, e ciascun gradino oltre `o2c_100k` è una sola run cold (il 500k due; il 250k è stato ripetuto con esito coerente, §13.8). Il banco registra le fasi parziali solo dal 300k in poi: la fase del fallimento del 350k non è nota. Per PM4Py e ProM i limiti sono in §13.2 (bisezione a 50k ordini); sono validi per il criterio «solo RAM ≤ 15.856 MiB» e per `-Xmx16G` di ProM.",
]:
    w(f"- {t}")
w("")

# ------------------------------------------------------------------ 12. riproducibilità
w("## 12. Riproducibilità")
w("")
w("- Banco: `.venv-bench/Scripts/python.exe scripts/bench.py --tool <v2|v1|pm4py|prom|ocean> --dataset <nome> --mode cold|warm --runs 5 --final` (senza `--final` è un dry run). Opzioni usate: `--v2-path csv|ocel|oced`, `--prom-xmx 16G`, `--warmup-ds`, `--tag`.")
w("- Serie particolari: `--tool v2 --v2-path oced --tag ocean --dataset order-management` (OCEAN equivalente); `--tool v2 --v2-path csv --tag scale500k --dataset o2c_500k --runs 1` (gradino 500k).")
w("- Script della matrice: `scripts/matrix/run_{v1,v1_100k,v2,op,variants,rest}.sh`. Riepilogo e tabella per run: `scripts/summarize.py` → `results/tables/summary.md`, `results/tables/runs.csv`. Verifica del modello di ProM: `tools/scripts/PromExport.java` + `prom_export.sh` (export) e `scripts/pm4py_ocdfg_dump.py` (PM4Py), confronto con `scripts/prom_vs_pm4py.py`, risultati in `results/prom_model/`. Questo documento: `scripts/make_report.py`, che scrive anche `results/tables/medie.csv` (media, deviazione standard, mediana, min, max e n per ogni serie e fase, più i picchi di memoria per container).")
w("- Dati grezzi: `results/raw/bench_<run_id>.jsonl` (una riga `meta`, poi una riga per run con fasi e picchi). Esclusi dalle tabelle: dry run, warm-up, `aborted*`, `superseded_4gb`.")
w("")

# ------------------------------------------------------------------ 13. sessione 2026-11-30
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
import report_ext  # noqa: E402
report_ext.add(w, runs, fails, fmt, table, ROOT)

# ------------------------------------------------------------------ appendice
w("## Appendice A. OCEAN di SOUP: tempi per singola run (warm)")
w("")
k = ("v2-oced-ocean", "order-management", "warm")
w(table(["Run", "import", "ocean (API)", "TOTAL interno"], [[r["run"], fmt(r["phases"]["import"]), fmt(r["phases"]["ocean"]), fmt(r.get("ocean_internal_total_s"))] for r in runs.get(k, [])]))
w("")
w("Serie warm con pausa di 150 s tra le run:")
w("")
kp = ("v2-oced-ocean-pausa", "order-management", "warm")
w(table(["Run", "import", "ocean (API)", "TOTAL interno"], [[r["run"], fmt(r["phases"]["import"]), fmt(r["phases"]["ocean"]), fmt(r.get("ocean_internal_total_s"))] for r in runs.get(kp, [])]))
w("")
w("## Appendice B. Serie con run fallite")
w("")
rows = [[v, d, m, len(fl), (fl[0].get("error", "")[:160]).replace("|", "/")] for (v, d, m), fl in sorted(fails.items())]
w(table(["Variante", "Dataset", "Modo", "Run fallite", "Errore (inizio)"], rows) if rows else "Nessuna.")
w("")
OUT.write_text("\n".join(L) + "\n", encoding="utf-8")
print("scritto", OUT, len(L), "righe")


# ------------------------------------------------------------------ CSV statistiche complete
import csv as _csv
CSV_OUT = ROOT / "results" / "tables" / "medie.csv"
with CSV_OUT.open("w", newline="", encoding="utf-8") as fh:
    cw = _csv.writer(fh)
    cw.writerow(["variante", "dataset", "modalita", "grandezza", "unita", "n", "media", "dev_std", "mediana", "min", "max"])
    for (var, ds, mode), rs in sorted(runs.items()):
        series = defaultdict(list)
        for r in rs:
            for ph, v in (r.get("phases") or {}).items():
                series[("fase:" + ph, "s")].append(v)
            for c, v in (r.get("peak_mem_mib") or {}).items():
                series[("picco:" + c, "MiB")].append(v)
            x = r.get("peak_rss_mib", r.get("peak_rss_client_mib"))
            if x is not None:
                series[("picco:processo_RSS", "MiB")].append(x)
            if r.get("ocean_internal_total_s") is not None:
                series[("fase:ocean_TOTAL_interno", "s")].append(r["ocean_internal_total_s"])
            ph_ = r.get("phases") or {}
            if var == "ocean" and "step_5" in ph_ and "step_6" in ph_:
                series[("fase:aggregazione_TOTAL_piu_RELATIONSHIPS", "s")].append(ph_["step_5"] + ph_["step_6"])
        for (name, unit), v in sorted(series.items()):
            if var == "ocean" and name == "fase:aggregation_total":
                continue  # valore storico con doppio conteggio: vedi §7.1
            sd = st.stdev(v) if len(v) > 1 else ""
            cw.writerow([var, ds, mode, name, unit, len(v), round(st.mean(v), 4), round(sd, 4) if sd != "" else "", round(st.median(v), 4), round(min(v), 4), round(max(v), 4)])
print("scritto", CSV_OUT)
