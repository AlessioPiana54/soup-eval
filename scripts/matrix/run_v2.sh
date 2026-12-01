cd "$(dirname "$0")/../.."
PY=.venv-bench/Scripts/python.exe
failed() { f=$(ls -t results/raw/bench_*.jsonl | head -1); grep -q '"ok": false' "$f"; }
one() {  # one <dataset> <path>  -> 0 se tutto ok, 1 se fallita
  ds=$1; p=$2
  for mode in cold warm; do
    echo "### v2 $ds $p $mode $(date +%H:%M:%S)"
    $PY -u scripts/bench.py --tool v2 --dataset $ds --v2-path $p --mode $mode --runs 5 --final || return 1
    if failed; then echo "FALLIMENTO v2 $ds $p $mode"; return 1; fi
  done
  return 0
}
ladder() {  # ladder <path> <ds...>: si ferma al primo fallimento
  p=$1; shift
  for ds in "$@"; do one $ds $p || { echo "STOP ladder $p a $ds"; break; }; done
}
one order_process csv
for p in csv ocel; do
  ladder $p o2c_sv_1k o2c_sv_10k o2c_sv_100k
  ladder $p o2c_1k o2c_10k o2c_100k
  for ds in aoe-small-1 p2p hospital hiring order-management o2c aoe-medium-100; do one $ds $p || echo "dataset $ds $p fallito, proseguo con i successivi"; done
done
echo V2_DONE
