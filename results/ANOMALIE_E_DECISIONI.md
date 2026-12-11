# Confronto OCEAN (ocean-lib, SOUP Studio su Memgraph, SOUP Studio su Neo4j): anomalie e decisioni

Registro tenuto durante le misure del 2026-12-10/11. Per ogni anomalia: cosa si è visto, la causa (verificata o ipotesi) e cosa è stato fatto. I dati scartati non sono stati cancellati: stanno in `results/raw_*` con il motivo nel nome.

## Criteri (coerenti con le analisi precedenti)

- **Fallimento di un gradino**: la run termina con errore (memoria esaurita, processo ucciso, timeout) **oppure** il picco di RAM supera quella della VM Docker, **15.856 MiB**. Stesso criterio delle prove di scala di PM4Py, ProM e SOUP Studio. Per i container si usa la somma simultanea dei picchi (`_totale_simultaneo`); se manca, la somma dei picchi per container (stima per eccesso).
- **Prove di scala**: scala grossolana crescente fino al primo fallimento F, poi bisezione tra l'ultimo gradino riuscito L e F fino a F − L ≤ 50.000 ordini, una run cold per gradino. Una copia di `order-management` = 2.000 ordini, quindi 50.000 ordini = `om_x25`.
- **Serie**: 5 run cold e 5 warm per dataset e per software, più una run di riscaldamento scartata nelle warm. Memgraph ha anche la warm con pausa di 150 s tra le run.
- **Setup**: Windows 11 in modalità «Prestazioni ottimali», alimentatore collegato (il banco attende il caricatore prima di ogni run e lo registra), VM Docker da 16,6 GB di RAM, 4 GB di swap, 32 processori logici; Neo4j con heap 10 GB e page cache 2 GB sia per ocean-lib (Community) sia per SOUP Studio (Enterprise); `SOUP_MAX_UPLOAD_MB=2048` su entrambi gli stack di SOUP Studio.

## Anomalie spiegate

1. **Tempi doppi con il portatile a batteria** (ocean-lib su `om_x1`: 4,7 s invece di 2,7 s). *Causa verificata*: stessa run con alimentatore collegato = 2,7 s. Dati messi da parte in `raw_sospesi_batteria`. Il banco ora aspetta il caricatore.
2. **`om_x50` falliva con heap Neo4j a 4 GB** (`MemoryPoolOutOfMemoryError ... dbms.memory.transaction.total.max`, 2,8 GiB). *Causa verificata*: il limite per transazione è il 70% dello heap e ocean-lib carica le entità con un'unica `LOAD CSV`; con heap 8 GB la stessa run completa in 175 s (limite per transazione 5,6 GiB). La RAM del container era 4,7 GiB su 15,5: non era la VM. Soluzione: heap 10 GB (configurazione, non limite di ocean-lib). Serie con 4 GB in `raw_heap4g_ocean`.
3. **Aggregazione di `om_x25` a 15,9 s con heap 4 GB** (contro 43–47 s con 10 GB). *Ipotesi non verificata*: effetto dello stesso limite per transazione sulla fase RELATIONSHIPS. Dati con 4 GB scartati.
4. **Picco di RAM anomalo alla prima run dopo una chiusura brusca di Neo4j** (6.478 MiB contro ~1.100). *Spiegata*: Neo4j rilegge i log delle transazioni dopo un arresto non ordinato; già dalla run 2 il valore rientra. Cella rifatta partendo da un arresto ordinato (`raw_avvio_non_pulito`).
5. **Cancellazione del grafo con `DETACH DELETE` troppo lenta e instabile** (oltre 10 minuti; una run fallita nel solo comando di pulizia). *Misurato*: per un grafo da 1,03 milioni di nodi e 7,6 milioni di relazioni, cancellare prima le relazioni a blocchi da 100.000 richiede circa 11 minuti e poi i nodi 13 s, contro oltre 40 minuti con `DETACH DELETE`. La pulizia incideva anche sul picco di RAM misurato nelle run cold: ora per le cold e per la prima run warm lo store viene azzerato a Neo4j spento. Tutta la serie ocean-lib rifatta (`raw_pulizia_delete`).
6. **Tempo di aggregazione di ocean-lib uguale tra `om_x25` e `om_x50`** (44 s). *Spiegata dai dati per fase*: le due fasi si compensano: TOTAL cresce (19,2 → 26,7 s) e RELATIONSHIPS cala (25,2 → 16,9 s). Il valore a `om_x50` è in controtendenza rispetto alla crescita lineare fino a `om_x25`; probabile cambio di piano di esecuzione di Neo4j (ipotesi da verificare con `PROFILE`).
7. **Warm di `om_x50` di ocean-lib bimodale** (45 s contro 80 s tra una run e l'altra). *Dati per fase*: TOTAL varia poco (28–38 s), mentre RELATIONSHIPS passa da 17–21 s a 43–46 s. Possibili cause: cambio di piano (come al punto 6) o pressione di memoria dell'host (il PC era in «memoria critica»). La cella viene **rifatta a fine serie** con il PC scarico; dati precedenti in `raw_ripetute_pressione_memoria`.
8. **Warm senza pausa di Memgraph che peggiora run dopo run** (esempio `ocean_p2p`: 1,5 → 2,0 s). *Causa nota* (già nel Capitolo 5): gli indici di Memgraph conservano le voci dei nodi cancellati finché il garbage collector non interviene (circa due minuti). Per questo esiste la serie con pausa di 150 s.
9. **HTTP 413 caricando `om_x50` su SOUP Studio per Neo4j**. *Causa verificata*: il limite di upload `SOUP_MAX_UPLOAD_MB` vale 200 MB di default; lo stack Memgraph lo imposta a 2048, quello Neo4j no. Il file pesa 608 MB. Allineato a 2048 MB.
10. **Pilota di SOUP Studio su Neo4j con `om_x50`: HTTP 400 su `/imports`**. *Causa verificata dal messaggio del server*: `Neo4j OCED import failed during DF (obj_products): MemoryPoolOutOfMemoryError ... allocation of an extra 3.0 GiB would use more than the limit 7.0 GiB. Currently using 4.4 GiB. dbms.memory.transaction.total.max threshold reached`. L'importer costruisce le relazioni DF di un tipo di oggetto in una sola transazione; `products` ha pochi oggetti (20) condivisi da tutti gli eventi, quindi la memoria necessaria cresce con gli eventi per oggetto. Non e' un difetto del banco: con heap 10 GB la RAM simultanea dei container e' gia' 15.017 MiB su 15.856 (motore 5.696 + database 12.575, picchi non simultanei), quindi alzare lo heap per far passare la transazione supererebbe la VM e sarebbe comunque un fallimento per il criterio sulla RAM. **Registrato come fallimento di SOUP Studio su Neo4j a `om_x50`**; la scala si ferma al primo fallimento (la serie parte dal pilota fallito, senza fermarsi).

## Dati messi da parte (cartelle in `results/`)

`raw_sospesi_batteria`, `raw_heap4g_ocean`, `raw_modalita_bilanciata`, `raw_avvio_non_pulito`, `raw_pulizia_delete`, `raw_interrotte`, `raw_ripetute_pressione_memoria` (creata alla ripetizione di fine serie).

## Infrastruttura

La serie gira come processo Windows indipendente (creato via WMI), perché Claude Code, a memoria quasi esaurita, chiude i processi in background che gestisce. Gli script sono in `scripts/matrix/` (`run_pilota_e_serie.sh`, `run_ocean_scala.sh`, `run_ripetizioni_finali.sh`) e riprendono saltando le celle già complete (`cella_fatta.py`).

## Coerenza con le serie precedenti (CSV e OCEL, 28-30 novembre)

Confermato dall'utente (2026-12-11): le serie su CSV e OCEL di SOUP, SOUP Studio, PM4Py e ProM erano state eseguite con il portatile alimentato dalla rete e con lo stesso setup di queste misure. Quelle serie non registrano lo stato dell'alimentatore (campo aggiunto il 2026-12-11): la conferma e' quindi dichiarazione dell'autore. Indizio a favore nei dati: l'aggregazione di ocean-lib su `order-management` del 29/11 (2,44 s cold) e' in linea con quella del 2026-12-11 su `om_x1` con alimentatore (2,7 s); con il portatile a batteria i tempi risultavano doppi. Le prove di oggi con e senza la modalita' «Prestazioni ottimali» danno gli stessi tempi (`om_x1` 2,7 / 2,7 s; `om_x5` 9,0 / 9,1 s; `om_x10` 17,3 / 17,5 s): la modalita' di Windows non incide su questi carichi. Validazione incrociata non necessaria.

## Riavvio del PC durante la serie (2026-12-11, 05:43)

- **Cosa è successo**: il PC si è riavviato alle 05:43 e la serie (processo indipendente) è stata interrotta con tutto il resto; Docker non era più attivo. Era in corso la warm di `om_x10` per SOUP Studio su Memgraph; le cold di `om_x10` (5 run) erano già complete.
- **Causa verificata** (registro eventi di Windows): il processo di aggiornamento `MoUsoCoreWorker.exe` ha avviato il riavvio del computer (evento 1074, 05:43:27) per installare l'aggiornamento di sicurezza 2026-12 KB5143579; installazione completata alle 05:44:44. Non è stato un crash né un problema di memoria.
- **Dati**: nessun dato valido perso: la cella interrotta aveva 0 run valide (file vuoto messo in `raw_interrotte`); la serie è ripartita alle 05:48 saltando le celle complete.
- **Verifica del setup dopo il riavvio**: VM Docker di 16.627.433.472 byte e 32 CPU (invariata); modalità «Prestazioni ottimali» e spegnimento schermo a 60 s conservati; alimentatore collegato. Le app chiuse (Teams, overlay NVIDIA, Wallpaper Engine) erano state riaperte da Windows e sono state richiuse.
- **Rischio residuo**: Windows può riavviare di nuovo per altri aggiornamenti. Per prevenirlo servirebbe una modifica ai criteri di Windows Update (riavvio automatico disattivato o aggiornamenti in pausa): il tentativo è stato negato dal sistema di autorizzazioni e non è stato aggirato. In caso di nuovo riavvio il banco riprende saltando le celle complete (`cella_fatta.py`): `scripts/matrix/run_ocean_scala.sh`.

## SOUP Studio su Neo4j Enterprise: aggregazione molto più lenta e RAM del database alta anche su dataset piccoli

- **Cosa si vede** (`ocean_p2p`, 14.671 eventi, cold, prima run): import 18,4 s; chiamata ocean 36,2 s (TOTAL interno 34,5 s); picco RAM del database 9.578 MiB; motore 119 MiB. Stesso dataset: ocean-lib su Neo4j Community 1,7 s di aggregazione e circa 1,1 GiB; SOUP Studio su Memgraph 0,8 s di chiamata ocean e circa 150 MiB.
- **Verificato**: heap effettivo di Neo4j Enterprise 10 GiB (`server.memory.heap.max_size`, `initial_size` non impostato); stesso limite delle altre serie su Neo4j, quindi non è un errore di configurazione.
- **Ipotesi non verificate** (diagnosi prevista a fine serie, a database fermo, per non alterare le misure): (a) il grafo OCED creato dal ponte su Neo4j non ha gli indici che ocean-lib crea in `init_ekg` (`first_load`), quindi le query OCEAN fanno scansioni complete: spiegherebbe sia il tempo (20 volte quello di ocean-lib sullo stesso motore) sia l'uso di memoria; (b) la JVM con heap massimo 10 GiB e iniziale non fissato cresce fino al massimo sotto un carico di allocazioni elevato, quindi il picco di RAM del database segue lo heap e non la dimensione dei dati. Verifica prevista: `SHOW INDEXES` sul database del dataset e confronto del piano di una query dell'aggregazione.
- **Effetto sulle misure**: nessuno sulla validità; il comportamento fa parte del risultato di SOUP Studio su Neo4j. Conta per il crash test: con RAM del database già a 9,6 GiB su un dataset minuscolo, il limite dei 15.856 MiB si raggiunge a dimensioni molto minori che per Memgraph.

## Crash test: SOUP Studio su Memgraph a `om_x100` (200.000 ordini): HTTP 413 «exceeds max_body of 1073741824» (generated by waitress)

- **Cosa si vede**: il caricamento di `om_x100.json` (1.218 MB) viene rifiutato subito, con RAM dei container a 243 MiB. Il gradino precedente, `om_x75` (913 MB), è riuscito in 345,1 s con RAM totale **14.936 MiB** (motore 8.876, database 11.131 come picchi singoli), cioè 920 MiB sotto il limite di 15.856.
- **Causa verificata**: il server web di SOUP Studio è waitress (`soup-server/wsgi.py`: `serve(app, host, port, threads)`), che rifiuta richieste con corpo oltre il suo `max_request_body_size`, 1 GiB di default. Il valore non è impostabile da ambiente e contrasta con `SOUP_MAX_UPLOAD_MB=2048` documentato nello stack: un file OCEL oltre 1 GiB non è importabile da API nella versione 2.0. Non è un problema di RAM né di configurazione del banco.
- **Il limite di RAM avrebbe comunque fermato la scala?** Stima, non misura: i picchi totali dei container crescono con la dimensione (`om_x25` 5,5 GiB, `om_x50` 10,5 GiB, `om_x75` 14,9 GiB); a `om_x100` il totale supererebbe di molto i 15.856 MiB. Il fallimento per RAM cadrebbe quindi nello stesso intervallo (tra `om_x75` e `om_x100`).
- **Decisione**: il gradino si registra come fallito (causa: limite di caricamento di 1 GiB); limite di SOUP Studio su Memgraph: **ultimo ok 150.000 ordini, primo fallito 200.000, scarto 50.000** (come da metodo). Nel testo vanno dichiarate entrambe le cose: l'interruzione è causata dal limite del file e, per la RAM, con 14,9 GiB a 150.000 ordini il margine residuo è del 6%.
- **Verifica possibile** (non eseguita: modifica del software sotto test): ricostruire l'immagine con `max_request_body_size` più alto e rilanciare `om_x100` per misurare la RAM reale.

## Crash test: limiti trovati (scarto 50.000 ordini, `results/stress_limits_ocean.json`)

| Strumento | Ultimo ok | Primo fallito | Causa |
|---|---|---|---|
| ocean-lib (Neo4j Community, heap 10 GB) | 100.000 ordini (`om_x50`) | 150.000 (`om_x75`) | errore di Neo4j con RAM del container a 10,9 GiB (**sotto** il limite della VM): causa da confermare con la diagnostica di fine serie |
| SOUP Studio (Memgraph) | 150.000 (`om_x75`) | 200.000 (`om_x100`) | limite di upload di waitress (1 GiB); RAM già a 14,9 GiB a `om_x75` |
| SOUP Studio (Neo4j Enterprise, heap 10 GB) | 50.000 (`om_x25`) | 100.000 (`om_x50`) | memoria per transazione di Neo4j esaurita nell'import OCED (fase DF su `obj_products`); RAM totale 14,9 GiB, vicino al tetto della VM |

**Dubbio aperto** (da chiudere con la prova di sensibilità): ocean-lib fallisce a `om_x75` con la RAM sotto il limite della VM, e SOUP Studio su Neo4j fallisce vicino al tetto. Con lo stesso heap da 10 GB (uguale per i due, scelta di equità) il limite di ocean-lib potrebbe quindi essere un limite di configurazione di Neo4j e non della macchina. Prova prevista a fine serie, dopo la diagnostica: una run di prova di `om_x75` con heap 13 GB (il massimo che sta nella VM da 15,5 GiB); lo heap torna poi a 10 GB (`compose/neo4j-community.yaml` ha `NEO4J_HEAP_GB` con valore predefinito 10). Esito in `results/sensibilita_heap.log`.

## Esito della ripetizione della warm di `om_x50` per ocean-lib (anomalia 7)

La cella è stata rifatta il 2026-12-11 (dalle 09:46) con il PC scarico (app chiuse, RAM libera ampia, nessun avviso di memoria): le 5 run warm hanno dato 43,7 / 43,8 / 44,6 / 45,6 / 44,3 s di aggregazione (RAM di Neo4j 13.363–13.957 MiB), **tutte nella fascia veloce**. L'oscillazione tra 45 s e 80 s della prima misura non si è ripresentata, quindi la causa più probabile era la pressione di memoria dell'host (il PC era in stato di memoria critica quando fu eseguita). I dati della prima misura restano in `raw_ripetute_pressione_memoria`, esclusi dalle tabelle; per le tabelle valgono i dati della ripetizione.

## Diagnostica del fallimento di ocean-lib a `om_x75` (150.000 ordini)

- **Causa verificata** (ripetuta il 2026-12-11 con il banco che registra l'eccezione completa, heap letto dal server 10 GiB): `neo4j.exceptions.TransientError: Neo.TransientError.General.MemoryPoolOutOfMemoryError: The allocation of an extra 310.8 MiB would use more than the limit 7.0 GiB. Currently using 6.7 GiB. dbms.memory.transaction.total.max threshold reached`.
- **Lettura**: è lo stesso meccanismo visto con heap 4 GB a `om_x50` e nell'import di SOUP Studio su Neo4j: il tetto di memoria per transazione di Neo4j è il 70% dello heap (7,0 GiB con 10 GiB). Il container era a 11,0 GiB, **sotto** il limite della VM (15.856 MiB): per ocean-lib il fallimento a `om_x75` è quindi un limite legato alla configurazione dello heap uguale per i due strumenti su Neo4j, non alla RAM della macchina. Il limite 100.000 / 150.000 ordini va dichiarato con questa precisazione (heap 10 GB).
- **Prova di sensibilità** (heap 13 GB, in corso): serve a capire dove cadrebbe il limite di ocean-lib se fosse la macchina a fermarlo.

## Prova di sensibilità dello heap per ocean-lib (2026-12-11, run di prova, escluse dalle tabelle)

Domanda: il limite di ocean-lib (heap 10 GB: ultimo ok 100.000 ordini, primo fallito 150.000) dipende dalla configurazione o dalla macchina? Prove con heap 13 GB, il massimo che sta nella VM da 15,5 GiB (13 GB di heap + 2 GB di page cache), una run cold ciascuna:

| Dataset (ordini) | Heap | Esito | RAM del container | Limite per transazione |
|---|---|---|---|---|
| `om_x75` (150.000) | 10 GB | fallito (`MemoryPoolOutOfMemoryError`, in uso 6,7 su 7,0 GiB) | 11.049 MiB | 7,0 GiB |
| `om_x75` (150.000) | 13 GB | **riuscito** (75,0 s) | 14.981 MiB (94,5% del limite della VM) | 9,1 GiB |
| `om_x100` (200.000) | 13 GB | fallito (`MemoryPoolOutOfMemoryError`, in uso 9,1 su 9,1 GiB) | 14.193 MiB | 9,1 GiB |

**Risposta**: il limite di ocean-lib dipende dallo heap (il tetto di memoria per transazione di Neo4j è il 70% dello heap e ocean-lib carica le entità con una sola transazione), non dalla RAM libera della macchina: a 10 GB cade tra 100.000 e 150.000 ordini; portando lo heap al massimo che la VM può contenere (13 GB) si arriva a 150.000 ordini riusciti e 200.000 falliti. **Con la configurazione massima possibile sulla VM il limite di ocean-lib è quindi 150.000 ordini ok / 200.000 falliti**, lo stesso intervallo di SOUP Studio su Memgraph; a parità di heap 10 GB con SOUP Studio su Neo4j (50.000 ok / 100.000 falliti) ocean-lib regge il doppio dell'import. Lo heap è stato riportato a 10 GB (`compose/neo4j-community.yaml`, `NEO4J_HEAP_GB` predefinito 10).

## Dubbio rimasto aperto: prima run cold di SOUP Studio su Neo4j con `ocean_p2p`

La prima run cold (54,6 s, database a 9.578 MiB) è molto diversa dalle altre quattro (21,5–36,4 s, 3,4–3,8 GiB). *Ipotesi non verificata*: effetto di prima creazione dei dati dello stack Neo4j Enterprise (volume nuovo, avvio iniziale). La run è inclusa nelle medie della cella (tempo medio 36,6 s; RAM del database 4.853 MiB in media): senza di essa i valori scenderebbero (circa 32 s e 3,7 GiB). Non è stata rifatta per non cambiare il setup dopo il ripristino della modalità di alimentazione; se serve, si rilancia la cella con `scripts/matrix/run_ocean_scala.sh` dopo aver messo da parte il file della cella.

---

# Verifica delle ipotesi non confermate (2026-12-11, dopo le serie)

Prove, script e uscite: `scripts/verifica_ipotesi/` e `results/hyp/ocean_verifica/` (più `results/hyp/piano_events_*.txt`). Macchina in «Prestazioni ottimali», alimentatore collegato, container hackhub fermi.

## V1. ocean-lib a `om_x50`: il grafo è INCOMPLETO. Rettifica dei punti 6 e 7 e del limite di ocean-lib
- **Ipotesi del testo** («il calo di RELATIONSHIPS tra `om_x25` e `om_x50` dipende da un piano di esecuzione diverso»): **SMENTITA**. I piani di `generate_df_c_q` e `generate_corr_c_q` (EXPLAIN su entrambi i grafi) hanno la stessa struttura a 525.200 e 1.050.400 eventi (`piani_om_x25.json`, `piani_om_x50.json`).
- **Causa vera**: in `ocean_lib/aggregation/init_ekg.py`, `create_rels` cattura qualunque eccezione, la stampa e prosegue. A `om_x50` (heap 10 GB, tetto per transazione 7,0 GiB) due query falliscono con `MemoryPoolOutOfMemoryError` ma `main.py` termina con esito 0: mancano **tutte le CORR degli `items` e tutte le DF dei `products`** (CORR 4.322.500 invece di 7.369.250; DF 1.431.217 invece di ~6.829.800). A `om_x25` il grafo è completo (CORR 3.684.625 = 25 x 147.385; DF 3.414.897, identici a SOUP Studio su Memgraph). La fase RELATIONSHIPS «cala» perché ha meno lavoro.
- **Conseguenze**: i tempi di ocean-lib a `om_x50` (cold e warm, anche il warm bimodale del punto 7) NON sono validi: la run è classificata come fallita (grafo incompleto). Il limite di ocean-lib con heap 10 GB passa da 100.000/150.000 a **50.000/100.000 ordini** (scarto già 50.000, nessuna bisezione ulteriore).
- **Heap 13 GB (tetto 9,1 GiB)**: `om_x50` ancora incompleto (manca la DF dei `products`); `om_x75` incompleto (mancano CORR degli `items` e DF dei `products`). La run «150.000 ordini in 75,0 s, 14.981 MiB» della prova di sensibilità è su un grafo incompleto: **non è un gradino riuscito**. Alzare lo heap non sposta il limite fra 50.000 e 100.000 ordini.
- Nota di metodo: il criterio «errore o RAM > 15.856 MiB» non rilevava gli errori che ocean-lib inghiotte. Criterio corretto per ocean-lib: errore OPPURE grafo incompleto (conteggi CORR/DF per tipo).

## V2. SOUP Studio su Memgraph: grafi completi
Import OCEL->OCED con conteggi per tipo (`memgraph_conta_relazioni.out`, `memgraph_om_x75_...out`): CORR = 147.385 x k esatto per k = 1, 25, 50, 75; DF 136.545 / 3.414.897 / 6.829.847 / 10.244.797 (lineare, scarto < 0,05%). Nessuna perdita fino a 150.000 ordini.

## V3. SOUP Studio su Memgraph a 200.000 ordini: il fallimento è di MEMORIA, non solo del tetto di upload
Con il solo `wsgi.py` montato con `max_request_body_size = 8 GiB` (`compose/v2.verifica_upload.override.yaml`, solo per questa prova; il sorgente di SOUP Studio non è toccato), la run cold di `om_x100` (tag `verificaupload`, `results/raw/bench_20261211-151825-v2-om_x100.jsonl`) cade dopo circa 4,5 minuti nella fase `loading` dell'import OCED: Docker registra l'evento `oom` sul container `eval-v2-engine`, il motore si riavvia, il client riceve `RemoteDisconnected`. Picchi campionati: motore 11.806 MiB, database 8.197 MiB, somma simultanea 14.901 MiB (il picco reale è oltre il campionamento). L'HTTP 413 della serie ufficiale a 200.000 ordini anticipa quindi un fallimento che sarebbe comunque di memoria. La stima del testo («probabilmente supererebbe la soglia») è ora una misura.

## V4. SOUP Studio su Neo4j lento sui log piccoli: CAUSA TROVATA (statistiche non aggiornate dopo l'import -> piano a join annidati)
- Tutto l'eccesso è nel passo `EVENTS` (13–26 s su `om_x1` contro 0,98 s su `om_x5`; gli altri passi costano centesimi di secondo) (`neo4j_tempi_per_passo.py`).
- Con una pausa di 90 s fra importazione e aggregazione il tempo di aggregazione scende da 27,6 e 42,8 s a 1,6 e 2,0 s (`neo4j_pausa_import_aggregazione.out`).
- `PROFILE` del passo `EVENTS` subito dopo i tre passi sulle entità: **senza pausa** 31,4 s e 401 milioni di accessi al database, piano con `Apply` (una ricerca per evento) e `NodeHashJoin` con stima 0 righe sulle ricerche `Entity(Type)`; **con pausa di 90 s** 0,64 s e 6,5 milioni di accessi, piano con `NodeLeftOuterHashJoin` (`results/hyp/piano_events_senza_pausa.txt`, `piano_events_con_pausa.txt`).
- Quindi: sul database appena creato le statistiche non contano ancora le classi e le relazioni `OBS` create dai primi passi; Neo4j sceglie un piano a join annidati e lo mantiene finché non ripianifica. La variabilità fra run (13–43 s su `om_x1`, prima run di `ocean_p2p` a 54,6 s) è coerente con il momento in cui avviene la ripianificazione, non con altro. Indici: tutti ONLINE subito dopo l'import, nessuna transazione attiva (non è la costruzione degli indici: l'ipotesi (a) del punto 5 resta smentita).
- `om_x5` e oltre: l'import dura 22 s e oltre, la ripianificazione è già avvenuta.

## Stato lasciato sul PC
Eseguiti: Neo4j `eval-neo4j` creato con heap 13 GB (ricreato per la prova, poi fermato); stack `eval-v2n-*` acceso; `compose/v2.verifica_upload.override.yaml` e `compose/verifica_upload/wsgi.py` aggiunti. Vedi `RIPRISTINO_DA_FARE.md`.
