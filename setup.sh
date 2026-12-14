#!/usr/bin/env bash
# Install QGIS (Flathub, stable) into ./flatpak so the whole thing lives in this folder.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
export FLATPAK_USER_DIR="$D/flatpak"
flatpak --user remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak --user install -y --noninteractive flathub org.qgis.qgis//stable
echo "QGIS installed. Try: ./qgis-python.sh pipeline.py counties   |  desktop app: ./qgis.sh projects/<name>/field_survey.qgz"
