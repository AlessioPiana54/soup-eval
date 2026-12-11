cd "$(dirname "$0")/../.."
PY=.venv-bench/Scripts/python.exe
# Prova di sensibilita': il limite di ocean-lib (fallito a om_x75 con RAM sotto la VM) dipende dallo heap di Neo4j (10 GB, uguale a SOUP Studio) o dalla macchina?
# Una run di prova di om_x75 con heap 13 GB (il massimo che sta nella VM); poi lo heap torna a 10 GB. Parte dopo le diagnostiche di fine serie.
while ! grep -q "DIAGNOSTICA-FINITA" results/diagnostiche_finali.log 2>/dev/null; do sleep 60; done
rialza() {  # rialza <GB>: ricrea eval-neo4j con quello heap e aspetta che risponda
  docker stop eval-neo4j >/dev/null 2>&1
  NEO4J_HEAP_GB=$1 docker compose -p soup-eval-neo4j --env-file .env -f compose/neo4j-community.yaml up -d >/dev/null 2>&1
  PW=$(grep NEO4J_EVAL_PASSWORD .env | cut -d= -f2)
  for i in $(seq 1 100); do docker exec eval-neo4j cypher-shell -u neo4j -p "$PW" "RETURN 1" >/dev/null 2>&1 && break; sleep 3; done
}
rialza 13
echo "### SENSIBILITA heap 13 GB, ocean-lib om_x75 $(date +%H:%M:%S)"
$PY -u scripts/bench.py --tool ocean --dataset om_x75 --mode cold 2>&1 | grep -E '"type": "run"' | cut -c1-1100
rialza 10
docker stop eval-neo4j >/dev/null 2>&1
echo "### SENSIBILITA-FINITA $(date +%H:%M:%S) (heap riportato a 10 GB)"
