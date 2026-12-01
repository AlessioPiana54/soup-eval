#!/usr/bin/env bash
# Gestione degli stack di valutazione. Uso: scripts/stack.sh <v1|v2> <build|up|up-api|down|logs|config|stats>
# 'down' NON usa -v: i volumi del progetto soup-eval-<v> restano. Cancellarli solo a mano e con conferma.
set -euo pipefail
cd "$(dirname "$0")/.."
v="${1:?v1|v2}"; cmd="${2:?build|up|down|logs|config|stats}"
case "$v" in
  v1) dir=versions/soup-v1.0 ;;
  v2) dir=versions/soup-v2.0 ;;
  *) echo "versione sconosciuta: $v" >&2; exit 2 ;;
esac
dc() { docker compose -p "soup-eval-$v" -f "$dir/docker-compose.yaml" -f "${STACK_OVERRIDE:-compose/$v.override.yaml}" "$@"; }
case "$cmd" in
  build)  dc build ;;
  up)     dc up -d ;;
  up-api) dc up -d flask memgraph ;;  # solo backend+Memgraph (senza frontend): le porte 4200/8080 possono essere occupate
  down)   dc down ;;
  logs)   dc logs --tail=200 ;;
  config) dc config >/dev/null && echo "compose OK ($v)" ;;
  stats)  docker stats --no-stream ;;
esac
