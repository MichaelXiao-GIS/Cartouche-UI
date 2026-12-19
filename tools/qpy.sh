#!/bin/zsh
# Run a Python script with the Python + PyQt6 (+ qgis) bundled inside QGIS.app,
# headless (offscreen Qt platform). Used for icon rendering and widget previews.
#   tools/qpy.sh script.py [args...]
set -euo pipefail
QGIS_APP="${QGIS_APP:-/Applications/QGIS.app}"
R="$QGIS_APP/Contents/Resources/python3.12"
export PYTHONHOME=unused
export PYTHONDONTWRITEBYTECODE=1  # never write __pycache__ into the QGIS app bundle
export PYTHONPATH="$R:$R/lib-dynload:$R/site-packages${EXTRA_PYTHONPATH:+:$EXTRA_PYTHONPATH}"
export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}"
exec "$QGIS_APP/Contents/MacOS/python3.12" "$@"
