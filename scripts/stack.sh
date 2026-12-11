#!/usr/bin/env bash
# Gestione degli stack di valutazione. Uso: scripts/stack.sh <v1|v2|v2n> <build|up|up-api|down|logs|config|stats>
# 'down' NON usa -v: i volumi del progetto soup-eval-<v> restano. Cancellarli solo a mano e con conferma.
set -euo pipefail
cd "$(dirname "$0")/.."
v="${1:?v1|v2}"; cmd="${2:?build|up|down|logs|config|stats}"
case "$v" in
  v1) dir=versions/soup-v1.0 ;;
  v2) dir=versions/soup-v2.0 ;;
  v2n) dir=versions/soup-v2.0; base=docker-compose.neo4j.yaml  # SOUP Studio su Neo4j Enterprise (vedi compose/v2n.override.yaml)
       set -a; . ./.env; set +a ;;
  *) echo "versione sconosciuta: $v" >&2; exit 2 ;;
esac
dc() { docker compose -p "soup-eval-$v" -f "$dir/${base:-docker-compose.yaml}" -f "${STACK_OVERRIDE:-compose/$v.override.yaml}" "$@"; }
case "$cmd" in
  build)  dc build ;;
  up)     dc up -d ;;
  up-api) if [ "$v" = v2n ]; then dc up -d neo4j flask; else dc up -d flask memgraph; fi ;;  # solo backend+Memgraph (senza frontend): le porte 4200/8080 possono essere occupate
  down)   dc down ;;
  logs)   dc logs --tail=200 ;;
  config) dc config >/dev/null && echo "compose OK ($v)" ;;
  stats)  docker stats --no-stream ;;
esac
