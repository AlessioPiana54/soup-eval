#!/usr/bin/env python
"""Controllo del setup prima di una serie di misure OCEAN (ocean-lib contro SOUP Studio).

Non esegue misure e non modifica nulla: stampa OK / ATTENZIONE / ERRORE per ogni controllo e termina con codice 1 se c'e' un errore.

Uso:  python scripts/check_setup.py [--datasets om_x1 om_x5 ... ocean_p2p] [--with-v2-stack]
      --with-v2-stack  controlla anche che l'API di SOUP Studio risponda (stack v2 avviato con scripts/stack.sh v2 up)
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ERR = 0


def esito(livello: str, msg: str) -> None:
    global ERR
    ERR += livello == "ERRORE"
    print(f"[{livello:<10}] {msg}")


def run(cmd: list[str]) -> str | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datasets", nargs="*", default=["om_x1", "om_x5", "om_x10", "om_x25", "om_x50", "ocean_p2p"])
    ap.add_argument("--with-v2-stack", action="store_true")
    a = ap.parse_args()

    # ambienti e file locali
    for v in (".venv-bench", ".venv-ocean"):
        p = ROOT / v / "Scripts" / "python.exe"
        esito("OK" if p.exists() else "ERRORE", f"ambiente {v}" + ("" if p.exists() else " mancante (vedi requirements-*.txt)"))
    env = ROOT / ".env"
    if env.exists() and "NEO4J_EVAL_PASSWORD=" in env.read_text(encoding="utf-8"):
        esito("OK", ".env con NEO4J_EVAL_PASSWORD")
    else:
        esito("ERRORE", ".env mancante o senza NEO4J_EVAL_PASSWORD (si parte da .env.example)")

    # cloni
    ol = ROOT / "versions" / "ocean-lib" / "datasets"
    esito("OK" if ol.exists() else "ERRORE", "clone di ocean-lib in versions/ocean-lib" + ("" if ol.exists() else " mancante"))
    pkg = ROOT / "versions" / "soup-v2.0" / "soup-packages" / "ocean_aggregation"
    esito("OK" if pkg.exists() else "ERRORE", "package ocean_aggregation in versions/soup-v2.0" + ("" if pkg.exists() else " mancante"))

    # dataset generati (stessi dati per i due strumenti)
    for ds in a.datasets:
        j = ROOT / "datasets" / "synthetic" / f"{ds}.json"
        d = ROOT / "datasets" / "ocean_scale" / ds
        if j.exists() and (d / f"{ds}.csv").exists() and (d / "log_config.yaml").exists():
            m = ROOT / "datasets" / "synthetic" / f"{ds}.meta.json"
            n = json.loads(m.read_text(encoding="utf-8")).get("events") if m.exists() else "?"
            esito("OK", f"dataset {ds}: JSON e cartella ocean-lib presenti ({n} eventi)")
        else:
            esito("ERRORE", f"dataset {ds}: manca JSON o cartella ocean-lib (scripts/gen_ocean_scale.py)")

    # risorse della macchina
    liberi = shutil.disk_usage(ROOT).free / 2**30
    esito("OK" if liberi > 20 else "ATTENZIONE", f"spazio libero su disco: {liberi:.0f} GiB (i dataset x50 e i volumi Docker ne occupano diversi)")

    # Docker
    info = run(["docker", "info", "--format", "{{.ServerVersion}}|{{.MemTotal}}|{{.NCPU}}"])
    if not info or "|" not in info or info.split("|")[1] in ("", "0"):
        esito("ERRORE", "Docker non raggiungibile: il demone non risponde (avviare Docker Desktop)")
    else:
        v, mem, cpu = info.split("|")
        esito("OK", f"Docker {v}: {int(mem) / 2**30:.1f} GiB di RAM, {cpu} CPU nella VM")
        nomi = (run(["docker", "ps", "--format", "{{.Names}}"]) or "").split()
        altri = [n for n in nomi if not n.startswith(("eval-", "soup-database"))]
        esito("ATTENZIONE" if altri else "OK", f"altri container in esecuzione (falsano le misure): {altri}" if altri else "nessun container estraneo in esecuzione")
        esito("OK" if "eval-neo4j" in nomi else "ATTENZIONE",
              "container eval-neo4j in esecuzione (serve a ocean-lib)" if "eval-neo4j" in nomi else
              "eval-neo4j non in esecuzione: avviarlo con i file in compose/ prima della serie ocean-lib")
        gia_v2 = [n for n in nomi if n.startswith("eval-v2")]
        esito("OK" if gia_v2 else "ATTENZIONE", f"stack SOUP Studio: {gia_v2}" if gia_v2 else "stack SOUP Studio non avviato (scripts/stack.sh v2 up) prima della serie SOUP Studio")
        if "eval-neo4j" in nomi and gia_v2:
            esito("ATTENZIONE", "Neo4j e SOUP Studio in esecuzione insieme: le serie vanno eseguite una alla volta")

    if a.with_v2_stack:
        try:
            urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:18080/api/v3/objects", headers={"X-Soup-Client": "1"}), timeout=10)
            esito("OK", "API v3 di SOUP Studio raggiungibile su 18080")
        except Exception as e:  # noqa: BLE001
            esito("ERRORE", f"API v3 non raggiungibile: {type(e).__name__}")

    print("\nSetup incompleto: correggere gli ERRORE prima di misurare." if ERR else "\nSetup pronto: nessun errore.")
    raise SystemExit(1 if ERR else 0)


if __name__ == "__main__":
    main()
