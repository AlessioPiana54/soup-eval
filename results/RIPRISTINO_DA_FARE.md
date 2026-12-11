# Cose cambiate sul PC per le misure e da rimettere in ordine a fine lavoro

Autorizzazione dell'utente (2026-12-11): fare quanto serve per portare a termine le misure, a patto di rimettere in ordine alla fine.
Regola: a serie e crash test finiti (marcatori `OCEAN_SCALA_DONE` in `serie_indipendente.log` e `RIPETIZIONE-FINITA` in `ripetizioni_finali.log`) si esegue questo elenco. Valori originali letti prima di ogni modifica.

| # | Cosa è stato cambiato | Valore originale | Come si ripristina |
|---|---|---|---|
| 1 | Attività pianificata di ripresa dopo un riavvio (`SOUP-eval-ripresa-dopo-riavvio`, all'accesso, senza permessi elevati) | non esisteva | `Unregister-ScheduledTask -TaskName 'SOUP-eval-ripresa-dopo-riavvio' -Confirm:$false` |
| 2 | Spegnimento schermo con alimentatore | mai (0) | `powercfg /change monitor-timeout-ac 0` |
| 3 | Modalità di alimentazione di Windows 11: «Prestazioni ottimali» (`ded574b5-45a0-4f42-8737-46345c09c238`) | nessun overlay (valore assente: predefinita) | `powercfg /overlaysetactive OVERLAY_SCHEME_NONE` |
| 4 | Container dell'utente fermati con `docker stop` per liberare la macchina (`hackhub-frontend`, `hackhub-backend`, `hackhub-postgres`; erano in esecuzione all'inizio) | in esecuzione | `docker start hackhub-postgres hackhub-backend hackhub-frontend` |
| 5 | App chiuse con il permesso dell'utente: Wallpaper Engine, overlay NVIDIA e Intel, Teams, WhatsApp | aperte | si riaprono da sole al prossimo accesso (o a mano) |
| 6 | Docker: container `eval-neo4j`, `eval-v2-*`, `eval-v2n-*` (progetti `soup-eval-neo4j`, `soup-eval-v2`, `soup-eval-v2n`) e volumi relativi; immagine `neo4j:5.26-enterprise` con licenza di valutazione accettata nel file compose | non esistevano | container: `scripts/stack.sh v2 down`, `scripts/stack.sh v2n down`, `docker stop eval-neo4j`; volumi: `docker volume rm soup-eval-neo4j_neo4j-eval-data soup-eval-v2n_neo4j-v2n-data` (solo se non servono più) |
| 7 | Processi indipendenti della serie (creati via WMI) | n/a | a fine serie si chiudono da soli |

## Non modificato (tentativo negato dal sistema di autorizzazioni, non aggirato)
- Criteri di Windows Update (riavvio automatico, pausa aggiornamenti): non sono stati toccati. Windows ha riavviato il PC alle 05:43 del 2026-12-11 per un aggiornamento. Rischio gestito con la ripresa automatica (punto 1).

## File e dati prodotti (non da cancellare: servono a riprodurre le misure)
- `datasets/ocean_scale/`, `datasets/synthetic/om_x*.json` e `ocean_p2p.json` (fino a 608 MB; rigenerabili con `scripts/gen_ocean_scale.py`), `ocean-run/`.
- `results/raw_*` (serie scartate, ognuna con il motivo nel nome), `results/ANOMALIE_E_DECISIONI.md`, `results/tables/ocean_*`.
- Codice nuovo o modificato, da committare nel repo `soup-eval-release`: `scripts/gen_ocean_scale.py`, `scripts/check_setup.py`, `scripts/tabella_ocean_scala.py`, `scripts/pipeline_stress_ocean.py`, `scripts/cella_fatta.py`, `scripts/pulisci_parziali.py`, `scripts/ripresa_dopo_riavvio.ps1`, `scripts/monitor_runs.py`, `scripts/salva_tabelle_ocean.sh`, `scripts/matrix/run_ocean_scala.sh`, `scripts/matrix/run_pilota_e_serie.sh`, `scripts/matrix/run_ripetizioni_finali.sh`, `scripts/bench.py`, `scripts/stack.sh`, `compose/v2n.override.yaml`, `compose/neo4j-community.yaml`, `README.md`, `.gitignore`, `results/ANOMALIE_E_DECISIONI.md`, `results/RIPRISTINO_DA_FARE.md`.

## Ripristino eseguito (2026-12-11, a serie e crash test finiti)

- Attività pianificata `SOUP-eval-ripresa-dopo-riavvio`: **rimossa**.
- Spegnimento schermo con alimentatore: **0 (mai)**, come prima.
- Modalità di alimentazione: **predefinita** (overlay azzerato), come prima.
- Container `hackhub-postgres`, `hackhub-backend`, `hackhub-frontend`: **riavviati**.
- Container `eval-*` fermi; Docker Desktop lasciato acceso; volumi e immagine `neo4j:5.26-enterprise` conservati (rimuoverli con i comandi in tabella solo se non servono più).
- Nessun processo del banco in esecuzione. App chiuse (Wallpaper Engine, Teams, WhatsApp, overlay NVIDIA/Intel) da riaprire a piacere.
- Non modificati: i criteri di Windows Update (tentativo negato dai permessi).
- Tabelle, dati grezzi (anche quelli scartati, con il motivo nel nome della cartella) e registro delle anomalie copiati in `soup-eval-release/results/`; `tab_ocean_scala.tex` e `tab_ocean_stress.tex` copiati in `Tesi_Pianaroli/Immagini/Immagini_5-Performance/`.

## Verifica delle ipotesi non confermate (2026-12-11, seconda tornata)
Autorizzazione dell'utente: impostare Windows e Docker come nelle misure e procedere. Alimentatore collegato (stato batteria 2).
| # | Cosa è stato cambiato | Come si ripristina |
|---|---|---|
| 1 | Modalità di alimentazione «Prestazioni ottimali» | `powercfg /overlaysetactive OVERLAY_SCHEME_NONE` |
| 2 | Spegnimento schermo con alimentatore: 0 (mai); sospensione con alimentatore: 0 (mai; valore precedente non letto, di solito 0 sui desktop) | `powercfg /change monitor-timeout-ac <minuti>`; `powercfg /change standby-timeout-ac <minuti>` |
| 3 | Fermati `hackhub-frontend`, `hackhub-backend`, `hackhub-postgres`; chiusi Wallpaper Engine, WhatsApp, overlay NVIDIA e Intel | `docker start hackhub-postgres hackhub-backend hackhub-frontend`; app da riaprire |
| 4 | Acceso `eval-neo4j` (progetto `soup-eval-neo4j`); creati `compose/v2.verifica_upload.override.yaml` e `compose/verifica_upload/wsgi.py` (solo per la verifica del limite di caricamento, max_request_body_size 8 GiB) | `docker stop eval-neo4j`; `scripts/stack.sh v2 down` |

### Aggiornamento a fine verifica (2026-12-11)
- Stack `eval-v2n-*` e `eval-v2-*`: **fermati** (`stack.sh ... down`). `eval-neo4j`: fermo; è stato ricreato con heap di 13 GB per la prova di sensibilità: per le misure ufficiali ricrearlo con `docker compose -p soup-eval-neo4j --env-file .env -f compose/neo4j-community.yaml up -d --force-recreate` (heap 10 GB di default).
- Il container `eval-v2-engine` è stato ucciso per memoria (evento `oom`) durante la prova a 200.000 ordini: previsto, nessun danno ai dati.
- Impostazioni di Windows (modalità «Prestazioni ottimali», schermo e sospensione con alimentatore a 0), container hackhub fermi e app chiuse: **ancora da ripristinare** con i comandi della tabella sopra («seconda tornata»).
- Disco: dopo le prove restano circa 9,5 GB liberi su C:; i dataset grandi (`datasets/synthetic/om_x75.json`, `om_x100.json`, `datasets/ocean_scale/*`) si rigenerano con `scripts/gen_ocean_scale.py`.
