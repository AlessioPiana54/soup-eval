cd "$(dirname "$0")/../.."
PY=.venv-bench/Scripts/python.exe
LOG=results/serie_indipendente.log
# Ripetizioni di fine serie: celle misurate mentre il PC era sotto pressione di memoria (avviso di memoria critica del 2026-12-11).
# Parte solo quando la serie principale e il crash test sono finiti (OCEAN_SCALA_DONE nel log); se il pilota e' fallito non fa nulla.
while ! grep -q -E "OCEAN_SCALA_DONE|PILOTA-FALLITO" "$LOG" 2>/dev/null; do sleep 60; done
grep -q "PILOTA-FALLITO" "$LOG" && { echo "pilota fallito: nessuna ripetizione"; exit 1; }
# aspetta che i processi della serie siano davvero chiusi
while powershell -NoProfile -Command "if (Get-CimInstance Win32_Process | Where-Object { \$_.CommandLine -match 'run_ocean_scala|run_pilota_e_serie|pipeline_stress_ocean' -and \$_.Name -match 'bash|python' -and \$_.CommandLine -notmatch 'Get-CimInstance|run_ripetizioni_finali' }) { exit 0 } else { exit 1 }" >/dev/null 2>&1; do sleep 30; done
echo "### RIPETIZIONE warm om_x50 ocean-lib: dati vecchi messi da parte $(date +%H:%M:%S)"
$PY - <<'EOF'
import glob, json, shutil, os
os.makedirs('results/raw_ripetute_pressione_memoria', exist_ok=True)
for f in sorted(glob.glob('results/raw/bench_*-ocean-om_x50.jsonl')):
    L = [json.loads(x) for x in open(f, encoding='utf-8') if x.strip()]
    if L and not L[0].get('dry_run') and L[0]['mode'] == 'warm' and L[0]['variant'] == 'ocean':
        shutil.move(f, 'results/raw_ripetute_pressione_memoria/' + os.path.basename(f)); print('messo da parte', os.path.basename(f))
EOF
docker stop eval-neo4j eval-v2-engine eval-v2-database eval-v2-app eval-v2-lab eval-v2n-engine eval-v2n-database >/dev/null 2>&1
$PY -u scripts/bench.py --tool ocean --dataset om_x50 --mode warm --runs 5 --final
$PY scripts/tabella_ocean_scala.py > /dev/null
docker stop eval-neo4j >/dev/null 2>&1
echo "### RIPETIZIONE-FINITA $(date +%H:%M:%S)"
