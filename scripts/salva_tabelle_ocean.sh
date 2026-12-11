# Copia le tabelle del confronto OCEAN accanto alle altre: results/tables del banco (repo soup-eval) e, se indicata, la cartella delle figure della tesi.
# Uso: scripts/salva_tabelle_ocean.sh <cartella results/tables di destinazione (repo)> [<cartella tab_*.tex della tesi>]
set -e
cd "$(dirname "$0")/.."
SRC=results/tables
DST_REPO="${1:?cartella results/tables del repo soup-eval}"
DST_TESI="${2:-}"
for f in ocean_scala.csv ocean_scala_run.csv ocean_scala.md ocean_stress.csv ocean_stress.md tab_ocean_scala.tex tab_ocean_stress.tex; do
  [ -f "$SRC/$f" ] && cp "$SRC/$f" "$DST_REPO/$f" && echo "copiato in repo: $f"
done
[ -f results/stress_limits_ocean.json ] && cp results/stress_limits_ocean.json "$(dirname "$DST_REPO")/stress_limits_ocean.json" && echo "copiato: stress_limits_ocean.json"
if [ -n "$DST_TESI" ]; then
  for f in tab_ocean_scala.tex tab_ocean_stress.tex; do
    [ -f "$SRC/$f" ] && cp "$SRC/$f" "$DST_TESI/$f" && echo "copiato in tesi: $f"
  done
fi
