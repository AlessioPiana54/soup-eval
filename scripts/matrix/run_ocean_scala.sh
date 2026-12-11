cd "$(dirname "$0")/../.."
PY=.venv-bench/Scripts/python.exe
LADDER="om_x1 om_x5 om_x10 om_x25 om_x50"   # scala: si ferma al primo fallimento
failed() { f=$(ls -t results/raw/bench_*.jsonl | head -1); grep -q '"ok": false' "$f"; }
stop_tutto() { docker stop eval-neo4j >/dev/null 2>&1; ./scripts/stack.sh v2 down >/dev/null 2>&1; ./scripts/stack.sh v2n down >/dev/null 2>&1; }

# cella <etichetta> <variante cold/warm: "variante"> <dataset> <modo> <argomenti di bench.py>: 5 run (+1 di riscaldamento se warm).
# Salta le celle gia' complete (ripresa dopo un'interruzione); ritorna 1 se la cella e' fallita.
cella() {
  nome=$1; var=$2; ds=$3; mode=$4; shift 4
  $PY scripts/cella_fatta.py "$var" $ds $mode; st=$?
  [ $st -eq 10 ] && { echo "### salto (gia' fatta) $nome $ds $mode"; return 0; }
  [ $st -eq 11 ] && { echo "### salto (gia' fallita) $nome $ds $mode"; return 1; }
  echo "### $nome $ds $mode $(date +%H:%M:%S)"
  $PY -u scripts/bench.py "$@" --dataset $ds --mode $mode --runs 5 --final || return 1
  if failed; then echo "FALLIMENTO $nome $ds $mode"; return 1; fi
}
# software <etichetta> <variante> <argomenti>: prima ocean_p2p (indipendente dalla scala), poi la scala om_x* fino al primo fallimento
software() {
  nome=$1; var=$2; shift 2
  for mode in cold warm; do cella "$nome" $var ocean_p2p $mode "$@" || break; done
  for ds in $LADDER; do
    for mode in cold warm; do cella "$nome" $var $ds $mode "$@" || { echo "STOP scala $nome a $ds"; break 2; }; done
  done
}

# 1) ocean-lib su Neo4j Community (heap 10 GB)
stop_tutto
software "ocean-lib/Neo4j" ocean --tool ocean
# 2) SOUP Studio su Memgraph: warm senza pausa e warm con 150 s di pausa (il garbage collector di Memgraph svuota gli indici dopo circa due minuti)
stop_tutto
for ds in ocean_p2p $LADDER; do
  ok=1
  for mode in cold warm; do cella "SOUP Studio/Memgraph" v2-oced-ocean $ds $mode --tool v2 --v2-path oced --tag ocean || { ok=0; break; }; done
  [ $ok -eq 1 ] && cella "SOUP Studio/Memgraph (pausa)" v2-oced-ocean-pausa $ds warm --tool v2 --v2-path oced --tag ocean-pausa --pause 150 || ok=0
  [ $ok -eq 0 ] && { [ $ds = ocean_p2p ] && continue; echo "STOP scala SOUP Studio/Memgraph a $ds"; break; }
done
# 3) SOUP Studio su Neo4j Enterprise (heap 10 GB)
stop_tutto
software "SOUP Studio/Neo4j" v2-oced-neo4j-ocean --tool v2 --v2-path oced --backend neo4j --tag ocean
stop_tutto
echo "### SERIE-COMPLETE $(date +%H:%M:%S)"
$PY scripts/tabella_ocean_scala.py > /dev/null

# crash test: stesso metodo delle altre prove di scala (scala grossolana, poi bisezione fino a 50.000 ordini di scarto, una run per gradino)
$PY -u scripts/pipeline_stress_ocean.py
stop_tutto
$PY scripts/tabella_ocean_scala.py > /dev/null
echo OCEAN_SCALA_DONE
