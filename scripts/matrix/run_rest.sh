cd "$(dirname "$0")/../.."
PY=.venv-bench/Scripts/python.exe
failed() { f=$(ls -t results/raw/bench_*.jsonl | head -1); grep -q '"ok": false' "$f"; }
one() {  # one <tool> <dataset> [extra...]
  tool=$1; ds=$2; shift 2
  echo "### $tool $ds $(date +%H:%M:%S)"
  $PY -u scripts/bench.py --tool $tool --dataset $ds --mode cold --runs 5 --final "$@" || return 1
  if failed; then echo "FALLIMENTO $tool $ds"; return 1; fi
}
ladder() { tool=$1; shift; ex=$1; shift; for ds in "$@"; do one $tool $ds $ex || { echo "STOP ladder $tool a $ds"; break; }; done; }
run_tool() {  # run_tool <tool> <extra args>
  tool=$1; ex=$2
  ladder $tool "$ex" o2c_sv_1k o2c_sv_10k o2c_sv_100k
  ladder $tool "$ex" o2c_1k o2c_10k o2c_100k
  for ds in aoe-small-1 p2p hospital hiring order-management o2c aoe-medium-100; do one $tool $ds $ex || echo "dataset $ds $tool fallito, proseguo"; done
}
run_tool pm4py ""
run_tool prom "--prom-xmx 16G"
# ocean-lib standalone: Neo4j ricreato senza mem_limit (config compose cambiata), poi cold e warm su order-management
docker compose -p soup-eval-neo4j --env-file .env -f compose/neo4j-community.yaml up -d
sleep 30
for mode in cold warm; do
  echo "### ocean order-management $mode $(date +%H:%M:%S)"
  $PY -u scripts/bench.py --tool ocean --dataset order-management --mode $mode --runs 5 --final
done
docker stop eval-neo4j
echo REST_DONE
