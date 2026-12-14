# totoro

Offline field-mapping kit built on free tools: **QGIS** on the desktop and **QField** on the phone.

`projects/field_survey/` is a ready-to-use QField project for one site (Shasta County, CA, APN 027-310-011-000, 9.64 ac):

| Layer | What it is |
|---|---|
| Observations (points) | category, name, notes, 2 photos; auto ID, timestamp, GPS accuracy/altitude, and ground elevation from lidar |
| Lines / Areas | category, notes, photo; length (m) / area (m²) computed automatically |
| GPS tracks | for QField's track recording |
| Parcel | assessor parcel outline (Shasta County OpenData) |
| Contours | 5 ft (index 25 ft) and 2 ft (index 10 ft, shown when zoomed in), from USGS 3DEP 1 m lidar (2022, NAVD88) |
| Basemap | USGS National Map orthoimagery (NAIP-based, 1 m) + lidar hillshade, stored in the project: works with no signal |

## Use it on a phone
Install QField, copy the whole `projects/field_survey/` folder to the device (zip → Files/iCloud/Drive → open in QField), open `field_survey.qgz`.

## Desktop (Linux)
```
./setup.sh                                          # installs QGIS from Flathub into ./flatpak (~4 GB)
./qgis.sh projects/field_survey/field_survey.qgz    # QGIS profile kept in ./qgis-profile
```

## Rebuild / new site
- `build_project.py <out_dir>`: empty survey project (GeoPackage + forms). Refuses to overwrite existing data.
- `prep_site.sh <data_dir> <xmin ymin xmax ymax>` (EPSG:26910): lidar DEM → contours (ft) + hillshade, plus orthoimagery.
  `data_dir` must contain `parcel.geojson`. The two lidar tile names for this area are hard-coded.
- `add_site.py <project_dir> <data_dir> <label>`: copies site data into the project and adds styled layers.

Run the Python scripts with QGIS's Python, e.g.
`FLATPAK_USER_DIR=$PWD/flatpak flatpak --user run --filesystem=$PWD --command=sh org.qgis.qgis -c "PYTHONPATH=/app/share/qgis/python QT_QPA_PLATFORM=offscreen python3 build_project.py projects/new_site"`

## Data sources
All public: Shasta County GIS parcels; USGS 3DEP lidar (CA_NorthernCA_B22); USGS The National Map orthoimagery.
Parcel lines are not survey-accurate. The same APN number also exists in Butte County; this site is the Shasta one.

## Before committing
`python3 scrub_qgz.py projects/field_survey/field_survey.qgz` removes the username QGIS stamps into the project file on every save.

## Delete the local install
`rm -rf flatpak qgis-profile ~/.var/app/org.qgis.qgis`
