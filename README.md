# Banco di prova per SOUP Studio

Script, configurazioni e risultati usati per le misure di prestazioni della tesi *Framework estendibile per l'analisi da Event Knowledge Graph* (Capitolo 5 e Appendice B).
Il banco confronta SOUP (tag `v1.0`), SOUP Studio (tag `v2.0`), PM4Py, ProM e ocean-lib sugli stessi dataset.

## Contenuto

| Percorso | Contenuto |
|---|---|
| `scripts/` | driver delle misure (`bench.py`), generatore dei dataset sintetici, conversioni, prove di scala, verifiche, riepiloghi |
| `scripts/matrix/` | lanci delle serie di misure usate nel capitolo |
| `compose/` | override Docker Compose (nomi dei container) e Neo4j di valutazione |
| `tools/scripts/` | helper Java e script per eseguire ProM da riga di comando |
| `results/tables`, `results/hyp`, `results/stress_limits.json` | tabelle, verifiche delle ipotesi, limiti di scala |
| `results/raw` | righe JSON di ogni serie di misure |
| `results/DOCUMENTO-DATI.md` | riepilogo di tutti i dati, generato da `scripts/make_report.py` |
| `datasets/catalog.json` | catalogo dei dataset pubblici con licenza e provenienza |
| `requirements-*.txt` | versioni delle librerie Python (PM4Py 2.7.17, graphviz 0.21, pandas 2.2.3, numpy 2.2.6) |

## Non inclusi

Non sono in questa cartella, e vanno preparati a parte:

- i cloni di SOUP: i tag `v1.0` e `v2.0` del repository `soup-ocpm/soup` in `versions/soup-v1.0` e `versions/soup-v2.0`; ocean-lib in `versions/ocean-lib`;
- ProM 6.16 (da promtools.org) estratto in `tools/prom`;
- i dataset: i pubblici (CC-BY-4.0, Zenodo, record nel catalogo) in `datasets/raw/` e convertiti con `scripts/prepare_public.py`; i sintetici con `scripts/gen_ocel.py`;
- gli ambienti virtuali (`.venv-bench`, `.venv-pm4py`, `.venv-ocean`) e il file `.env` (si parte da `.env.example`).

## Uso

Gli script sono scritti per Windows con Docker Desktop (WSL2), shell Bash e PowerShell. Le misure del capitolo sono state eseguite con una VM Docker da 16,6 GB di RAM, 4 GB di swap e 32 processori logici.

```
# dataset sintetico (stesso seme e stesso numero di ordini: file identici)
python scripts/gen_ocel.py --orders 10000 --out datasets/synthetic/o2c_10k --seed 42

# stack di SOUP o SOUP Studio (uno alla volta: le porte coincidono)
scripts/stack.sh <v1|v2> <build|up|down|logs|stats>

# una serie di misure; senza --final è una sola run di prova, esclusa dai riepiloghi
.venv-bench/Scripts/python.exe scripts/bench.py --tool <v1|v2|pm4py|prom|ocean> \
    --dataset <nome> [--mode cold|warm] [--runs 5] --final

# riepiloghi e documento dei dati
.venv-bench/Scripts/python.exe scripts/summarize.py
.venv-bench/Scripts/python.exe scripts/make_report.py
```

Le prove di scala usano `scripts/stress.py` e gli orchestratori `pipeline_stress.py` e `pipeline_prom24.py`; le verifiche delle ipotesi sono gli script `exp_h*.py`, `check_graph.py` e `prom_vs_pm4py.py`.
`make_report.py` rimanda ad alcuni appunti interni non pubblicati: il documento dei dati già generato è in `results/DOCUMENTO-DATI.md`.

## Confronto OCEAN su più dimensioni (ocean-lib e SOUP Studio)

Per misurare come scalano l'aggregazione OCEAN di ocean-lib (Neo4j) e quella di SOUP Studio (`ocean_aggregation`, Memgraph) servono dati identici per i due strumenti. `scripts/gen_ocean_scale.py` parte dai CSV di ocean-lib in `versions/ocean-lib/datasets/` e produce, per ogni nome, la cartella per ocean-lib (`datasets/ocean_scale/<nome>/`) e l'OCEL 2.0 JSON per SOUP Studio (`datasets/synthetic/<nome>.json`).

```
# order-management replicato k volte (om_x1 = originale; stessi passi di aggregazione a ogni k)
for k in 1 5 10 25 50; do python scripts/gen_ocean_scale.py --src order-management --factor $k --name om_x$k; done
# p2p di ocean-lib (SAP), convertito in OCEL per SOUP Studio
python scripts/gen_ocean_scale.py --src p2p --factor 1 --name ocean_p2p
```

La copia c-esima aggiunge il suffisso `_r<c>` a eventi, ordini, articoli e pacchi e sposta i timestamp oltre la fine della copia precedente; clienti, dipendenti e prodotti sono condivisi. Il JSON è ricavato dai CSV e non contiene le relazioni oggetto-oggetto, che ocean-lib non legge: il punto `om_x1` non coincide quindi con la serie su `order-management` (OCEL originale).

Prima di ogni serie si controlla il setup (ambienti, cloni, dataset, Docker, container estranei):

```
python scripts/check_setup.py [--with-v2-stack]
```

Le serie si lanciano da `bench.py` (una per strumento e dataset, 5 run):

```
# ocean-lib su Neo4j (avviare eval-neo4j da compose/)
.venv-bench/Scripts/python.exe scripts/bench.py --tool ocean --dataset om_x5 --mode cold --final
# SOUP Studio su Memgraph (stack v2 avviato); --tag ocean come per le serie esistenti
.venv-bench/Scripts/python.exe scripts/bench.py --tool v2 --v2-path oced --tag ocean --dataset om_x5 --mode cold --final
# warm di SOUP Studio con pausa per il garbage collector di Memgraph
.venv-bench/Scripts/python.exe scripts/bench.py --tool v2 --v2-path oced --tag ocean-pausa --dataset om_x5 --mode warm --pause 150 --final
```

Serie complete (5 cold + 5 warm per dataset e per software, ferma al primo fallimento): `scripts/matrix/run_ocean_scala.sh`. Tabella finale (media dei tempi e picco di RAM): `python scripts/tabella_ocean_scala.py`. Prova di rottura, con lo stesso metodo delle altre (scala grossolana crescente fino al primo fallimento, poi bisezione fino a 50.000 ordini di scarto; una copia di `order-management` = 2.000 ordini, quindi `om_x25` = 50.000): `python scripts/pipeline_stress_ocean.py [--tools ocean memgraph neo4j]`.

## Note

- Il driver legge la password di Neo4j da `.env` (`NEO4J_EVAL_PASSWORD`); non va mai inserita nei file.
- `stack.sh ... down` non cancella i volumi.
- Per ogni serie il file in `results/raw` riporta comando, dataset, hardware, versioni e modalità.

## Licenza

Il codice è rilasciato con licenza MIT (file `LICENSE`). I dataset pubblici mantengono la licenza originale (CC-BY-4.0, vedi `datasets/catalog.json`); SOUP, SOUP Studio, PM4Py, ProM e ocean-lib non sono inclusi e hanno le proprie licenze.
