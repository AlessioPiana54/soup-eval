cd "$(dirname "$0")/../.."
PY=.venv-bench/Scripts/python.exe
$PY -u scripts/bench.py --tool v1 --dataset o2c_sv_100k --mode warm --runs 5 --final --warmup-ds o2c_sv_1k
$PY -u scripts/bench.py --tool v1 --dataset o2c_sv_100k --mode cold --runs 1 --final
echo V1_100K_DONE
