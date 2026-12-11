cd "$(dirname "$0")/../.."
PY=.venv-bench/Scripts/python.exe
LOG=results/diagnostiche_finali.log
# Diagnostiche di fine serie: si eseguono quando serie, crash test e ripetizione della warm di om_x50 sono finiti, con il PC scarico.
# 1) ocean-lib su om_x75 (primo gradino fallito del crash test, con RAM sotto il limite): una run di prova che registra l'eccezione completa.
while ! grep -q -E "RIPETIZIONE-FINITA|pilota fallito" results/ripetizioni_finali.log 2>/dev/null; do sleep 60; done
docker stop eval-neo4j eval-v2-engine eval-v2-database eval-v2-app eval-v2-lab eval-v2n-engine eval-v2n-database >/dev/null 2>&1
echo "### DIAGNOSTICA ocean-lib om_x75 $(date +%H:%M:%S)"
$PY -u scripts/bench.py --tool ocean --dataset om_x75 --mode cold 2>&1 | grep -E '"type": "run"' | cut -c1-900
docker stop eval-neo4j >/dev/null 2>&1
echo "### DIAGNOSTICA-FINITA $(date +%H:%M:%S)"
