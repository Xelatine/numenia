#!/usr/bin/env bash
# S56 - chaine de verifications finales, versionnee.
# Ordre structurant : le dernier s56_loi9.py hashe finales.json et tests/resultats.json.
# Ne rien modifier de ces deux artefacts apres le dernier loi9.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/Scripts/python.exe
LOG=data/lab/s56/fin_verifs.log
exec >> "$LOG" 2>&1
echo "=== DEBUT $(date -Iseconds) ==="
echo "--- loi9 (1)"; $PY scripts/s56_loi9.py
echo "--- finales (1)"; $PY scripts/s56_finales.py
echo "--- rapport s56 (1)"; $PY scripts/s56_rapport.py
echo "--- suite s56"; $PY data/lab/s56/tests/suite_s56.py
echo "--- rapport s56 (2)"; $PY scripts/s56_rapport.py
echo "--- finales rattacher"; $PY scripts/s56_finales.py --rattacher
echo "--- rapport s56 (3)"; $PY scripts/s56_rapport.py
echo "--- loi9 (final)"; $PY scripts/s56_loi9.py
echo "=== FIN $(date -Iseconds) ==="
