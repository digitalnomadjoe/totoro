#!/usr/bin/env bash
# Run a Python script with QGIS's Python (PyQGIS + GDAL) from the Flatpak installed in ./flatpak by setup.sh.
#   ./qgis-python.sh pipeline.py run --apn 027-310-011-000 --county shasta
# TOTORO_QGIS_BRANCH=lts runs the Flathub "lts" branch, which is QGIS 3.28 (Qt5): used only as a Qt5 compatibility
# proxy. It is NOT the current 3.44 LTR, which is untested here.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
export FLATPAK_USER_DIR="$D/flatpak"
BRANCH="${TOTORO_QGIS_BRANCH:-stable}"
exec flatpak --user run --branch="$BRANCH" --filesystem="$D" --cwd="$PWD" --command=sh org.qgis.qgis -c \
  'export PYTHONPATH=/app/share/qgis/python${PYTHONPATH:+:$PYTHONPATH} QT_QPA_PLATFORM=offscreen; exec python3 "$@"' \
  qgis-python "$@"
