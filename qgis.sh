#!/usr/bin/env bash
# Launch QGIS from this folder's private Flatpak install, keeping its profile here too.
D="$(cd "$(dirname "$0")" && pwd)"
export FLATPAK_USER_DIR="$D/flatpak"
mkdir -p "$D/qgis-profile"
exec flatpak --user run --filesystem="$D" org.qgis.qgis --profiles-path "$D/qgis-profile" "$@"
