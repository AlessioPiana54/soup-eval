cd "$(dirname "$0")/../.."
PY=.venv-bench/Scripts/python.exe
# Ripetizione SENZA limite di memoria delle due serie v2.0 il cui picco motore ha sfiorato 4 GB (4096 MiB): o2c_sv_100k e o2c_100k
unset STACK_OVERRIDE
for ds in o2c_sv_100k o2c_100k; do
  for mode in cold warm; do
    echo "### RIPETIZIONE senza limite v2 csv $ds $mode $(date +%H:%M:%S)"
    $PY -u scripts/bench.py --tool v2 --dataset $ds --v2-path csv --mode $mode --runs 5 --final
  done
done
./scripts/stack.sh v2 down
echo VARIANTS_DONE
