# totoro

Turn a parcel number (APN) into an **offline field map** for the free [QField](https://qfield.org) phone app,
using free tools (QGIS) and public US data.

`pipeline.py run --apn <APN> --county <county>` builds `projects/<county>_<apn>/`, a QField project with:

| Layer | What it is |
|---|---|
| Observations (points) | category, name, notes, 2 photos; automatic ID, time, GPS accuracy/altitude, and ground elevation from lidar |
| Lines / Areas | category, notes, photo; length (m) / area (m²) computed automatically |
| GPS tracks | for QField's track recording |
| Parcel | assessor parcel outline (APN, county, acres; no owner names or addresses) |
| Contours | 5 ft (labelled every 25 ft) and 2 ft (shown when zoomed in), from USGS 3DEP 1 m lidar |
| Basemap | USGS orthoimagery + lidar hillshade, stored in the project: works with no signal |

Example included: `projects/shasta_027310011000/` (Shasta County, CA, APN 027-310-011-000, 9.6 ac).
The same APN also exists in Butte County; the pipeline asks for `--county` when that happens.

## Quick start (Windows, PowerShell)
New to all this? Do just these, then let Claude walk you through the rest:
```
winget install --id Git.Git -e --source winget
irm https://claude.ai/install.ps1 | iex        # Claude Code (needs a Claude Pro plan or higher)
```
Open a **new** PowerShell window, then:
```
git clone https://github.com/digitalnomadjoe/totoro
cd totoro
claude
```
and say **"help me set up"**. Claude follows [docs/SETUP_WINDOWS.md](docs/SETUP_WINDOWS.md) (QGIS, GitHub,
QField, optional MemPalace and Node.js) and [docs/PHONE.md](docs/PHONE.md) (getting maps onto the phone).

Already have QGIS 4.4? Build and check a test map:
```
.\qgis-python.cmd pipeline.py run --apn 027-310-011-000 --county shasta --name test_quick
.\qgis-python.cmd pipeline.py check projects\test_quick
```

## Linux
`./setup.sh` installs QGIS (Flatpak) into `./flatpak`; then `./qgis-python.sh pipeline.py ...`;
`./qgis.sh <project.qgz>` opens the desktop app. Remove it all with `rm -rf flatpak qgis-profile ~/.var/app/org.qgis.qgis`.

## Commands
```
pipeline.py run --apn A --county C [--name N] [--dem-buffer 500] [--imagery-margin 750]
pipeline.py check projects/N       # layers load, paths relative, search set up, no username, elevation == DEM
pipeline.py scrub                  # strip the username QGIS writes into .qgz files (before every commit)
pipeline.py counties               # known county parcel services (totoro/counties.json)
pipeline.py parcel | prep | build | add-site   # single steps (see --help)
```
Tested on QGIS 4.4 (Qt6) and 3.28 (Qt5) on Linux. Windows uses the same Python code through `qgis-python.cmd`.

## Phone
QField with the free QFieldCloud plan: `uv run tools/cloud.py login` (once, in your own window) then
`uv run tools/cloud.py upload projects/<name>`. Or ArcGIS Field Maps. Details: [docs/PHONE.md](docs/PHONE.md).
On the phone, search the parcel by APN (with or without dashes) and your observations by name or category.

## Data sources
Parcels: county GIS services listed in `totoro/counties.json` (not survey-accurate).
Elevation: USGS 3DEP 1 m lidar (newest project covering the area). Imagery: USGS The National Map
orthoimagery. All US public domain; the pipeline covers the US only.
