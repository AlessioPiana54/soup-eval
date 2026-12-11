cd "$(dirname "$0")/../.."
PY=.venv-bench/Scripts/python.exe
# Prova pilota su om_x50 (una run di prova per SOUP Studio su Memgraph e su Neo4j Enterprise), poi la serie completa.
# Se un pilota fallisce lo script si ferma: un difetto del banco va corretto prima di ore di misure.
stop_tutto() { docker stop eval-neo4j >/dev/null 2>&1; ./scripts/stack.sh v2 down >/dev/null 2>&1; ./scripts/stack.sh v2n down >/dev/null 2>&1; }
ultimo_ok() { f=$(ls -t results/raw/bench_*.jsonl | head -1); grep -q '"ok": true' "$f" && ! grep -q '"ok": false' "$f"; }

stop_tutto
if [ "$1" != "solo-neo4j" ]; then
echo "### PILOTA SOUP Studio/Memgraph om_x50 $(date +%H:%M:%S)"
$PY -u scripts/bench.py --tool v2 --v2-path oced --tag ocean --dataset om_x50 --mode cold
ultimo_ok || { echo "### PILOTA-FALLITO Memgraph $(date +%H:%M:%S): serie NON avviata"; stop_tutto; exit 1; }
stop_tutto
fi
echo "### PILOTA SOUP Studio/Neo4j om_x50 $(date +%H:%M:%S)"
$PY -u scripts/bench.py --tool v2 --v2-path oced --backend neo4j --tag ocean --dataset om_x50 --mode cold
ultimo_ok || { echo "### PILOTA-FALLITO Neo4j $(date +%H:%M:%S): serie NON avviata"; stop_tutto; exit 1; }
stop_tutto
echo "### PILOTA-OK $(date +%H:%M:%S): parte la serie completa"
exec bash scripts/matrix/run_ocean_scala.sh
