cd "$(dirname "$0")/../.."
PY=.venv-bench/Scripts/python.exe
for ds in hospital o2c_sv_1k o2c_sv_10k o2c_sv_100k; do
  for mode in cold warm; do
    $PY scripts/bench.py --tool v1 --dataset $ds --mode $mode --runs 5 --final || exit 1
    if tail -n +2 results/raw/$(ls -t results/raw | head -1) | grep -q '"ok": false'; then echo "FALLIMENTO $ds $mode"; exit 2; fi
  done
done
echo V1_DONE
