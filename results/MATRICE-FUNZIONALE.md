# Matrice funzionale: SOUP Studio v2.0 e gli strumenti di confronto

Data: 2026-11-29. Ogni cella riporta **Sì / Parz. (parziale) / No / n.v. (non verificato) / n.a. (non applicabile)** e la fonte tra parentesi quadre (elenco in fondo). La matrice è costruita da **documentazione e codice**, non da prove d'uso: le uniche funzioni eseguite davvero in questo lavoro sono quelle citate con [M] (misure, vedi `DOCUMENTO-DATI.md`). Dove una funzione non compare nelle fonti l'ho scritto "No" solo se la fonte è esaustiva (elenco di funzioni o di plugin); altrimenti "n.v.".

Strumenti e versioni: **SOUP v2.0** (tag `v2.0`, commit 988ee48, pacchetti del repo `soup-packages/`), **SOUP v1.0** (tag `v1.0`, commit 274c37a), **PM4Py 2.7.17** (libreria Python), **ProM 6.16** con il solo pacchetto **OCELStandard 6.15.11** e le sue dipendenze (altri pacchetti ProM non installati: ciò che non è in quell'installazione è "n.v."), **ocean-lib** (branch `main`, commit 034006b, più recente del tag `v1.1`).

## A. Formati di input

| Formato | SOUP v2.0 | SOUP v1.0 | PM4Py 2.7.17 | ProM 6.16 (OCELStandard) | ocean-lib |
|---|---|---|---|---|---|
| CSV come event log (piatto) | Sì: `csv_ekg`, `oced_importer` [F3] | Sì (unico formato) [F4] | Parz.: `read_ocel_csv` (CSV in formato OCEL) [F5] | Parz.: `import_ocel_from_csv` (CSV in formato OCEL) [F6] | Sì: CSV eventi + CSV per tipo di entità, via YAML [F7] |
| CSV/TSV come tabella (senza grafo) | Sì: `csv_table` (`.csv`, `.tsv`) [F3] | No [F4] | n.a. | n.a. | n.a. |
| OCEL 1.0 (JSON/XML) | No: rifiutato [F3] | No [F4] | Sì: `read_ocel_json`, `read_ocel_xml` [F5] | Sì: `import_ocel_from_json`, `import_ocel_from_xml` [F6] | n.v. (non citato nel README) [F7] |
| OCEL 2.0 JSON | Sì: `ocel.tables`, `ocel.ekg`, ponte OCED (`.json`, `.jsonocel`) [F3] [M] | No [F4] | Sì: `read_ocel2_json` [F5] [M] | Sì: `import_ocel_2_0_from_json` [F6] [M] | n.v. (non citato nel README) [F7] |
| OCEL 2.0 XML / SQLite | No [F3] | No [F4] | Sì: `read_ocel2_xml`, `read_ocel2_sqlite` [F5] | Sì: `import_ocel_2_0_from_xml`, `import_ocel_2_0_from_sqlite` [F6] | n.v. [F7] |
| XES (log classici) | No [F3] | No [F4] | Sì: `read_xes`; `convert_log_to_ocel` [F5] | Parz.: plugin su `XLog` e conversione `XLog → OCEL` nell'elenco CLI [F6] | n.v. [F7] |
| OCED (CSV evento + tabelle oggetto) | Sì: `oced_importer` (Neo4j o Memgraph) [F3] | No [F4] | No (non tra le funzioni `read_*`) [F5] | n.v. | n.v. |
| Grafo già presente in Neo4j | n.v.: Neo4j esterno configurabile, ma i dataset li creano gli importer di SOUP; l'uso di un grafo esterno qualsiasi non è documentato [F1] | No [F4] | n.a. | n.a. | Sì: i dati di eventi/entità sono opzionali "se il dataset è già in Neo4j" [F7] |

Pacchetto SOUP v2.0 `promg_bpic17` (solo BPIC17 normalizzato in CSV, Neo4j ≤ 5.9 con APOC) [F3]: formato specifico, non generale.

## B. Modello dati e backend

| Aspetto | SOUP v2.0 | SOUP v1.0 | PM4Py | ProM | ocean-lib |
|---|---|---|---|---|---|
| Modello dati | EKG su property graph (Memgraph; Neo4j per OCED) e tabelle (OCEL) [F1] [F2] | EKG su Memgraph [F4] | In memoria (pandas/oggetto OCEL), nessun database [F5] | In memoria (oggetto Java `OcelEventLog`) [F6] | EKG su Neo4j [F7] |
| Backend di grafo | Memgraph e Neo4j; Neo4j Enterprise per gli import OCED [F1] [F3] | Solo Memgraph [F4] | Nessuno | Nessuno | Solo Neo4j [F7] |
| Qualifier e relazioni oggetto-oggetto (O2O) | Parz.: conservati in `ocel.tables`; su EKG qualifier sul primo `:CORR` e O2O solo tra entità referenziate; il ponte OCED li perde [F3] | No (CSV) [F4] | Sì: OCEL 2.0 li mantiene (`ocel_o2o_enrichment` ecc.) [F5] | n.v. | n.v. (modello a tipi di entità, non OCEL) [F7] |
| Interrogazione libera in Cypher | Parz.: query predefinite e Graph Explorer in sola lettura, senza query arbitrarie; Memgraph Lab esterno incluso nel compose [F1] [F2] | Parz.: solo tramite Memgraph Lab esterno (porta 3000) [F4] | No | No | n.v. (aggregazioni definite come `AggrStep`, non Cypher libero) [F7] |
| Persistenza del grafo | No: Memgraph senza persistenza, il grafo si ricostruisce dai file all'apertura [F1] [M] | n.v. | n.a. | n.a. | Sì: il grafo resta in Neo4j (volume) [F7] |

## C. Analisi object-centric

| Funzione | SOUP v2.0 | SOUP v1.0 | PM4Py | ProM | ocean-lib |
|---|---|---|---|---|---|
| Scoperta OC-DFG | Sì: `pm4py_ocdfg` (usa PM4Py 2.7.17) [F2] [M] | No (nessuna rotta o funzione) [F4] | Sì: `discover_ocdfg` [F5] [M] | Sì: `oc_pm_discovery`, verificato equivalente a PM4Py su 10 dataset piccoli e medi [F6] [M] | No [F7] |
| Scoperta OC-PN (rete di Petri) | Sì: `pm4py_ocpn` [F2] [M] | No [F4] | Sì: `discover_oc_petri_net` [F5] [M] | No: nessun plugin OC-PN nell'installazione usata [F6] | No [F7] |
| Grafo di oggetti | n.v. | No [F4] | Sì: `discover_objects_graph`, `view_object_graph` [F5] | n.v. | No [F7] |
| Filtri / analisi derivate | Sì: `ekg_analysis` (timestamp, prestazione, attività incluse/escluse, frequenza, varianti) [F2] | Sì: rotte `analyses` (frequenza, prestazione, varianti, timestamp) [F4] | Sì: 15 funzioni `filter_ocel_*` [F5] | Parz.: `filtered_log_export` e filtri su `XLog` nell'elenco CLI [F6] | Parz.: solo la clausola `WHERE` dentro ogni passo di aggregazione [F7] |
| Aggregazione in classi (class graph) | Sì: `ekg_class_graph` [F2] | Sì: rotte `graph/class` [F4] | No (`ocel_flattening` è un'altra operazione) [F5] | No [F6] | Sì, come caso dell'aggregazione OCEAN [F7] |
| Aggregazione OCEAN (ENTITIES / EVENTS, WHERE, attributi) | Sì: `ocean_aggregation` con la `ocean_lib` originale; `MINMAX` non disponibile [F2] [M] | No [F4] | No [F5] | No [F6] | Sì: funzioni `SUM`, `AVG`, `MIN`, `MAX`, `MINMAX`, `MULTISET` [F7] [M] |
| Statistiche e riepiloghi del log | Sì: statistiche EKG, indicatori di processo, riepilogo OCEL [F2] | Parz.: conteggi di nodi e relazioni, attività, timestamp via API [F4] | Sì: `ocel_objects_summary`, `ocel_temporal_summary`, `ocel_objects_interactions_summary` e altre [F5] | Parz.: visualizzazioni HTML di eventi e durate del modello [F6] | No (solo file `verification`) [F7] |
| Conformance checking object-centric | No: nessun riferimento nei pacchetti né nella documentazione [F1] [F2] | No [F4] | No: le funzioni `conformance_*` riguardano log e modelli classici, non OCEL [F5] | n.v.: l'elenco CLI contiene replay e allineamenti solo su `XLog` e reti di Petri classiche [F6] | No [F7] |
| Esplorazione visuale interattiva | Sì: vista a grafo, Graph Explorer, grafo di classi, viewer OC-DFG/OC-PN [F1] [F2] | Sì: interfaccia web con grafo (Dagre-d3) [F4] | Parz.: `view_ocdfg`, `view_ocpn` tramite Graphviz, non interattivi [F5] | Sì: visualizzatore grafico `oc_pm_visualizer` (GUI) [F6] | No (nessuna interfaccia) [F7] |

## D. Esportazione

| Cosa si esporta | SOUP v2.0 | SOUP v1.0 | PM4Py | ProM | ocean-lib |
|---|---|---|---|---|---|
| Il log | CSV, OCEL 2.0 JSON [F2] [F3] | n.v. (il README cita solo l'esportazione del grafo) [F4] | OCEL 1.0 e 2.0: JSON, XML, SQLite, CSV [F5] | OCEL 1.0 e 2.0: JSON, XML, SQLite, CSV [F6] | n.v. |
| Il grafo | Graph JSON [F2] | SVG, JSON [F4] | `convert_ocel_to_networkx` [F5] | n.v. | Resta in Neo4j [F7] |
| I modelli | OC-DFG e OC-PN in JSON, SVG, DOT (PNML dentro il JSON dell'OC-PN) [F3] | n.a. | Immagini (Graphviz) [F5] | Nessun plugin CLI di export del modello: solo `visualize_*` verso HTML e un pannello [F6] | n.a. |
| Configurazioni e report | Configurazione analisi (JSON), report [F2] [F3] | n.v. | n.a. | n.a. | CSV `benchmark` e `verification` [F7] |

## E. Piattaforma e ciclo di vita

| Aspetto | SOUP v2.0 | SOUP v1.0 | PM4Py | ProM | ocean-lib |
|---|---|---|---|---|---|
| Forma | Applicazione web (Angular 21) + REST `/api/v3` [F1] | Applicazione web (Angular 18.2) + REST `/api/v2` [F4] | Libreria Python [F5] | Applicazione desktop con GUI e riga di comando [F6] [M] | Libreria Python (script con file YAML) [F7] |
| Installazione | Docker Compose (nginx + Flask + Memgraph + Lab); Neo4j esterno opzionale [F1] | Docker Compose [F4] | `pip`; Graphviz per le immagini [F5] | JDK 8 usato qui, pacchetti ProM [F6] | `pip install -e .` + Neo4j [F7] |
| Estendibilità a runtime | Sì: pacchetti (importer, operazioni, visualizer, exporter), installabili da ZIP [F1] | No (monolitica, non documentata) [F4] | Parz.: libreria estendibile con codice Python, nessun sistema di plugin | Sì: architettura a pacchetti e plugin [F6] | Parz.: libreria Python [F7] |
| Tracciabilità (parent/child dei risultati) | Sì: workspace con oggetti derivati e provenance [F1] | n.v. | n.v. | n.v. | n.v. |
| Autenticazione e sicurezza | Nessuna autenticazione generale; i pacchetti sono codice fidato senza sandbox [F1] | n.v. | n.a. | n.a. | n.a. (le credenziali Neo4j sono in un file YAML) [F7] |
| Un solo grafo attivo / concorrenza | Un solo log Memgraph attivo; operazioni complete serializzate da un lock di sessione [F3] [F2] | n.v. | n.a. | n.a. | n.v. |
| Licenza | MIT [F2] | MIT [F4] | AGPL 3.0 (metadati del pacchetto) [F5] | n.v. (non verificata) | CC-BY-4.0 dichiarata solo in `.zenodo.json`, nessun file `LICENSE` [F7] |

## F. Scala osservata (misure di questo lavoro, una macchina da 16,6 GB per Docker)

| | SOUP v2.0 | SOUP v1.0 | PM4Py | ProM | ocean-lib |
|---|---|---|---|---|---|
| Massimo misurato con esito positivo | 1.953.220 eventi (`o2c_250k`, 1 run); a 2.342.946 il motore viene ucciso per memoria [M] | 590.098 eventi (`o2c_sv_100k`, solo warm; il cold fallisce per timeout) [M] | 781.276 eventi (`o2c_100k`); limiti non cercati [M] | 781.276 eventi; limiti non cercati [M] | 21.008 eventi (`order-management`) [M] |

La riga F non è una proprietà dello strumento ma il massimo provato: PM4Py, ProM e ocean-lib non sono stati spinti fino alla rottura.

## Lettura sintetica (solo ciò che le celle sostengono)

- **Formati.** SOUP v2.0 legge CSV e OCEL 2.0 JSON; non legge OCEL 1.0, OCEL 2.0 XML/SQLite né XES. PM4Py legge tutti questi formati; ProM legge OCEL 1.0 e 2.0 in JSON, XML e SQLite (per XES l'elenco CLI mostra plugin su log classici e una conversione verso OCEL, non un import XES verificato). Rispetto alla v1.0 la v2.0 aggiunge OCEL 2.0, OCED e BPIC17.
- **Funzioni.** Tra gli strumenti confrontati, per SOUP v2.0 la matrice mostra insieme: import CSV e OCEL 2.0, EKG su due backend, filtri, aggregazione OCEAN e in classi, OC-DFG, OC-PN, esplorazione visuale, esportazioni e pacchetti estendibili a runtime. Per le singole funzioni di analisi ci sono però strumenti più ricchi: PM4Py offre più filtri OCEL, più formati e statistiche; ProM ha un visualizzatore e una GUI propri; ocean-lib è l'implementazione originale di OCEAN.
- **Cosa SOUP v2.0 non ha**: conformance checking object-centric, query Cypher libere, persistenza del grafo (Memgraph senza persistenza), autenticazione generale, lettura di OCEL 1.0/XML/SQLite e XES.
- **Dove la v2.0 rispetto alla v1.0 cambia in modo netto**: nuovi formati e backend, OC-DFG e OC-PN, OCEAN, pacchetti estendibili. Per `filtri` e `aggregazione in classi` la v1.0 offre già funzioni analoghe (non è stata verificata l'equivalenza).

## Cosa non è verificato

- Nessuna cella è stata verificata eseguendo la funzione, salvo quelle marcate [M]. Le altre derivano da documentazione e codice e possono non riflettere il comportamento reale.
- ProM: è installato solo OCELStandard (con 41 pacchetti di dipendenza); altri pacchetti ProM per l'object-centric non sono stati valutati. L'interfaccia grafica di ProM non è stata usata (le misure sono da riga di comando).
- Per SOUP v1.0 la documentazione (README e wiki) è scarna: le funzioni sono dedotte dalle rotte API (`soup-server`); il frontend non è stato testato.
- Per ocean-lib non ho letto la Wiki con la valutazione dell'autore.
- Non è stata valutata l'usabilità, né la manutenibilità (test, lint, metriche) oltre a quanto già nelle note.

## Fonti

- **[F1]** Documentazione ufficiale di SOUP Studio v2.0, https://soup-ocpm.github.io/ (copia del testo estratto: `soup-eval/notes/soup-docs-extract.md`).
- **[F2]** Codice e README dei pacchetti: `soup-plugin-based/soup-packages/<pacchetto>/README.md` e `server/*.py` (es. `ekg_analysis`, `ekg_class_graph`, `ekg_views`, `graph_explorer`, `ocean_aggregation`, `ocel`, `pm4py_ocdfg`, `pm4py_ocpn`, `oced_importer`), repository https://github.com/soup-ocpm/soup (branch `plugin-based`) e https://github.com/soup-ocpm/soup-packages.
- **[F3]** `soup-eval/notes/formati-input-soup-v2.md` (analisi statica dei formati letti); le estensioni dichiarate dagli importer sono state ricontrollate nel codice (`csv_table`: `.csv`, `.tsv`; `csv_ekg`, `oced_importer`, `promg_bpic17`: `.csv`; `ocel2_oced_bridge`: `.json`, `.jsonocel`).
- **[F4]** SOUP v1.0: `soup-eval/versions/soup-v1.0/README.md` e le rotte API in `soup-server` (`/api/v2/...`), https://github.com/soup-ocpm/soup (branch `master`, tag `v1.0`).
- **[F5]** PM4Py 2.7.17: elenco delle funzioni del pacchetto installato (`dir(pm4py)`: 18 funzioni di lettura/scrittura OCEL, 15 filtri `filter_ocel_*`, `discover_ocdfg`, `discover_oc_petri_net`, `discover_objects_graph`, riepiloghi `ocel_*`, `view_*`) e metadati di licenza del pacchetto.
- **[F6]** ProM 6.16: elenco dei plugin della CLI (`soup-eval/tools/scripts/cli-list.log`, 435 righe), pacchetti installati in `soup-eval/tools/prom/packages`, verifica del modello in `DOCUMENTO-DATI.md` §6.4.
- **[F7]** ocean-lib: `soup-eval/versions/ocean-lib/README.md`, `ocean_lib/aggregation/grammar.py` (funzioni di aggregazione), `.zenodo.json`; note in `soup-eval/notes/ocean-lib.md`. Repository https://github.com/SaraPettinari/ocean-lib.
- **[M]** Misure e verifiche di questo lavoro: `soup-eval/results/DOCUMENTO-DATI.md`.
