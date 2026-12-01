cd "$(dirname "$0")/../.."
PY=.venv-bench/Scripts/python.exe
# v2.0
for mode in cold warm; do $PY -u scripts/bench.py --tool v2 --dataset order_process --v2-path csv --mode $mode --runs 5 --final --ignore-cols Actor,Order_Details; done
./scripts/stack.sh v2 down
# v1.0 (rinomina temporanea di un container preesistente, ripristino garantito)
docker rename soup-database soup-database-user-bak
trap 'docker rm -f soup-database >/dev/null 2>&1; docker rename soup-database-user-bak soup-database' EXIT
for mode in cold warm; do $PY -u scripts/bench.py --tool v1 --dataset order_process --mode $mode --runs 5 --final --ignore-cols Actor,Order_Details; done
./scripts/stack.sh v1 down
echo OP_DONE
