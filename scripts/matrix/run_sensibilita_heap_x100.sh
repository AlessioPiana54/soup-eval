cd "$(dirname "$0")/../.."
PY=.venv-bench/Scripts/python.exe
# Seguito della prova di sensibilita': con heap 13 GB ocean-lib passa om_x75 (RAM 14.981 MiB). Gradino successivo: om_x100 (200.000 ordini).
while ! grep -q "SENSIBILITA-FINITA" results/sensibilita_heap.log 2>/dev/null; do sleep 30; done
rialza() {
  docker stop eval-neo4j >/dev/null 2>&1
  NEO4J_HEAP_GB=$1 docker compose -p soup-eval-neo4j --env-file .env -f compose/neo4j-community.yaml up -d >/dev/null 2>&1
  PW=$(grep NEO4J_EVAL_PASSWORD .env | cut -d= -f2)
  for i in $(seq 1 100); do docker exec eval-neo4j cypher-shell -u neo4j -p "$PW" "RETURN 1" >/dev/null 2>&1 && break; sleep 3; done
}
rialza 13
echo "### SENSIBILITA heap 13 GB, ocean-lib om_x100 $(date +%H:%M:%S)"
$PY -u scripts/bench.py --tool ocean --dataset om_x100 --mode cold 2>&1 | grep -E '"type": "run"' | cut -c1-1100
rialza 10
docker stop eval-neo4j >/dev/null 2>&1
echo "### SENSIBILITA-X100-FINITA $(date +%H:%M:%S) (heap riportato a 10 GB)"
