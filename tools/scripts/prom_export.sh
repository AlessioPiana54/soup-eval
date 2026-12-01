#!/usr/bin/env bash
# Esporta l'AnnotatedModel di ProM (oc_pm_discovery) in JSON, con JDK 8. Uso: tools/scripts/prom_export.sh <ocel.json> <out.json> [Xmx]
# I jar dei pacchetti ProM (OCELStandard e dipendenze) vanno nel classpath perche' qui non si passa dalla CLI che li carica.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PROM="$HERE/../prom"
J8="/c/Program Files/Eclipse Adoptium/jdk-8.0.432.6-hotspot/bin/java.exe"
cd "$PROM"
PK=""
for j in $(find packages -name "*.jar"); do PK="$PK;$(cygpath -w "$(pwd)/$j")"; done
CLS="$(cygpath -w "$HERE/classes")"
exec "$J8" "-Xmx${3:-8G}" -da -classpath "$CLS;$(cat "$HERE/prom-classpath.txt")$PK" \
  -Djava.library.path=.//lib -Djava.system.class.loader=org.processmining.framework.util.ProMClassLoader \
  -Djava.util.Arrays.useLegacyMergeSort=true PromExport "$(cygpath -m "$1")" "$(cygpath -m "$2")"
