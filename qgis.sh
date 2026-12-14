#!/usr/bin/env bash
# Launch the QGIS desktop app (Linux) from ./flatpak, keeping its profile in ./qgis-profile. Usage: ./qgis.sh [project.qgz]
D="$(cd "$(dirname "$0")" && pwd)"
export FLATPAK_USER_DIR="$D/flatpak"
mkdir -p "$D/qgis-profile"
exec flatpak --user run --filesystem="$D" org.qgis.qgis --profiles-path "$D/qgis-profile" "$@"
