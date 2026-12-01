# SOUP Studio v2.0 — documento dati della valutazione sperimentale

Generato da `soup-eval/scripts/make_report.py` a partire da `soup-eval/results/raw/bench_*.jsonl` (misure del 2026-11-28/29; ultimo aggiornamento 2026-11-30: aggiunta la §13 con la prova di rottura di PM4Py e ProM e la verifica delle ipotesi, dai file `results/hyp/`). Ogni numero delle tabelle è calcolato da quei file (una riga JSON per run). Nelle celle: **mediana [min–max] (n = numero di run valide)**, in secondi salvo diversa indicazione. Dove un numero non è una misura ma una deduzione o una stima è scritto esplicitamente. Questo documento raccoglie i dati e le spiegazioni; non è il capitolo di tesi.

## 1. Cosa è stato misurato e perché

Obiettivo: valutare funzionamento e prestazioni di SOUP Studio v2.0 (branch `plugin-based`, tag `v2.0`, commit 988ee48) confrontandolo con:

- **SOUP v1.0** (tag `v1.0`, commit 274c37a, monolitico, solo CSV, Memgraph): confronto sull'*import* CSV → EKG.
- **PM4Py 2.7.17** e **ProM 6.16** (CLI, senza GUI): confronto solo sulla *discovery* object-centric.
- **ocean-lib** (branch `main`, commit 034006b, successivo di un commit al tag `v1.1` (2978b05), quindi più recente) come applicazione standalone su Neo4j 5.26 Community, contro il pacchetto `ocean_aggregation` di SOUP v2.0 (Memgraph): confronto sull'*aggregazione OCEAN*.

Backend di SOUP: solo Memgraph (v2.0: 3.13.2; v1.0: immagine memgraph-platform 2.14.1, mentre il README della v1.0 riporta un badge Memgraph 3.3.0 e il suo compose non fissa la versione). Neo4j Enterprise e strumenti commerciali sono fuori ambito.

Il confronto funzionale (formati, analisi, piattaforma) è in `results/MATRICE-FUNZIONALE.md`; questo documento riguarda i dati di prestazione.

## 2. Condizioni di misura (da dichiarare sempre)

- **Macchina**: Intel i9-13900HX, 31,7 GB RAM, Windows 11, Docker Desktop con VM WSL2 da **16,6 GB di RAM**, 4 GB di swap, 32 CPU. PC alimentato a corrente, profilo del produttore su Performance, piano energetico Windows "Prestazioni eccellenti", sospensione disattivata, altri container fermi, applicazioni utente pesanti chiuse. Le misure fatte a batteria/modalità Office sono state scartate (`results/raw/aborted_battery/`).
- **Nessun limite di memoria sui container** (scelta di progetto): il tetto effettivo è la VM Docker. Memgraph dichiara come proprio limite 15,49 GiB, cioè la memoria vista dalla VM. I picchi sono registrati senza distinguere tetti. Due serie v2.0 che in una prima passata toccarono un tetto di 4 GB (`o2c_sv_100k`, `o2c_100k`, csv) sono state **ripetute senza limite**; i vecchi file sono in `results/raw/superseded_4gb/` e non entrano in nessuna tabella.
- **Protocollo**: 5 run per serie. **Cold** = stack riavviato prima di *ogni* run (per gli strumenti Docker; PM4Py e ProM partono sempre da un processo nuovo, per cui per loro non esiste una serie warm: il banco la prevede solo per gli strumenti con uno stack persistente, cioè v1.0, v2.0 e ocean-lib; la cache dei file del sistema operativo non è stata isolata). **Warm** = un solo riavvio, 1 run di riscaldamento scartata, poi 5 run sullo stesso stack. Una sola misura alla volta. Il campo `ts` di una run è l'ora di *inizio*.
- **Tempi**: `perf_counter` del banco (`scripts/bench.py`) per le chiamate API; per ProM i tempi stampati dai plugin più il tempo totale dello script. **Memoria**: picco per run campionato con `docker stats` (circa 1–2 s: può mancare picchi più brevi) per i container, `psutil` (0,2 s) per i processi PM4Py/ProM.
- **Il codice dei tool non è stato modificato**; gli script del banco stanno in `soup-eval/scripts/`.

## 3. Dataset

Pubblici (CC-BY-4.0, convertiti in OCEL 2.0 JSON e in CSV piatto) e sintetici (generatore deterministico `scripts/gen_ocel.py`, seed 42, order-to-cash con 5 tipi di oggetto e 6 attività). I CSV piatti perdono qualifier, relazioni oggetto-oggetto e attributi, quindi v1.0 e il percorso `csv_ekg` ricevono meno informazione dei percorsi OCEL.

| Dataset | Eventi | Origine |
|---|---|---|
| o2c_sv_1k | 5.895 | sintetico a valore singolo |
| o2c_sv_10k | 59.019 | sintetico a valore singolo |
| o2c_sv_100k | 590.098 | sintetico a valore singolo |
| o2c_1k | 7.903 | sintetico |
| o2c_10k | 78.052 | sintetico |
| o2c_100k | 781.276 | sintetico |
| aoe-small-1 | 823 | pubblico (Zenodo 11506366) |
| p2p | 8.300 | pubblico (Zenodo 13879980) |
| hospital | 14.642 | pubblico (Zenodo 13879980) |
| hiring | 18.119 | pubblico (Zenodo 13879980) |
| order-management | 21.008 | pubblico (Zenodo 8337464) |
| o2c | 28.278 | pubblico (Zenodo 13879980) |
| aoe-medium-100 | 188.833 | pubblico (Zenodo 11506366) |
| o2c_250k | 1.953.220 | sintetico (scala 250k) |
| o2c_300k | 2.342.946 | sintetico (scala 300k) |
| o2c_350k | 2.736.052 | sintetico (scala 350k) |
| o2c_500k | 3.909.255 | sintetico (scala 500k) |

`order_process` (esempio incluso in SOUP) è stato misurato solo come CSV; la v1.0 lo importa con 22 entità contro le 16 della v2.0 perché non separa le celle multi-valore, quindi non è usato per confronti di prestazioni fra versioni.

## 4. SOUP v1.0 contro v2.0: import CSV → grafo

**Cosa si misura.** v1.0: `POST /api/v2/graph` (CSV → EKG su Memgraph). v2.0 (percorso `csv_ekg`): `import` = `POST /api/v3/imports`; `rebuild` = `ekg.load` con `force` (ricostruisce il grafo dai file). Se l'import v2.0 includa già tutta la costruzione del grafo non è chiarito: per questo `rebuild` è riportato a parte e **non** va sommato a `import` senza ulteriori verifiche. Il confronto è valido solo dove i grafi sono equivalenti (verificato con `check_graph.py`: `hospital`, `o2c_sv_1k`, `o2c_sv_10k`, `o2c_sv_100k`; 0 % di celle multi-valore).

| Dataset | v1.0 import cold | v1.0 import warm | v2.0 import cold | v2.0 import warm | v2.0 rebuild cold |
|---|---|---|---|---|---|
| hospital | 6,24 [6,11–6,27] (n=5) | 1,01 [0,96–1,05] (n=5) | 0,49 [0,46–0,50] (n=5) | 0,47 [0,46–0,54] (n=5) | 0,34 [0,32–0,36] (n=5) |
| o2c_sv_1k | 4,03 [4,02–4,08] (n=5) | 0,70 [0,66–0,76] (n=5) | 0,20 [0,19–0,21] (n=5) | 0,18 [0,17–0,21] (n=5) | 0,13 [0,12–0,14] (n=5) |
| o2c_sv_10k | 365,9 [365,5–370,4] (n=5) | 2,96 [2,85–3,08] (n=5) | 1,60 [1,59–1,64] (n=5) | 1,70 [1,65–2,12] (n=5) | 1,26 [1,25–1,27] (n=5) |
| o2c_sv_100k | **fallita** (timeout Memgraph 600 s) | 30,00 [27,23–33,63] (n=5) | 17,46 [17,40–17,66] (n=5) | 18,41 [17,61–19,41] (n=5) | 16,01 [15,72–16,14] (n=5) |

**Perché la v1.0 in cold cresce quasi quadraticamente.** La v1.0 crea le entità con `MERGE (e:Entity {Value, Type})` e solo *dopo* crea l'indice `:Entity(Value)`. In cold lo stack riparte da zero (senza persistenza) e il `MERGE` confronta ogni riga con le entità già create. Con l'indice presente (warm) gli stessi import durano una frazione. Su `o2c_sv_100k` in cold il `MERGE` supera il timeout di 600 s per transazione di Memgraph (default) e l'API risponde 400: **1 run, fallita**; la stessa cosa era successa in una prova manuale e in un tentativo precedente. Una run senza timeout **non è stata eseguita**: una stima per legge di potenza dai punti 1k e 10k (calcolo, non misura) dà circa 9–10 ore per una run (`notes/v1-100k-cold-stima.md`). La v1.0 warm su 100k richiede un warm-up su `o2c_sv_1k` per creare l'indice (`--warmup-ds`), perché il warm-up sullo stesso dataset in DB nuovo andrebbe in timeout.

**Limiti della misura.** Memgraph differisce fra le versioni (2.14.1 contro 3.13.2); la v1.0 richiede il container Memgraph chiamato esattamente `soup-database` (rinominato temporaneamente quello dell'utente, poi ripristinato); il banco passa alla v1.0 tutte le colonne entità anche come `valuesColumn` (workaround, vedi §9); la v1.0 non ha un equivalente di `rebuild`.

## 5. SOUP v2.0: tutte le fasi su tutti i dataset

`ocdfg` = `pm4py_ocdfg.discover`, `ocpn` = `pm4py_ocpn.discover`, entrambe su tutti i tipi di oggetto del dataset; leggono l'EKG in memoria con pandas, sotto lock di sessione. Nel percorso OCEL `import` memorizza tabelle su file (nessun grafo Memgraph, nessun `rebuild`).

### 5.1 percorso CSV (`csv_ekg` → EKG su Memgraph), cold

| Dataset | import | rebuild | ocdfg | ocpn |
|---|---|---|---|---|
| o2c_sv_1k | 0,20 [0,19–0,21] (n=5) | 0,13 [0,12–0,14] (n=5) | 1,03 [1,01–1,06] (n=5) | 0,68 [0,66–0,69] (n=5) |
| o2c_sv_10k | 1,60 [1,59–1,64] (n=5) | 1,26 [1,25–1,27] (n=5) | 11,09 [11,02–11,13] (n=5) | 6,79 [6,76–6,84] (n=5) |
| o2c_sv_100k | 17,46 [17,40–17,66] (n=5) | 16,01 [15,72–16,14] (n=5) | 142,7 [142,0–143,6] (n=5) | 74,87 [74,14–77,79] (n=5) |
| o2c_1k | 0,28 [0,26–0,29] (n=5) | 0,19 [0,17–0,21] (n=5) | 1,52 [1,49–1,54] (n=5) | 1,03 [1,02–1,08] (n=5) |
| o2c_10k | 2,34 [2,31–2,37] (n=5) | 1,93 [1,90–1,95] (n=5) | 17,50 [17,34–17,55] (n=5) | 10,10 [10,00–10,23] (n=5) |
| o2c_100k | 24,86 [24,82–25,01] (n=5) | 22,72 [22,59–22,92] (n=5) | 213,3 [208,5–214,3] (n=5) | 108,9 [108,1–114,9] (n=5) |
| aoe-small-1 | 0,12 [0,12–0,15] (n=5) | 0,057 [0,051–0,075] (n=5) | 0,35 [0,34–0,35] (n=5) | 0,37 [0,37–0,39] (n=5) |
| p2p | 0,28 [0,26–0,31] (n=5) | 0,17 [0,17–0,19] (n=5) | 1,31 [1,30–1,32] (n=5) | 0,84 [0,84–0,87] (n=5) |
| hospital | 0,49 [0,46–0,50] (n=5) | 0,34 [0,32–0,36] (n=5) | 2,12 [2,10–2,15] (n=5) | 1,36 [1,34–1,40] (n=5) |
| hiring | 0,50 [0,48–0,52] (n=5) | 0,36 [0,35–0,36] (n=5) | 2,63 [2,61–2,65] (n=5) | 1,70 [1,67–1,72] (n=5) |
| order-management | 1,14 [1,13–1,14] (n=5) | 0,95 [0,94–0,98] (n=5) | 9,27 [9,24–9,37] (n=5) | 6,77 [6,71–6,83] (n=5) |
| o2c | 0,94 [0,91–0,96] (n=5) | 0,68 [0,65–0,73] (n=5) | 4,32 [4,27–4,34] (n=5) | 2,71 [2,66–2,75] (n=5) |
| aoe-medium-100 | 14,26 [13,96–14,65] (n=5) | 12,24 [12,22–12,75] (n=5) | 63,16 [62,40–63,52] (n=5) | 41,50 [41,35–41,83] (n=5) |
| order_process | 0,061 [0,053–0,071] (n=5) | 0,025 [0,012–0,037] (n=5) | 0,045 [0,043–0,067] (n=5) | 0,060 [0,055–0,079] (n=5) |

### 5.1b percorso CSV (`csv_ekg` → EKG su Memgraph), warm

| Dataset | import | rebuild | ocdfg | ocpn |
|---|---|---|---|---|
| o2c_sv_1k | 0,18 [0,17–0,21] (n=5) | 0,15 [0,13–0,17] (n=5) | 1,01 [1,00–1,04] (n=5) | 0,68 [0,66–0,71] (n=5) |
| o2c_sv_10k | 1,70 [1,65–2,12] (n=5) | 1,40 [1,36–1,50] (n=5) | 11,50 [11,21–12,01] (n=5) | 6,75 [6,55–6,84] (n=5) |
| o2c_sv_100k | 18,41 [17,61–19,41] (n=5) | 16,23 [15,77–16,72] (n=5) | 139,9 [137,1–143,7] (n=5) | 75,74 [75,66–76,81] (n=5) |
| o2c_1k | 0,27 [0,24–0,28] (n=5) | 0,22 [0,19–0,26] (n=5) | 1,54 [1,51–1,55] (n=5) | 1,04 [1,01–1,05] (n=5) |
| o2c_10k | 2,37 [2,28–2,47] (n=5) | 1,99 [1,94–2,07] (n=5) | 17,40 [17,27–17,89] (n=5) | 10,16 [10,03–10,34] (n=5) |
| o2c_100k | 27,09 [26,05–27,68] (n=5) | 24,01 [23,34–24,59] (n=5) | 209,2 [207,8–212,2] (n=5) | 112,8 [109,1–115,5] (n=5) |
| aoe-small-1 | 0,074 [0,072–0,086] (n=5) | 0,058 [0,057–0,061] (n=5) | 0,35 [0,33–0,36] (n=5) | 0,34 [0,32–0,38] (n=5) |
| p2p | 0,28 [0,25–0,28] (n=5) | 0,21 [0,18–0,24] (n=5) | 1,28 [1,27–1,32] (n=5) | 0,87 [0,83–0,89] (n=5) |
| hospital | 0,47 [0,46–0,54] (n=5) | 0,35 [0,33–0,41] (n=5) | 2,12 [2,11–2,20] (n=5) | 1,38 [1,35–1,43] (n=5) |
| hiring | 0,50 [0,47–0,52] (n=5) | 0,38 [0,35–0,42] (n=5) | 2,68 [2,60–2,75] (n=5) | 1,70 [1,69–1,76] (n=5) |
| order-management | 1,10 [1,09–1,13] (n=5) | 1,00 [0,99–1,02] (n=5) | 9,25 [9,16–9,34] (n=5) | 6,77 [6,61–6,90] (n=5) |
| o2c | 0,93 [0,92–0,98] (n=5) | 0,76 [0,69–0,79] (n=5) | 4,32 [4,28–4,37] (n=5) | 2,68 [2,68–2,73] (n=5) |
| aoe-medium-100 | 14,46 [13,86–14,64] (n=5) | 12,59 [12,13–12,90] (n=5) | 63,13 [61,94–63,72] (n=5) | 40,92 [39,90–41,37] (n=5) |
| order_process | 0,022 [0,018–0,043] (n=5) | 0,033 [0,014–0,043] (n=5) | 0,041 [0,040–0,062] (n=5) | 0,073 [0,052–0,079] (n=5) |

### 5.2 percorso OCEL 2.0 (`ocel.tables`, senza Memgraph per l'import), cold

| Dataset | import | ocdfg | ocpn |
|---|---|---|---|
| o2c_sv_1k | 0,13 [0,095–0,14] (n=5) | 0,67 [0,65–0,73] (n=5) | 0,40 [0,37–0,42] (n=5) |
| o2c_sv_10k | 1,14 [1,12–1,18] (n=5) | 8,19 [8,17–8,22] (n=5) | 3,90 [3,84–4,01] (n=5) |
| o2c_sv_100k | 11,90 [11,57–12,03] (n=5) | 109,1 [106,1–110,5] (n=5) | 49,66 [49,54–50,56] (n=5) |
| o2c_1k | 0,18 [0,16–0,19] (n=5) | 1,00 [0,98–1,01] (n=5) | 0,53 [0,51–0,55] (n=5) |
| o2c_10k | 1,61 [1,59–1,70] (n=5) | 12,19 [12,06–12,32] (n=5) | 5,77 [5,70–5,80] (n=5) |
| o2c_100k | 17,68 [17,59–17,91] (n=5) | 164,1 [162,0–164,2] (n=5) | 72,87 [72,46–73,46] (n=5) |
| aoe-small-1 | 0,057 [0,031–0,067] (n=5) | 0,24 [0,23–0,25] (n=5) | 0,28 [0,27–0,28] (n=5) |
| p2p | 0,24 [0,23–0,25] (n=5) | 1,01 [1,00–1,01] (n=5) | 0,59 [0,57–0,60] (n=5) |
| hospital | 0,24 [0,23–0,25] (n=5) | 1,57 [1,54–1,60] (n=5) | 0,74 [0,73–0,76] (n=5) |
| hiring | 0,32 [0,30–0,32] (n=5) | 1,96 [1,94–2,00] (n=5) | 1,01 [0,97–1,03] (n=5) |
| order-management | 0,96 [0,91–1,04] (n=5) | 5,78 [5,76–5,88] (n=5) | 3,12 [3,10–3,20] (n=5) |
| o2c | 0,58 [0,57–0,61] (n=5) | 3,31 [3,27–3,38] (n=5) | 1,69 [1,67–1,74] (n=5) |
| aoe-medium-100 | 7,37 [6,99–7,46] (n=5) | 45,16 [44,73–45,57] (n=5) | 28,64 [28,38–28,75] (n=5) |

### 5.2b percorso OCEL 2.0 (`ocel.tables`, senza Memgraph per l'import), warm

| Dataset | import | ocdfg | ocpn |
|---|---|---|---|
| o2c_sv_1k | 0,13 [0,12–0,16] (n=5) | 0,71 [0,66–0,73] (n=5) | 0,37 [0,35–0,40] (n=5) |
| o2c_sv_10k | 1,18 [1,15–1,19] (n=5) | 8,18 [8,05–8,21] (n=5) | 3,85 [3,83–3,94] (n=5) |
| o2c_sv_100k | 12,21 [12,17–12,85] (n=5) | 109,0 [108,3–110,9] (n=5) | 49,72 [49,35–50,47] (n=5) |
| o2c_1k | 0,20 [0,19–0,26] (n=5) | 0,96 [0,94–0,99] (n=5) | 0,55 [0,53–0,56] (n=5) |
| o2c_10k | 1,63 [1,61–1,76] (n=5) | 12,21 [12,20–12,35] (n=5) | 5,78 [5,73–5,83] (n=5) |
| o2c_100k | 18,32 [17,95–18,53] (n=5) | 163,6 [160,1–165,4] (n=5) | 72,78 [71,27–72,84] (n=5) |
| aoe-small-1 | 0,044 [0,030–0,066] (n=5) | 0,25 [0,23–0,25] (n=5) | 0,26 [0,26–0,28] (n=5) |
| p2p | 0,28 [0,24–0,34] (n=5) | 1,00 [0,96–1,02] (n=5) | 0,58 [0,55–0,59] (n=5) |
| hospital | 0,27 [0,26–0,27] (n=5) | 1,53 [1,51–1,55] (n=5) | 0,77 [0,75–0,77] (n=5) |
| hiring | 0,34 [0,34–0,35] (n=5) | 1,95 [1,93–1,97] (n=5) | 1,02 [1,00–1,03] (n=5) |
| order-management | 1,01 [1,00–1,05] (n=5) | 5,84 [5,81–5,89] (n=5) | 3,08 [3,03–3,18] (n=5) |
| o2c | 0,60 [0,55–0,66] (n=5) | 3,30 [3,21–3,34] (n=5) | 1,72 [1,64–1,72] (n=5) |
| aoe-medium-100 | 8,03 [7,70–8,18] (n=5) | 46,74 [45,40–47,36] (n=5) | 28,87 [28,15–29,69] (n=5) |

## 6. Discovery object-centric: v2.0 contro PM4Py e ProM (cold)

**Cosa si confronta e cosa no.** PM4Py: `read` = lettura OCEL 2.0 JSON, `ocdfg` = `discover_ocdfg`, `ocpn` = `discover_oc_petri_net` (processo Python nuovo per ogni run, lettura inclusa nel processo ma cronometrata a parte). SOUP v2.0 usa **PM4Py 2.7.17 dentro il motore**, quindi le colonne `ocdfg`/`ocpn` misurano la stessa libreria con un contorno diverso (lettura dell'EKG da Memgraph o dalle tabelle, API HTTP, lock). **ProM** (eseguito da riga di comando, senza GUI: script di due righe `import_ocel_2_0_from_json` + `oc_pm_discovery` lanciato da `tools/scripts/prom_run.sh`, JVM con `-Xmx16G`): `import_ocel` e `oc_pm_discovery` sono i tempi dei plugin. `oc_pm_discovery` restituisce un `AnnotatedModel`; il plugin esegue solo `new AnnotatedModel(log)` e il costruttore calcola tutto (attività, archi per tipo di oggetto, misure, attività iniziali e finali), quindi il tempo misurato è un calcolo completo. Il modello è stato **esportato e confrontato con l'OC-DFG di PM4Py** (§6.4): è un OC-DFG, quindi la colonna ProM è confrontabile con `ocdfg` (con le riserve di §6.4); **ProM non ha un plugin OC-PN**, quindi per OC-PN il confronto è solo fra PM4Py e SOUP.

### 6.1 OC-DFG (v2.0, PM4Py, ProM)

| Dataset | v2.0-OCEL ocdfg | v2.0-CSV ocdfg | PM4Py ocdfg | ProM oc_pm_discovery (OC-DFG) |
|---|---|---|---|---|
| o2c_sv_1k | 0,67 [0,65–0,73] (n=5) | 1,03 [1,01–1,06] (n=5) | 0,71 [0,66–0,82] (n=5) | 0,19 [0,13–0,22] (n=5) |
| o2c_sv_10k | 8,19 [8,17–8,22] (n=5) | 11,09 [11,02–11,13] (n=5) | 8,43 [8,28–8,47] (n=5) | 1,65 [1,55–1,77] (n=5) |
| o2c_sv_100k | 109,1 [106,1–110,5] (n=5) | 142,7 [142,0–143,6] (n=5) | 99,28 [98,61–100,9] (n=5) | 19,93 [19,09–20,19] (n=5) |
| o2c_1k | 1,00 [0,98–1,01] (n=5) | 1,52 [1,49–1,54] (n=5) | 1,11 [1,10–1,15] (n=5) | 0,19 [0,18–0,21] (n=5) |
| o2c_10k | 12,19 [12,06–12,32] (n=5) | 17,50 [17,34–17,55] (n=5) | 11,42 [11,39–11,77] (n=5) | 2,47 [2,04–2,60] (n=5) |
| o2c_100k | 164,1 [162,0–164,2] (n=5) | 213,3 [208,5–214,3] (n=5) | 141,1 [135,0–141,6] (n=5) | 28,59 [25,21–29,02] (n=5) |
| aoe-small-1 | 0,24 [0,23–0,25] (n=5) | 0,35 [0,34–0,35] (n=5) | 0,23 [0,12–0,25] (n=5) | 0,12 [0,11–0,13] (n=5) |
| p2p | 1,01 [1,00–1,01] (n=5) | 1,31 [1,30–1,32] (n=5) | 1,08 [1,05–1,12] (n=5) | 0,23 [0,18–0,28] (n=5) |
| hospital | 1,57 [1,54–1,60] (n=5) | 2,12 [2,10–2,15] (n=5) | 1,85 [1,80–1,87] (n=5) | 0,32 [0,23–0,41] (n=5) |
| hiring | 1,96 [1,94–2,00] (n=5) | 2,63 [2,61–2,65] (n=5) | 2,25 [2,13–2,30] (n=5) | 0,50 [0,47–0,60] (n=5) |
| order-management | 5,78 [5,76–5,88] (n=5) | 9,27 [9,24–9,37] (n=5) | 3,85 [3,83–3,92] (n=5) | 1,29 [1,26–1,34] (n=5) |
| o2c | 3,31 [3,27–3,38] (n=5) | 4,32 [4,27–4,34] (n=5) | 3,60 [3,59–3,63] (n=5) | 0,74 [0,69–0,93] (n=5) |
| aoe-medium-100 | 45,16 [44,73–45,57] (n=5) | 63,16 [62,40–63,52] (n=5) | 33,63 [33,42–33,79] (n=5) | 300,2 [295,1–319,3] (n=5) |

### 6.2 OC-PN

| Dataset | v2.0-OCEL ocpn | v2.0-CSV ocpn | PM4Py ocpn |
|---|---|---|---|
| o2c_sv_1k | 0,40 [0,37–0,42] (n=5) | 0,68 [0,66–0,69] (n=5) | 0,43 [0,43–0,46] (n=5) |
| o2c_sv_10k | 3,90 [3,84–4,01] (n=5) | 6,79 [6,76–6,84] (n=5) | 4,18 [3,99–4,22] (n=5) |
| o2c_sv_100k | 49,66 [49,54–50,56] (n=5) | 74,87 [74,14–77,79] (n=5) | 60,17 [59,81–60,45] (n=5) |
| o2c_1k | 0,53 [0,51–0,55] (n=5) | 1,03 [1,02–1,08] (n=5) | 0,52 [0,51–0,59] (n=5) |
| o2c_10k | 5,77 [5,70–5,80] (n=5) | 10,10 [10,00–10,23] (n=5) | 6,12 [6,06–6,14] (n=5) |
| o2c_100k | 72,87 [72,46–73,46] (n=5) | 108,9 [108,1–114,9] (n=5) | 88,43 [87,33–94,97] (n=5) |
| aoe-small-1 | 0,28 [0,27–0,28] (n=5) | 0,37 [0,37–0,39] (n=5) | 0,42 [0,41–0,43] (n=5) |
| p2p | 0,59 [0,57–0,60] (n=5) | 0,84 [0,84–0,87] (n=5) | 0,58 [0,58–0,59] (n=5) |
| hospital | 0,74 [0,73–0,76] (n=5) | 1,36 [1,34–1,40] (n=5) | 0,83 [0,83–0,87] (n=5) |
| hiring | 1,01 [0,97–1,03] (n=5) | 1,70 [1,67–1,72] (n=5) | 1,10 [1,09–1,11] (n=5) |
| order-management | 3,12 [3,10–3,20] (n=5) | 6,77 [6,71–6,83] (n=5) | 3,22 [3,18–3,35] (n=5) |
| o2c | 1,69 [1,67–1,74] (n=5) | 2,71 [2,66–2,75] (n=5) | 1,73 [1,70–1,73] (n=5) |
| aoe-medium-100 | 28,64 [28,38–28,75] (n=5) | 41,50 [41,35–41,83] (n=5) | 33,60 [33,09–34,08] (n=5) |

### 6.3 Caricamento del log

| Dataset | v2.0-OCEL import | v2.0-CSV import | v2.0-CSV rebuild | PM4Py read | ProM import_ocel | ProM wall_total |
|---|---|---|---|---|---|---|
| o2c_sv_1k | 0,13 [0,095–0,14] (n=5) | 0,20 [0,19–0,21] (n=5) | 0,13 [0,12–0,14] (n=5) | 0,11 [0,100–0,21] (n=5) | 0,44 [0,38–0,46] (n=5) | 7,53 [7,12–7,78] (n=5) |
| o2c_sv_10k | 1,14 [1,12–1,18] (n=5) | 1,60 [1,59–1,64] (n=5) | 1,26 [1,25–1,27] (n=5) | 1,92 [1,73–2,02] (n=5) | 0,85 [0,71–0,91] (n=5) | 10,04 [9,40–10,24] (n=5) |
| o2c_sv_100k | 11,90 [11,57–12,03] (n=5) | 17,46 [17,40–17,66] (n=5) | 16,01 [15,72–16,14] (n=5) | 26,13 [25,31–26,51] (n=5) | 8,18 [7,73–9,97] (n=5) | 35,17 [34,83–36,82] (n=5) |
| o2c_1k | 0,18 [0,16–0,19] (n=5) | 0,28 [0,26–0,29] (n=5) | 0,19 [0,17–0,21] (n=5) | 0,14 [0,13–0,14] (n=5) | 0,45 [0,39–0,47] (n=5) | 7,73 [7,52–7,93] (n=5) |
| o2c_10k | 1,61 [1,59–1,70] (n=5) | 2,34 [2,31–2,37] (n=5) | 1,93 [1,90–1,95] (n=5) | 3,14 [2,70–3,18] (n=5) | 1,24 [1,04–1,33] (n=5) | 11,12 [10,72–11,93] (n=5) |
| o2c_100k | 17,68 [17,59–17,91] (n=5) | 24,86 [24,82–25,01] (n=5) | 22,72 [22,59–22,92] (n=5) | 37,73 [36,11–38,04] (n=5) | 12,33 [10,90–13,91] (n=5) | 48,52 [44,99–49,02] (n=5) |
| aoe-small-1 | 0,057 [0,031–0,067] (n=5) | 0,12 [0,12–0,15] (n=5) | 0,057 [0,051–0,075] (n=5) | 0,021 [0,021–0,026] (n=5) | 0,38 [0,28–0,40] (n=5) | 7,29 [6,89–7,72] (n=5) |
| p2p | 0,24 [0,23–0,25] (n=5) | 0,28 [0,26–0,31] (n=5) | 0,17 [0,17–0,19] (n=5) | 0,33 [0,15–0,39] (n=5) | 0,54 [0,49–0,60] (n=5) | 7,74 [7,72–7,99] (n=5) |
| hospital | 0,24 [0,23–0,25] (n=5) | 0,49 [0,46–0,50] (n=5) | 0,34 [0,32–0,36] (n=5) | 0,28 [0,18–0,39] (n=5) | 0,50 [0,39–0,55] (n=5) | 7,95 [7,75–8,19] (n=5) |
| hiring | 0,32 [0,30–0,32] (n=5) | 0,50 [0,48–0,52] (n=5) | 0,36 [0,35–0,36] (n=5) | 0,42 [0,26–0,47] (n=5) | 0,51 [0,46–0,59] (n=5) | 8,57 [8,40–8,59] (n=5) |
| order-management | 0,96 [0,91–1,04] (n=5) | 1,14 [1,13–1,14] (n=5) | 0,95 [0,94–0,98] (n=5) | 1,47 [1,08–1,53] (n=5) | 0,90 [0,80–0,96] (n=5) | 9,68 [9,41–10,08] (n=5) |
| o2c | 0,58 [0,57–0,61] (n=5) | 0,94 [0,91–0,96] (n=5) | 0,68 [0,65–0,73] (n=5) | 0,81 [0,53–0,89] (n=5) | 0,71 [0,65–0,73] (n=5) | 8,97 [8,56–9,40] (n=5) |
| aoe-medium-100 | 7,37 [6,99–7,46] (n=5) | 14,26 [13,96–14,65] (n=5) | 12,24 [12,22–12,75] (n=5) | 10,78 [10,63–11,00] (n=5) | 2,81 [2,43–3,42] (n=5) | 310,9 [306,0–329,9] (n=5) |

`wall_total` di ProM include l'avvio e la chiusura della JVM (heap `-Xmx16G`); **16 GB è la configurazione usata in tutte le misure di ProM, impostata da noi (`--prom-xmx 16G`), non il default di ProM**: i lanciatori forniti con ProM 6.16 (`ProM616.bat`, `ProM616.sh`, `ProM616.l4j.ini`) impostano `-Xmx4G`, e il banco stesso usa 4G se l'opzione manca. 16G è stato scelto per avvicinare la memoria disponibile a ProM a quella della VM Docker di SOUP (15,5 GiB) senza penalizzarlo con lo scarto del default; il tetto Docker è un limite del processo intero, il `-Xmx` è solo l'heap Java (la JVM usa memoria in più per metaspace e buffer nativi). Per questo supera la somma dei tempi dei plugin. Le colonne v2.0-CSV usano il CSV piatto (meno informazione dell'OCEL), quindi non sono equivalenti per contenuto alle altre.

### 6.4 Verifica del modello di ProM contro l'OC-DFG di PM4Py

Per verificare che `oc_pm_discovery` produca lo stesso oggetto di `discover_ocdfg` ho scritto un piccolo programma Java (`tools/scripts/PromExport.java`, lanciato da `prom_export.sh`, JDK 8) che importa l'OCEL con `OCEL2JSONImporter`, costruisce l'`AnnotatedModel` (lo stesso del plugin) e lo scrive in JSON; lo stesso log è stato letto da PM4Py (`discover_ocdfg`) e i due modelli confrontati arco per arco. Un arco è (attività sorgente, attività destinazione, tipo di oggetto); `event_couples` è il numero di coppie di eventi che lo realizzano. File in `results/prom_model/`. Sono **dataset piccoli e medi** (fino a 78.052 eventi): non ho esportato il modello sui dataset grandi.

| Dataset | Eventi | Archi ProM | Archi PM4Py | Archi presenti in uno solo | Archi con event_couples diversi | Somma event_couples (ProM / PM4Py) | Voci iniziali/finali diverse |
|---|---|---|---|---|---|---|---|
| p2p | 8.300 | 60 | 60 | 0 | 4 | 12.332 / 12.332 | 2 |
| hospital | 14.642 | 19 | 19 | 0 | 0 | 23.917 / 23.917 | 0 |
| hiring | 18.119 | 46 | 46 | 0 | 0 | 30.200 / 30.200 | 0 |
| o2c | 28.278 | 42 | 42 | 0 | 0 | 41.007 / 41.007 | 0 |
| order-management | 21.008 | 225 | 225 | 0 | 11 | 104.325 / 104.326 | 0 |
| o2c_sv_1k | 5.895 | 15 | 15 | 0 | 0 | 9.740 / 9.740 | 0 |
| o2c_1k | 7.903 | 18 | 18 | 0 | 0 | 14.998 / 14.998 | 0 |
| o2c_sv_10k | 59.019 | 16 | 16 | 0 | 0 | 97.538 / 97.538 | 0 |
| o2c_10k | 78.052 | 18 | 18 | 0 | 0 | 147.671 / 147.671 | 0 |
| aoe-small-1 | 823 | 976 | 984 | 334 | 150 | 3.060 / 3.059 | 13 |

**Risultato.** L'insieme degli archi coincide in 9 dataset su 10, e in 7 dataset su 10 coincidono anche tutti i conteggi `event_couples`. Dove differiscono (tranne `aoe-small-1`), le differenze sono di ±1 fra archi fratelli (es. `p2p`, tipo `Purchase Requisition`: ProM 599, 301, 194, 142 contro PM4Py 598, 302, 195, 141, somma 1.236 in entrambi; in `order-management` la somma totale differisce di 1), compatibili con il caso in cui eventi dello stesso oggetto hanno lo stesso timestamp e i due strumenti li ordinano in modo diverso (stessa causa trovata fra SOUP e ocean-lib in §7: **ipotesi coerente con i dati, non verificata per questi due strumenti**). L'unico dataset con archi presenti in uno solo è `aoe-small-1`: 976 archi in ProM e 984 in PM4Py, di cui 163 solo in ProM e 171 solo in PM4Py, con 150 conteggi diversi sui 813 archi comuni; non ho analizzato in dettaglio quel log (ipotizzo molti eventi simultanei, non verificato). Le attività iniziali e finali (contate per numero di **oggetti**) coincidono in 8 dataset su 10; nei restanti, `p2p` ha 2 voci diverse di ±1 oggetto (249 contro 248 e 718 contro 719) e `aoe-small-1` ne ha 13.

**Cosa non coincide per definizione**: `unique_objects` e `total_objects` degli archi sono calcolati in modo diverso (es. `hospital`, arco `Registration → Initial Evaluation` per `Patient`: ProM 2.399 e 4.000, PM4Py 2.000 e 2.000, con 2.000 coppie di eventi in entrambi); non vanno confrontati. Per le attività iniziali e finali PM4Py espone sia gli eventi sia gli oggetti: va usato il conteggio per oggetti, che è quello di ProM.

**Conclusione per il confronto.** `oc_pm_discovery` calcola un OC-DFG equivalente a quello di PM4Py (stesso insieme di archi in 9 dataset su 10 e stessi conteggi in 7 su 10; le differenze residue sono piccole e compatibili con eventi simultanei, tranne `aoe-small-1` che differisce di più). La colonna ProM di §6.1 è quindi **confrontabile con OC-DFG**; con OC-PN no (ProM non lo offre). L'equivalenza è verificata sui dataset elencati; **aggiornamento 2026-11-30 (§13.6):** sui sintetici grandi (`o2c_100k`, `o2c_250k`) i modelli sono identici, ma su `aoe-medium-100` non coincidono (23.094 contro 24.471 archi) e la differenza, come quella di `aoe-small-1`, `p2p` e `order-management`, è interamente spiegata dalla regola con cui i due strumenti ordinano gli eventi con lo stesso timestamp. Resta il fatto che ProM (Java) e PM4Py (Python) sono implementazioni diverse, quindi il confronto dei tempi è fra implementazioni, non solo fra piattaforme.

## 7. Aggregazione OCEAN: ocean-lib standalone contro SOUP v2.0

**Dataset e specifica.** `order-management` (21.008 eventi, 10.840 oggetti). Stessa specifica di `ocean-lib/datasets/order-management/main.py`, 4 passi in quest'ordine: (1) ENTITIES `customers` per `id`; (2) ENTITIES `orders` per `Type` con `price >= 1000` e AVG di `price`; (3) idem con `price < 1000`; (4) EVENTS per attività. In SOUP: import con il ponte `ocel2_oced_bridge.ocel2_to_oced` su Memgraph (conserva `price` come numero; non conserva qualifier e relazioni oggetto-oggetto), tipi `obj_customers`/`obj_orders`, proprietà `attr_price`, raggruppamento `Value` (= id) e `ActivityName`.

**Equivalenza del grafo (verificata una volta, fuori dalle misure)** confrontando il grafo lasciato da ocean-lib in Neo4j con quello di SOUP in Memgraph. **Identici**: i nodi (8.913 `Class`, 10.840 `Entity`, 21.008 `Event`), le relazioni `CORR` (147.385), `CORR_C` (64.934), `OBS` (31.848), il numero di relazioni `DF` (136.545), i nodi `Class` per tipo (customers 15, employees 18, items 7.659, orders 2, packages 1.128, products 20, 71 di evento), la ripartizione degli ordini (1.462 con prezzo ≥ 1000, media 3062,44; 538 con prezzo < 1000, media 529,03) e le somme dei conteggi `DF_C` per tipo. **Differenze**: (1) **archi `DF`**: pur essendo lo stesso numero (136.545), 867 archi per parte (0,64 %) hanno estremi diversi, in 59 oggetti dei tipi `products`, `employees` e `items`. In tutti e 59 gli oggetti ci sono almeno due eventi con lo **stesso timestamp** (nel log 2.131 eventi su 21.008 condividono il timestamp con un altro evento), che i due strumenti ordinano in modo diverso nella sequenza dell'oggetto: per il prodotto `iPad_Pro`, SOUP ordina `create_p-660007` prima di `pick_i-880050`, ocean-lib il contrario, con identico istante. (2) Di conseguenza le relazioni `DF_C` sono 4.223 in SOUP contro 4.219 in ocean-lib, tutte nel tipo `items` (549 contro 545), con la stessa somma dei conteggi (53.276). La regola è nel codice ed è la stessa: SOUP (`ekg/server/schema.py`: `ORDER BY e.Timestamp, ID(e)`) e ocean-lib (`query/init_query.py`: `ORDER BY e.eventDatetime, ID(e)`) ordinano per timestamp e, a parità, per identificativo interno del nodo, che di norma segue l'ordine di inserimento (assunzione non verificata sui due database). Quello che cambia è l'ordine di caricamento: i due file di partenza elencano gli eventi simultanei in ordine diverso (su 1.064 gruppi di eventi con lo stesso timestamp, 536 hanno ordine diverso fra il CSV di ocean-lib e l'OCEL JSON importato da SOUP) e nei casi esaminati l'ordine osservato negli archi `DF` coincide con quello del rispettivo file. Nei due database i timestamp degli stessi eventi differiscono inoltre di 2 ore in valore assoluto (SOUP 09:58:42, ocean-lib 07:58:42Z negli eventi controllati): è la differenza di fuso già annotata per i dataset convertiti e non cambia l'ordine relativo. Il grafo di classi è quindi **equivalente per dimensioni e struttura, ma non identico negli archi `DF`/`DF_C`** per via dell'ordinamento degli eventi simultanei.

### 7.1 ocean-lib standalone (Neo4j 5.26 Community)

Voci del file `benchmark` di ocean-lib, nell'ordine: `step_0`–`step_3` = i quattro passi; `step_4` = FINALIZATION; `step_5` = TOTAL; `step_6` = RELATIONSHIPS. Nel codice (`aggregate_ekg.py`) **TOTAL è il tempo dell'intera `aggregate()`**, cioè contiene già i quattro passi, la finalizzazione e il contatore sulle classi; RELATIONSHIPS (inferenza di `DF_C`/`CORR_C`) è separata. Il tempo di aggregazione corretto è quindi **TOTAL + RELATIONSHIPS** (colonna `agg.`). `wall_total` comprende anche l'avvio del processo Python e il **caricamento dell'EKG dai CSV** (`first_load=True`) e va quindi confrontato con import + aggregazione di SOUP.

| Modo | passo 1 | passo 2 | passo 3 | passo 4 | FINALIZATION | TOTAL | RELATIONSHIPS | agg. = TOTAL+REL. | wall_total |
|---|---|---|---|---|---|---|---|---|---|
| cold | 0,11 [0,098–0,11] (n=5) | 0,17 [0,16–0,17] (n=5) | 0,091 [0,084–0,12] (n=5) | 0,45 [0,43–0,48] (n=5) | 0,18 [0,17–0,20] (n=5) | 1,49 [1,46–1,58] (n=5) | 0,92 [0,90–0,97] (n=5) | 2,44 [2,38–2,48] (n=5) | 19,21 [19,16–21,63] (n=5) |
| warm | 0,031 [0,028–0,053] (n=5) | 0,063 [0,046–0,093] (n=5) | 0,042 [0,034–0,050] (n=5) | 0,25 [0,24–0,42] (n=5) | 0,087 [0,084–0,11] (n=5) | 0,89 [0,83–1,13] (n=5) | 0,81 [0,80–0,86] (n=5) | 1,69 [1,64–1,99] (n=5) | 16,01 [16,01–16,67] (n=5) |

*Correzione di un mio errore*: il campo `aggregation_total` scritto dal banco nei file grezzi è la somma di tutte e sette le voci, quindi **conta due volte** passi e finalizzazione (già inclusi in TOTAL). Non va usato; in questo documento non compare, e nel riepilogo `summary.md`/`runs.csv` è ricalcolato come TOTAL + RELATIONSHIPS (i file grezzi non sono stati modificati).

### 7.2 SOUP v2.0 (`ocean_aggregation`, Memgraph)

`import` = `POST /imports` con il ponte OCEL→OCED; `ocean` = durata della chiamata `POST /operations/ocean_aggregation.aggregate/run` (include validazione, `EXPLAIN` delle query, aggregazione e salvataggio dell'oggetto); `TOTAL interno` = il campo `TOTAL` del benchmark restituito da SOUP (la stessa definizione di TOTAL di ocean-lib, perché il pacchetto contiene la `ocean_lib` originale non modificata). Di SOUP non sono stati registrati i tempi di RELATIONSHIPS né dei singoli passi.

| Serie | import | ocean (chiamata API) | TOTAL interno | import + ocean |
|---|---|---|---|---|
| cold | 2,21 [2,21–2,25] (n=5) | 0,92 [0,90–0,94] (n=5) | 0,44 [0,41–0,44] (n=5) | 3,14 [3,13–3,15] (n=5) |
| warm, senza pausa | 2,21 [2,12–2,27] (n=5) | 1,17 [0,93–1,44] (n=5) | 0,67 [0,50–0,89] (n=5) | 3,38 [3,05–3,71] (n=5) |
| warm, pausa di 150 s tra le run | 2,22 [2,11–2,26] (n=5) | 0,85 [0,82–0,87] (n=5) | 0,44 [0,43–0,45] (n=5) | 3,06 [2,93–3,13] (n=5) |

**Serie warm di SOUP: deriva dovuta a Memgraph.** In warm il tempo cresce a ogni run (vedi la tabella per run in appendice). Causa verificata: dopo la cancellazione dell'oggetto il grafo è vuoto (0 nodi) ma gli *indici* di Memgraph conservano le voci dei nodi cancellati (65.040 su `Entity`, 126.048 su `Event` dopo 6 cicli = 6 × 10.840 e 6 × 21.008), e il garbage collector le libera solo dopo circa 2 minuti (dopo l'attesa gli indici sono tornati a 0). Con cicli di pochi secondi le voci si accumulano. Nelle serie warm v2.0 csv che ho controllato run per run (`o2c_10k`, `o2c_sv_10k`, `hospital`, `p2p`; cicli più lunghi) non si vede una deriva evidente; le altre serie non sono state esaminate una per una. La serie **cold non è toccata** (lo stack riparte da zero ad ogni run). Per averne anche una warm pulita è stata aggiunta la serie **con pausa di 150 s tra le run** (`--pause 150`, variante `v2-oced-ocean-pausa`, 5 run più il warm-up scartato), che lascia al garbage collector il tempo di liberare gli indici: i suoi valori per run (Appendice A) restano nell'intervallo [min–max] della tabella, senza la crescita della serie senza pausa. Il confronto warm con ocean-lib va fatto con questa serie.

### 7.3 Lettura del confronto

I numeri non sono omogenei e vanno letti per fase: ocean-lib carica l'EKG dai CSV dentro lo stesso processo (nel `wall_total`), SOUP lo importa a parte e poi esegue l'aggregazione tramite API. Il confronto più stretto è **TOTAL contro TOTAL interno** (stessa definizione, stesso codice di generazione delle query, motori diversi: Neo4j 5.26 Community contro Memgraph 3.13.2). Il confronto ampio è `wall_total` (ocean-lib) contro `import + ocean` (SOUP). Le due basi dati hanno configurazioni diverse (Neo4j: heap 4 GB e page cache 2 GB come configurazione interna del tool; Memgraph: nessuna).

Picchi di memoria (MiB, mediana dei picchi per run, tra parentesi il massimo): 

| Serie | DB | Altro |
|---|---|---|
| ocean-lib cold | Neo4j: 2632 (max 3328) | client Python: 106 (max 106) |
| SOUP v2.0 cold | database: 251 (max 274) | engine: 312 (max 314) |
| ocean-lib warm | Neo4j: 2595 (max 3052) | client Python: 106 (max 106) |
| SOUP v2.0 warm | database: 480 (max 601) | engine: 366 (max 370) |
| SOUP v2.0 warm con pausa | database: 263 (max 274) | engine: 359 (max 363) |

## 8. Scala: oltre `o2c_100k` (gradini a 250k, 350k e 500k ordini)

Per scelta la scala è stata spinta oltre il massimo della matrice con pochi gradini, SOUP v2.0, percorso CSV, cold. Ordine cronologico: `o2c_500k` (500.000 ordini, 3.909.255 eventi, CSV da 267 MB) fallito alla prima run; `o2c_250k` (250.000 ordini, 1.953.220 eventi, CSV da 131 MB) come gradino intermedio, completato; poi, su richiesta, una seconda run del 500k (fallita di nuovo) e un gradino `o2c_350k` (350.000 ordini, 2.736.052 eventi, CSV da 185 MB). Infine, per localizzare la soglia fra 250k e 350k, `o2c_300k` (300.000 ordini, 2.342.946 eventi, CSV da 158 MB). Ogni gradino è **1 run** (il 500k 2). AoE 1000 partite era condizionato al successo del 500k e **non è stato tentato**.

| Dataset | Eventi | import | rebuild | ocdfg | ocpn | picco motore (MiB, max) | picco Memgraph (MiB, max) | Esito |
|---|---|---|---|---|---|---|---|---|
| o2c_100k | 781.276 | 24,86 [24,82–25,01] (n=5) | 22,72 [22,59–22,92] (n=5) | 213,3 [208,5–214,3] (n=5) | 108,9 [108,1–114,9] (n=5) | 5513 | 3025 | completato (5/5) |
| o2c_250k | 1.953.220 | 66,05 [66,05–66,05] (n=1) | 73,15 [73,15–73,15] (n=1) | 619,5 [619,5–619,5] (n=1) | 316,9 [316,9–316,9] (n=1) | 12646 | 6325 | completato (1/1) |
| o2c_300k | 2.342.946 | — | — | — | — | 13619 | 6969 | **fallito**: connessione al motore caduta durante OC-DFG (motore ucciso per memoria, evento Docker `oom`) (1/1 run) |
| o2c_350k | 2.736.052 | — | — | — | — | 12677 | 9738 | **fallito**: connessione al motore caduta (motore ucciso per memoria, evento Docker `oom`) (1/1 run) |
| o2c_500k | 3.909.255 | — | — | — | — | 3251 | 11653 | **fallito**: Memgraph esaurisce la memoria in `ekg.load` (2/2 run) |

Per `o2c_100k` i tempi sono la mediana di 5 run cold e i picchi il massimo fra le 5; per gli altri gradini sono i valori dell'unica run (o il massimo fra le 2 del 500k). I picchi sono campionati ogni 1–2 s e motore e Memgraph sono campionati separatamente (non sono contemporanei); per i gradini falliti il picco finale non è stato visto. Le fasi di una run fallita non vengono scritte dal banco: **non so in quale fase** sia avvenuto il fallimento del 350k.

**`o2c_500k`: fallimento in 2 run su 2.** `ekg.load` (costruzione del grafo) risponde HTTP 500: *«event creation failed … Memory limit exceeded! Current use is 15.49GiB, while the maximum allowed size for allocation is set to 15.49GiB»*. È Memgraph che esaurisce il proprio limite (pari alla memoria della VM) mentre crea gli eventi (`OOMKilled` dei container: falso; errore applicativo di Memgraph, non processo ucciso). Dopo il fallimento Memgraph resta in uno stato in cui anche semplici interrogazioni vengono rifiutate per lo stesso motivo. File: `results/raw/bench_20261129-141439-v2-o2c_500k.jsonl`, `results/raw/bench_20261129-180953-v2-o2c_500k.jsonl`.

**`o2c_300k`: fallimento (1 run).** Stessa modalità del 350k: `ConnectionError: Remote end closed connection without response`. Il banco ha registrato le fasi completate prima del fallimento (import 80,51 s, rebuild 82,51 s), quindi il motore è stato ucciso **durante OC-DFG**. Gli eventi di Docker mostrano sul container `eval-v2-engine` un evento `oom` seguito da `die` con codice 137 circa 854 secondi dopo l'avvio dello stack (18:50:28 → 19:04:42), cioè circa 690 s dentro OC-DFG (calcolo: 854 − 163 s di import e rebuild); per confronto OC-DFG a 250k è durato 619 s e ha chiuso. Picco campionato del motore 13619 MiB, di Memgraph 6969 MiB. File: `results/raw/bench_20261129-185026-v2-o2c_300k.jsonl`.

**`o2c_350k`: fallimento (1 run), di natura diversa dal 500k.** Il banco riceve `ConnectionError: Remote end closed connection without response`: il motore ha chiuso la connessione. Gli eventi di Docker per l'intervallo della run mostrano sul container `eval-v2-engine` un evento **`oom`** seguito da `die` con codice 137 circa 971 secondi dopo il riavvio dello stack (poi riavviato dalla policy del container). Il motore è quindi stato **ucciso per memoria** (picco campionato 12677 MiB per il motore e 9738 MiB per Memgraph; il solo motore supera l'80 % della VM). La fase in corso non è determinata (non registrata, e i log del container sono andati perduti al riavvio). File: `results/raw/bench_20261129-181259-v2-o2c_350k.jsonl`.

**`o2c_250k`: completato.** Tutte e quattro le fasi hanno terminato senza errori; OC-DFG richiede 619,5 s e OC-PN 316,9 s. Picco del motore 12646 MiB e di Memgraph 6325 MiB: la loro somma supera i 16,6 GB della VM, quindi o i due picchi non sono contemporanei (probabile: Memgraph costruisce il grafo, il motore lo legge in pandas durante la discovery) oppure è intervenuto lo swap da 4 GB; **non l'ho verificato**. Il solo motore arriva a circa l'80 % della memoria della VM (12.646 su 15.856 MiB).

**Punto di rottura.** Sulla configurazione misurata (VM Docker da 16,6 GB, nessun limite sui container) la v2.0 completa 1.953.220 eventi (250k) e fallisce già a 2.342.946 (300k): il motore viene ucciso per OOM durante OC-DFG. Il 350k fallisce allo stesso modo (fase non registrata, il banco allora non scriveva le fasi parziali); a 3.909.255 (500k) fallisce prima, nella costruzione del grafo, perché Memgraph esaurisce la memoria. La soglia sta quindi **fra 1,95 M e 2,34 M eventi** (+20 % di dati fra i due gradini) ed è il **motore (PM4Py legge l'EKG in pandas)** il primo a cedere, durante la discovery, non Memgraph. Ogni gradino è una sola run (il 500k due), quindi la riproducibilità del 250k, del 300k e del 350k non è verificata; l'esito dipende dalla memoria della VM (16,6 GB), non è una proprietà assoluta del tool. AoE 1000 partite (stimate nell'ordine di 1,9 M eventi, deduzione dal rapporto con `aoe-medium-100`) non è stato misurato.

## 9. Findings verificati (con fonte)

| Ambito | Finding | Fonte |
|---|---|---|
| v1.0 | `valuesColumn` vuoto genera una query Cypher con virgola finale (errore di sintassi Memgraph). | smoke test 2026-11-27, `notes/smoke-test-2026-11-27.md` |
| v1.0 | Le relazioni CORR si costruiscono da `e.<colonna>`: ogni colonna entità deve comparire anche in `valuesColumn` (il banco le passa tutte: workaround). | `scripts/bench.py` `run_v1`, prove manuali |
| v1.0 | L'API di cancellazione dataset non svuota i nodi in Memgraph; il banco svuota con `mgconsole` fuori dalla misura. | prove manuali |
| v1.0 | L'indice `:Entity(Value)` è creato dopo il `MERGE` delle entità: import cold quasi quadratico; 100k cold supera il timeout Memgraph da 600 s. L'indice sopravvive a `DETACH DELETE`, quindi il "warm" della v1.0 è "indice presente". | `notes/v1-100k-cold-stima.md`, `Services/generic_graph_service.py` della v1.0 |
| v1.0 | Non separa le celle multi-valore (`order_process`: 22 entità contro 16): equivalenza dei grafi solo su `hospital` e `o2c_sv_*`. | `scripts/check_graph.py` |
| v2.0 | Con tetto di 4 GB il motore (PM4Py legge l'EKG in pandas) toccava il limite su `o2c_100k` e `o2c_sv_100k`; in warm su `o2c_100k` 2 run su 5 sono fallite. L'OOM è **dedotto** (connessione caduta e riavvio), `OOMKilled` non verificato. | `results/raw/superseded_4gb/` |
| v2.0 | A 1,95 M eventi (`o2c_250k`) la matrice completa tutte le fasi; a 2,34 M (`o2c_300k`) e a 2,74 M (`o2c_350k`) il motore viene ucciso per OOM (evento Docker `oom`, exit 137): nel 300k durante OC-DFG, dopo ~690 s; a 3,9 M (`o2c_500k`, 2 run su 2) `ekg.load` esaurisce la memoria di Memgraph (15,49 GiB) e fallisce con HTTP 500. | §8, eventi Docker |
| v2.0 | Dopo cancellazione di un oggetto, gli indici di Memgraph conservano voci dei nodi cancellati finché il GC non interviene (~2 min); cicli ravvicinati di import+aggregazione+cancellazione allungano i tempi. | §7.2, misura diretta con `SHOW INDEX INFO` |
| v2.0 | `ocean_aggregation` su Memgraph funziona su EKG importati dal ponte OCEL→OCED (con attributi numerici); l'adapter accetta per ENTITIES solo proprietà esistenti nel nodo (sul grafo importato dal ponte: `Type`, `Value`, `wyId`, `attr_*`); il raggruppamento per `id` di ocean-lib è stato reso con `Value`, che contiene lo stesso identificativo. | §7, `contributions.py` |
| v2.0 | `SUM`/`AVG` richiedono proprietà numeriche; le proprietà extra del CSV EKG sono testo e vengono rifiutate; `MINMAX` è dichiarato non disponibile. | README di `ocean_aggregation` |
| v2.0 / ocean-lib | Con eventi dello stesso oggetto che hanno lo stesso timestamp (2.131 eventi su 21.008 in `order-management`) l'ordine nelle sequenze `DF` dipende dallo strumento: 867 archi `DF` su 136.545 differiscono, 59 oggetti coinvolti, tutti con pareggi di timestamp; ne deriva una differenza di 4 archi `DF_C`. La regola (`ORDER BY timestamp, ID(e)`) è identica nei due strumenti; cambia l'ordine di caricamento (536 gruppi su 1.064 con ordine diverso nei due file). | §7, confronto diretto dei grafi, codice di `ekg/server/schema.py` e `ocean_lib/query/init_query.py` |
| ProM | `oc_pm_discovery` costruisce un `AnnotatedModel` completo nel costruttore e produce un OC-DFG: stesso insieme di archi di `discover_ocdfg` di PM4Py in 9 dataset su 10 e stessi `event_couples` in 7 su 10 (differenze di ±1 fra archi fratelli, compatibili con eventi simultanei; `aoe-small-1` differisce di più); ProM non ha un plugin OC-PN. | §6.4, `tools/scripts/PromExport.java`, `results/prom_model/` |
| ocean-lib | Il file `benchmark` contiene la riga TOTAL che include i passi: sommare tutte le righe conta due volte. | `ocean_lib/aggregation/aggregate_ekg.py` |
| Documentazione SOUP | La documentazione ufficiale non contiene benchmark né confronti con altri tool; l'unico confronto è col SOUP originale, in chiave architetturale. Ammette che equivalenza completa del grafo e velocità rispetto a PromG standalone non sono state misurate (pacchetto `promg_bpic17`). | `notes/soup-docs-extract.md` |

**Errori miei emersi durante la valutazione** (per trasparenza): ho letto `ts` come ora di fine; ho lasciato per un tratto due job in parallelo (risultati scartati); ho riportato come "in corso" run già finite; ho sommato le voci di ocean-lib contando due volte TOTAL; ho avuto un bug in `summarize.py` per la chiave del RSS di ocean-lib (corretto).

## 10. Picchi di memoria

Mediana dei picchi per run (MiB) e, tra parentesi, il massimo. SOUP: container `eval-v2-engine` (Flask + PM4Py) e `eval-v2-database` (Memgraph) per v2.0, `eval-v1-engine` e `soup-database` per v1.0; PM4Py e ProM: RSS del processo (ProM: JVM con heap massimo 16 GB). Memgraph e il motore sono campionati separatamente, la somma dei massimi non è il picco simultaneo.

| Dataset | v2.0-CSV motore | v2.0-CSV Memgraph | v2.0-OCEL motore | v2.0-OCEL Memgraph | PM4Py RSS | ProM RSS |
|---|---|---|---|---|---|---|
| o2c_sv_1k | 192 (max 193) | 111 (max 122) | 192 (max 192) | 62 (max 62) | 169 (max 170) | 359 (max 362) |
| o2c_sv_10k | 455 (max 466) | 357 (max 414) | 414 (max 493) | 62 (max 63) | 373 (max 380) | 702 (max 743) |
| o2c_sv_100k | 3780 (max 3875) | 1632 (max 1840) | 3267 (max 3328) | 62 (max 63) | 2656 (max 2656) | 3327 (max 3533) |
| o2c_1k | 204 (max 204) | 126 (max 131) | 203 (max 204) | 62 (max 62) | 177 (max 179) | 366 (max 390) |
| o2c_10k | 602 (max 688) | 437 (max 444) | 544 (max 604) | 62 (max 62) | 503 (max 504) | 855 (max 965) |
| o2c_100k | 5440 (max 5513) | 3006 (max 3025) | 4748 (max 4761) | 62 (max 62) | 3834 (max 3835) | 4254 (max 4552) |
| aoe-small-1 | 176 (max 176) | 86 (max 87) | 176 (max 176) | 62 (max 62) | 155 (max 155) | 342 (max 408) |
| p2p | 199 (max 201) | 121 (max 126) | 207 (max 208) | 62 (max 62) | 184 (max 188) | 384 (max 416) |
| hospital | 228 (max 228) | 161 (max 162) | 223 (max 225) | 62 (max 63) | 188 (max 194) | 367 (max 483) |
| hiring | 237 (max 238) | 181 (max 185) | 234 (max 236) | 62 (max 63) | 205 (max 207) | 417 (max 476) |
| order-management | 429 (max 496) | 300 (max 336) | 429 (max 430) | 62 (max 63) | 343 (max 354) | 616 (max 650) |
| o2c | 276 (max 285) | 200 (max 244) | 289 (max 290) | 62 (max 63) | 245 (max 248) | 484 (max 488) |
| aoe-medium-100 | 2181 (max 2354) | 1298 (max 1312) | 2112 (max 2477) | 63 (max 63) | 1316 (max 1363) | 1443 (max 2195) |

Nel percorso OCEL Memgraph non è usato per l'import: il valore di ~62 MiB è il container a riposo.

v1.0 (solo import):

| Dataset | Modo | v1.0 motore | v1.0 Memgraph |
|---|---|---|---|
| hospital | cold | 206 (max 207) | 456 (max 460) |
| hospital | warm | 200 (max 207) | 828 (max 978) |
| o2c_sv_1k | cold | 197 (max 197) | 373 (max 376) |
| o2c_sv_1k | warm | 200 (max 201) | 530 (max 627) |
| o2c_sv_10k | cold | 230 (max 231) | 973 (max 1003) |
| o2c_sv_10k | warm | 261 (max 262) | 2363 (max 3252) |
| o2c_sv_100k | cold | — | — |
| o2c_sv_100k | warm | 456 (max 458) | 7456 (max 9736) |

## 11. Limiti e cosa non è verificato

- Una sola macchina, 5 run per serie; la dispersione è riportata come [min–max], non come intervallo di confidenza. I gradini 250k, 350k e 500k di SOUP v2.0 sono una o due run (il 250k è stato ripetuto una volta con esito coerente, §13.8); i limiti di PM4Py e ProM (§13.2) sono una run per gradino, con ripetizione solo di 550k e 600k di ProM a 16G.
- Il modello di ProM coincide con l'OC-DFG di PM4Py (stessi archi e conteggi) sui dataset sintetici fino a 1,95 M eventi, ma **non** su `aoe-medium-100` (23.094 contro 24.471 archi), `aoe-small-1`, `p2p` e `order-management`: la differenza è interamente spiegata dalla regola di spareggio degli eventi con lo stesso timestamp (ProM: id evento come stringa; PM4Py: ordine nel file, §13.6); `unique_objects`/`total_objects` sono definiti diversamente e non confrontati; ProM non ha un OC-PN, quindi per OC-PN il confronto è solo PM4Py contro SOUP. Il confronto dei tempi è fra implementazioni diverse (Java contro Python) e, su dataset con molti tipi di evento, i tempi di ProM crescono molto (§13.4).
- Il confronto OCEAN usa un solo dataset (`order-management`), un solo gruppo di specifiche e il ponte OCEL→OCED di SOUP (che perde qualifier e relazioni oggetto-oggetto); di SOUP non sono stati registrati i tempi dei singoli passi né di RELATIONSHIPS; la serie warm di SOUP deriva per un effetto di Memgraph (§7.2); il grafo `DF` differisce in 867 archi (0,64 %) per l'ordinamento di eventi con lo stesso timestamp (§7), con effetti su 4 archi `DF_C`; la causa è il diverso ordine di caricamento degli eventi simultanei, a parità di regola di ordinamento (§7).
- v1.0 e v2.0 hanno versioni diverse di Memgraph; i dataset CSV perdono informazione rispetto all'OCEL.
- Il campionamento della memoria a 1–2 s può mancare picchi brevi: i picchi sono limiti inferiori. Sul gradino 500k il picco reale (~15,5 GiB, dal messaggio d'errore) non è nei dati campionati.
- Se l'import v2.0 includa già la costruzione del grafo (e quindi quanto valga `rebuild` rispetto a `import`) non è chiarito.
- Non sono stati testati: frontend, filtri/analisi, aggregazione della v1.0; esecuzioni concorrenti; la Wiki di ocean-lib con la valutazione dell'autore non è stata letta.
- Non è stato misurato AoE 1000 partite; la soglia di rottura di SOUP v2.0 è fra 1,95 M (250k, completa) e 2,34 M eventi (300k, fallisce) senza altri gradini, e ciascun gradino oltre `o2c_100k` è una sola run cold (il 500k due; il 250k è stato ripetuto con esito coerente, §13.8). Il banco registra le fasi parziali solo dal 300k in poi: la fase del fallimento del 350k non è nota. Per PM4Py e ProM i limiti sono in §13.2 (bisezione a 50k ordini); sono validi per il criterio «solo RAM ≤ 15.856 MiB» e per `-Xmx16G` di ProM.

## 12. Riproducibilità

- Banco: `.venv-bench/Scripts/python.exe scripts/bench.py --tool <v2|v1|pm4py|prom|ocean> --dataset <nome> --mode cold|warm --runs 5 --final` (senza `--final` è un dry run). Opzioni usate: `--v2-path csv|ocel|oced`, `--prom-xmx 16G`, `--warmup-ds`, `--tag`.
- Serie particolari: `--tool v2 --v2-path oced --tag ocean --dataset order-management` (OCEAN equivalente); `--tool v2 --v2-path csv --tag scale500k --dataset o2c_500k --runs 1` (gradino 500k).
- Script della matrice: `scripts/matrix/run_{v1,v1_100k,v2,op,variants,rest}.sh`. Riepilogo e tabella per run: `scripts/summarize.py` → `results/tables/summary.md`, `results/tables/runs.csv`. Verifica del modello di ProM: `tools/scripts/PromExport.java` + `prom_export.sh` (export) e `scripts/pm4py_ocdfg_dump.py` (PM4Py), confronto con `scripts/prom_vs_pm4py.py`, risultati in `results/prom_model/`. Questo documento: `scripts/make_report.py`, che scrive anche `results/tables/medie.csv` (media, deviazione standard, mediana, min, max e n per ogni serie e fase, più i picchi di memoria per container).
- Dati grezzi: `results/raw/bench_<run_id>.jsonl` (una riga `meta`, poi una riga per run con fasi e picchi). Esclusi dalle tabelle: dry run, warm-up, `aborted*`, `superseded_4gb`.

## 13. Prova di rottura di PM4Py e ProM e verifica delle ipotesi del capitolo (2026-11-30)

Questa sezione riporta i dati della sessione del 2026-11-30: i limiti di PM4Py e ProM, e le prove fatte per chiarire le ipotesi formulate nel capitolo sulle prestazioni. Le ipotesi, con enunciato, esperimento, esito e limiti, sono discusse in `soup-eval/ipotesi.md`; qui ci sono i dati. Ogni tabella è calcolata dai file `results/raw/bench_20261130-*.jsonl` e `results/hyp/`.

### 13.1 Metodo e condizioni

- **Criterio di fallimento (deciso dall'utente):** un gradino fallisce solo se la RAM (RSS dell'albero di processi) supera **15.856 MiB**, cioè la RAM della VM Docker di SOUP Studio v2.0; PM4Py è fermato dal driver (`scripts/stress.py --ram-limit-mib 15856`) appena la supera. ProM gira con `-Xmx16G` (come in tutte le sue misure, impostato da noi; il default di ProM 6.16 è `-Xmx4G`) e può fallire prima per esaurimento dell'heap (`OutOfMemoryError`): la causa è registrata per ogni run. Una prova ulteriore con `-Xmx24G` e stop alla RAM oltre 15.856 MiB dice quando ProM supera i 16 GB.
- **Ricerca del limite:** scala grossolana crescente fino al primo fallimento, poi bisezione tra l'ultimo ok e il primo fallito a multipli di 50.000 ordini (range finale di 50k, come per SOUP v2.0: 250k, 300k, 350k). Una run per gradino (processo nuovo).
- **Scartati:** una prima serie con un tetto rigido sulla memoria impegnata (Job Object di Windows) fermava PM4Py a ~10,4 GB di RSS: sono in `results/raw/superseded_hardcap/` e non entrano in nessuna tabella. Anche un confronto ProM/PM4Py su `aoe-medium-100` fatto per errore sul file di `aoe-small-1` è stato scartato e rifatto.
- **Condizioni:** PC a corrente, piano "Prestazioni eccellenti" per le misure di tempo (la ripetizione del 550k a 16G con log del GC è stata fatta col piano Bilanciato e Docker acceso: **i suoi tempi non sono confrontabili**, l'RSS sì), applicazioni pesanti chiuse. Una misura alla volta.

### 13.2 Limiti trovati

| Strumento | Configurazione | Gradino (ordini) | Eventi | Esito | Picco RSS (MiB) | Causa del fallimento | Tempi (s) | Inizio |
|---|---|---|---|---|---|---|---|---|
| PM4Py | RAM ≤ 15.856 MiB | 250k | 1.953.220 | ok | 9.417 | — | lettura 101,5; OC-DFG 372,3; OC-PN 216,5 | 2026-11-30 03:43 |
| PM4Py | RAM ≤ 15.856 MiB | 300k | 2.342.946 | ok | 11.184 | — | lettura 124,1; OC-DFG 451,6; OC-PN 285,1 | 2026-11-30 03:54 |
| PM4Py | RAM ≤ 15.856 MiB | 350k | 2.736.052 | ok | 13.067 | — | lettura 142,7; OC-DFG 535,1; OC-PN 322,6 | 2026-11-30 04:09 |
| PM4Py | RAM ≤ 15.856 MiB | 400k | 3.127.248 | ok | 14.948 | — | lettura 159,6; OC-DFG 623,4; OC-PN 353,9 | 2026-11-30 04:29 |
| PM4Py | RAM ≤ 15.856 MiB | 450k | 3.516.909 | **fallito** | 16.060 | RAM oltre 15.856 MiB | — | 2026-11-30 04:50 |
| PM4Py | RAM ≤ 15.856 MiB | 500k | 3.909.255 | **fallito** | 15.891 | RAM oltre 15.856 MiB | — | 2026-11-30 04:26 |
| ProM | -Xmx16G | 250k | 1.953.220 | ok | 7.098 | — | import 40,38; discovery 75,18 | 2026-11-30 03:16 |
| ProM | -Xmx16G | 300k | 2.342.946 | ok | 7.790 | — | import 61,09; discovery 91,98 | 2026-11-30 03:20 |
| ProM | -Xmx16G | 350k | 2.736.052 | ok | 9.546 | — | import 75,37; discovery 106,6 | 2026-11-30 03:24 |
| ProM | -Xmx16G | 500k | 3.909.255 | ok | 13.728 | — | import 91,53; discovery 151,1 | 2026-11-30 03:31 |
| ProM | -Xmx16G | 550k | 4.298.251 | ok | 13.705 | — | import 116,9; discovery 180,0 | 2026-11-30 06:41 |
| ProM | -Xmx16G | 550k | 4.298.251 | ok | 13.356 | — | import 393,9; discovery 466,0 | 2026-11-30 14:06 |
| ProM | -Xmx16G | 600k | 4.689.096 | **fallito** | 13.172 | heap JVM (`OutOfMemoryError`) | — | 2026-11-30 06:03 |
| ProM | -Xmx16G | 600k | 4.689.096 | **fallito** | 13.345 | heap JVM (`OutOfMemoryError`) | — | 2026-11-30 14:23 |
| ProM | -Xmx16G | 750k | 5.860.502 | **fallito** | 12.579 | heap JVM (`OutOfMemoryError`) | — | 2026-11-30 04:54 |
| ProM | -Xmx24G, stop RAM > 15.856 MiB | 550k | 4.298.251 | ok | 13.811 | — | import 108,6; discovery 174,8 | 2026-11-30 14:59 |
| ProM | -Xmx24G, stop RAM > 15.856 MiB | 600k | 4.689.096 | **fallito** | 15.884 | RAM oltre 15.856 MiB | — | 2026-11-30 14:57 |
| ProM | -Xmx24G, stop RAM > 15.856 MiB | 750k | 5.860.502 | **fallito** | 16.090 | RAM oltre 15.856 MiB | — | 2026-11-30 14:55 |

Il campo `ts` è l'ora di inizio. Le righe ripetute (550k e 600k a 16G) sono le ripetizioni con il log del GC; i tempi della ripetizione del 550k non sono confrontabili (§13.1).

| Strumento | Configurazione | Ultimo gradino ok | Primo gradino fallito | Range |
|---|---|---|---|---|
| PM4Py | RAM ≤ 15.856 MiB | 400k (3.127.248 eventi) | 450k (3.516.909 eventi) | 50k |
| ProM | -Xmx16G | 550k (4.298.251 eventi) | 600k (4.689.096 eventi) | 50k |
| ProM | -Xmx24G, stop RAM > 15.856 MiB | 550k (4.298.251 eventi) | 600k (4.689.096 eventi) | 50k |
| SOUP Studio v2.0 | VM Docker 16,6 GB + 4 GB di swap | 250k (1.953.220 eventi) | 300k (2.342.946 eventi) | 50k (vedi §8) |

### 13.3 ProM a 16G: la generazione old del garbage collector

Log del GC (`-XX:+PrintGCDetails`, JDK 8, Parallel GC) di ProM a `-Xmx16G` su un gradino riuscito (550k) e uno fallito (600k). Per `-Xmx16G` due terzi dell'heap sono 10.922,7 MiB.

| Gradino | Capacità max old (MiB) | Old usata al massimo (MiB) | Quota | Capacità max young (MiB) | Full GC |
|---|---|---|---|---|---|
| 550k | 10923,0 | 10744,2 | 98,4% | 1245,5 | 15 |
| 600k | 10923,0 | 10923,0 | 100,0% | 974,5 | 272 |

Su `aoe-medium-100` e `o2c_100k` (log del GC della prova H2):

| Dataset | Discovery ProM (s) | Pausa GC totale (s) | Quota sulla discovery | Full GC |
|---|---|---|---|---|
| aoe-medium-100 | 310,7 | 0,93 | 0,3% | 3 |
| o2c_100k | 26,72 | 10,79 | 40,4% | 6 |

### 13.4 Varianti sintetiche: tipi di evento e di oggetto (ProM contro PM4Py)

Da `o2c_100k` (781.276 eventi, 6 tipi di evento, 5 di oggetto) due varianti con gli stessi eventi e relazioni: `a480` (480 tipi di evento) e `t27` (27 tipi di oggetto). Mediana (e run) in secondi, processo nuovo a ogni run, solo le run della prova (inizio prima delle 09:00).

| Variante | ProM `oc_pm_discovery` | PM4Py OC-DFG | PM4Py OC-PN |
|---|---|---|---|
| base (6 tipi di evento, 5 di oggetto) | 25,73 (×1,00; run: 25,80, 25,67) | 141,5 (×1,00) | 76,39 (×1,00) |
| `a480` (480 tipi di evento) | 970,3 (×37,71; run: 999,5, 941,1) | 142,2 (×1,00) | 85,75 (×1,12) |
| `t27` (27 tipi di oggetto) | 86,47 (×3,36; run: 89,01, 83,94) | 140,3 (×0,99) | 86,67 (×1,13) |

Struttura dei dataset (`scripts/exp_h2_structure.py`):

| Dataset | Eventi | Tipi di evento | Tipi di oggetto | Relazioni evento-oggetto | Relazioni oggetto-oggetto |
|---|---|---|---|---|---|
| aoe-small-1 | 823 | 87 | 17 | 3.291 | 937 |
| aoe-medium-100 | 188.833 | 482 | 27 | 807.100 | 297.786 |
| p2p | 8.300 | 12 | 6 | 16.827 | 0 |
| hospital | 14.642 | 9 | 8 | 27.605 | 0 |
| hiring | 18.119 | 24 | 6 | 34.908 | 0 |
| order-management | 21.008 | 11 | 6 | 147.463 | 28.391 |
| o2c | 28.278 | 22 | 9 | 55.360 | 0 |
| o2c_10k | 78.052 | 6 | 5 | 205.503 | 25.577 |
| o2c_100k | 781.276 | 6 | 5 | 2.059.511 | 257.071 |

### 13.5 PM4Py in un processo già avviato: oggetto OCEL completo e minimale

`scripts/exp_h3_pm4py_inprocess.py`: in un solo processo si chiama 3 volte la scoperta su un oggetto OCEL completo (`read_ocel2_json`) e su uno minimale (costruito come fa SOUP Studio: senza qualifier e relazioni oggetto-oggetto), nei due ordini. Secondi per chiamata.

| Dataset e ordine | Funzione | Oggetto | Chiamate 1 / 2 / 3 |
|---|---|---|---|
| aoe-medium-100_full-first | ocpn | full | 31,48 / 32,46 / 32,52 |
| aoe-medium-100_full-first | ocpn | minimal | 31,97 / 31,99 / 32,39 |
| aoe-medium-100_minimal-first | ocpn | full | 32,20 / 32,33 / 32,32 |
| aoe-medium-100_minimal-first | ocpn | minimal | 31,50 / 32,28 / 32,32 |
| o2c_100k_full-first | ocpn | full | 74,64 / 78,94 / 78,65 |
| o2c_100k_full-first | ocpn | minimal | 78,69 / 78,14 / 78,07 |
| o2c_100k_minimal-first | ocpn | full | 79,53 / 79,40 / 79,78 |
| o2c_100k_minimal-first | ocpn | minimal | 73,81 / 78,94 / 78,81 |
| o2c_10k_full-first | ocdfg | full | 11,49 / 11,79 / 11,45 |
| o2c_10k_full-first | ocdfg | minimal | 11,69 / 11,96 / 11,84 |
| o2c_10k_full-first | ocpn | full | 5,94 / 5,74 / 5,78 |
| o2c_10k_full-first | ocpn | minimal | 5,43 / 5,70 / 5,76 |
| o2c_10k_minimal-first | ocdfg | full | 11,74 / 11,83 / 11,82 |
| o2c_10k_minimal-first | ocdfg | minimal | 11,28 / 11,80 / 11,77 |
| o2c_10k_minimal-first | ocpn | full | 5,65 / 5,73 / 5,72 |
| o2c_10k_minimal-first | ocpn | minimal | 5,80 / 5,78 / 5,76 |

### 13.6 ProM contro PM4Py: equivalenza del modello e regola di spareggio degli eventi simultanei

Archi dell'OC-DFG (`scripts/prom_vs_pm4py.py`, `results/prom_model/`, dettagli in `results/hyp/h1_detail_*.json`):

| Dataset | Eventi | Archi ProM | Archi PM4Py | Archi solo di ProM / solo di PM4Py | Archi in comune con event_couples diversi | Somma event_couples ProM / PM4Py |
|---|---|---|---|---|---|---|
| o2c_100k | 781.276 | 18 | 18 | 0 / 0 | 0 | 1.480.257 / 1.480.257 |
| o2c_250k | 1.953.220 | 18 | 18 | 0 / 0 | 0 | 3.702.555 / 3.702.555 |
| aoe-medium-100 | 188.833 | 23.094 | 24.471 | 3.607 / 4.984 | 7.509 | 707.191 / 707.183 |
| aoe-small-1 | 823 | 976 | 984 | 163 / 171 | 150 | 3.060 / 3.059 |

Ricostruzione dell'OC-DFG dal file OCEL con due regole di spareggio per gli eventi di uno stesso oggetto con lo stesso timestamp (`scripts/exp_h1_ties.py`): numero di archi con conteggi diversi dal modello dello strumento. ProM ordina per identificativo dell'evento (stringa), PM4Py lascia l'ordine del file.

| Dataset | Oggetti con eventi simultanei | Ordine nel file: diversi da PM4Py | Ordine nel file: diversi da ProM | Id stringa: diversi da PM4Py | Id stringa: diversi da ProM |
|---|---|---|---|---|---|
| aoe-medium-100 | 7.955 / 40.604 | 0 | 16100 | 16100 | 0 |
| aoe-small-1 | 35 / 181 | 0 | 484 | 484 | 0 |
| hiring | 13 / 3.768 | 0 | 0 | 0 | 0 |
| hospital | 16 / 3.688 | 0 | 0 | 0 | 0 |
| o2c | 0 / 8.819 | 0 | 0 | 0 | 0 |
| o2c_10k | 136 / 57.832 | 0 | 0 | 0 | 0 |
| o2c_1k | 11 / 5.868 | 0 | 0 | 0 | 0 |
| o2c_sv_10k | 155 / 40.500 | 0 | 0 | 0 | 0 |
| o2c_sv_1k | 22 / 4.050 | 0 | 0 | 0 | 0 |
| order-management | 94 / 10.840 | 0 | 11 | 11 | 0 |
| p2p | 20 / 4.493 | 0 | 4 | 4 | 0 |

### 13.7 Ordine degli identificativi dei nodi (Memgraph 3.13.2 e Neo4j 5.26)

`scripts/exp_h4_ids.py`: 200.000 nodi creati con un valore progressivo; inversioni = quante volte il valore decresce ordinando per `id(n)`.

| Database | Prova | Inversioni | Nodi |
|---|---|---|---|
| memgraph | T1 UNWIND | 0 | 200.000 |
| memgraph | T2 LOAD CSV | 0 | 200.000 |
| memgraph | T3 ricrea dopo DETACH DELETE (stessa sessione del DB) | 0 | 200.000 |
| memgraph | T4 ricrea dopo cancellazione e riavvio del container | 0 | 200.000 |
| neo4j | T1 UNWIND | 0 | 200.000 |
| neo4j | T2 LOAD CSV | 0 | 200.000 |
| neo4j | T3 ricrea dopo DETACH DELETE (stessa sessione del DB) | 0 | 200.000 |
| neo4j | T4 ricrea dopo cancellazione e riavvio del container | 0 | 200.000 |

### 13.8 Picchi simultanei e swap, SOUP Studio v2.0 su `o2c_250k` (csv, cold)

| Misura | Valore |
|---|---|
| Campioni sincroni | 555 |
| Picco motore (MiB) | 12779,5 |
| Picco Memgraph (MiB) | 6136,8 |
| Somma dei picchi singoli (MiB) | 18916,4 |
| Picco della somma simultanea (MiB) | 14585,9 |
| Swap massimo usato (MiB) | 3719,6 |
| RAM disponibile minima della VM (MiB) | 153,4 |

Fasi della run con campionatore (`bench_20261130-084326-v2-o2c_250k.jsonl`): import 66,04 s; rebuild 72,21 s; ocdfg 628,6 s; ocpn 325,2 s.

Discussione, limiti ed errori di metodo di tutte queste prove: nel testo della tesi.

## Appendice A. OCEAN di SOUP: tempi per singola run (warm)

| Run | import | ocean (API) | TOTAL interno |
|---|---|---|---|
| 1 | 2,12 | 0,93 | 0,50 |
| 2 | 2,21 | 1,04 | 0,58 |
| 3 | 2,21 | 1,17 | 0,67 |
| 4 | 2,27 | 1,32 | 0,78 |
| 5 | 2,27 | 1,44 | 0,89 |

Serie warm con pausa di 150 s tra le run:

| Run | import | ocean (API) | TOTAL interno |
|---|---|---|---|
| 1 | 2,11 | 0,82 | 0,43 |
| 2 | 2,22 | 0,85 | 0,44 |
| 3 | 2,18 | 0,86 | 0,44 |
| 4 | 2,23 | 0,83 | 0,43 |
| 5 | 2,26 | 0,87 | 0,45 |

## Appendice B. Serie con run fallite

| Variante | Dataset | Modo | Run fallite | Errore (inizio) |
|---|---|---|---|---|
| pm4py-stress-ram15856 | o2c_450k | cold | 1 | RAM oltre il limite di 15856 MiB (RSS 16060 MiB), processo fermato dal driver; coda output: PHASE start 0 /  |
| pm4py-stress-ram15856 | o2c_500k | cold | 1 | RAM oltre il limite di 15856 MiB (RSS 15891 MiB), processo fermato dal driver; coda output: PHASE start 0 /  |
| prom-stress-ram15856-xmx24G | o2c_600k | cold | 1 | RAM oltre il limite di 15856 MiB (RSS 15884 MiB), processo fermato dal driver; coda output: eval/tools/prom/lib/jgraph-5.13.0.4.jar / [ProMClassLoader] found in |
| prom-stress-ram15856-xmx24G | o2c_750k | cold | 1 | RAM oltre il limite di 15856 MiB (RSS 16090 MiB), processo fermato dal driver; coda output: eval/tools/prom/lib/jgraph-5.13.0.4.jar / [ProMClassLoader] found in |
| prom-stress-ramnone-xmx16G | o2c_600k | cold | 2 | OutOfMemoryError (JVM); coda output: 24) / 	at java.lang.Thread.run(Thread.java:750) / Caused by: java.lang.OutOfMemoryError: Java heap space / 	at org.processm |
| prom-stress-ramnone-xmx16G | o2c_750k | cold | 1 | OutOfMemoryError (JVM); coda output: ava:16) / 	at com.fasterxml.jackson.databind.ObjectMapper._readMapAndClose(ObjectMapper.java:3789) / 	at com.fasterxml.jack |
| v1 | o2c_sv_100k | cold | 1 | HTTPError: 400 Client Error: BAD REQUEST for url: http://127.0.0.1:18080/api/v2/graph |
| v2-csv-scale300k | o2c_300k | cold | 1 | ConnectionError: ('Connection aborted.', RemoteDisconnected('Remote end closed connection without response')) |
| v2-csv-scale350k | o2c_350k | cold | 1 | ConnectionError: ('Connection aborted.', RemoteDisconnected('Remote end closed connection without response')) |
| v2-csv-scale500k | o2c_500k | cold | 2 | RuntimeError: ekg.load: 500 {"http_status_code":500,"message":"event creation failed. {neo4j_code: Memgraph.TransientError.MemgraphError.MemgraphError} {message |

