# Similar projects to look at first

**Action for Claude:** before building a new feature, check the matching section below for a project that
already solves it, and reuse its approach (or the library itself, if its license allows) instead of writing
from scratch. Read only the relevant file or README section as plain text, piped through `head`/`grep`:
`gh api -H "Accept: application/vnd.github.raw" repos/OWNER/NAME/readme` (or `.../contents/PATH` for one
file). Never clone or read whole repos. Links checked 2026-12-14; note it in `.local/notes.md` if one has gone stale.

## QField / QGIS project automation
- [opengisch/libqfieldsync](https://github.com/opengisch/libqfieldsync): packages QGIS projects for QField
  (offline converter, project checker); the engine of the QFieldSync plugin and of QFieldCloud packaging.
- [opengisch/qfieldsync](https://github.com/opengisch/qfieldsync) (LGPL-3.0): the QGIS plugin; shows which
  project/layer settings QField reads, so we can set them in code.
- [opengisch/qfieldcloud-sdk-python](https://github.com/opengisch/qfieldcloud-sdk-python) (MIT): the
  QFieldCloud SDK/CLI that `tools/cloud.py` uses.
- [opengisch/QFieldCloud](https://github.com/opengisch/QFieldCloud) (MIT): the cloud server; `docker-qgis/` is a
  working example of headless PyQGIS packaging.
- [qgis/QGIS-Documentation](https://github.com/qgis/QGIS-Documentation): source of the PyQGIS Developer Cookbook
  (standalone scripts, layers, styling, forms).

## Elevation and lidar
- [OSGeo/gdal](https://github.com/OSGeo/gdal): the library behind our contours, hillshade and `/vsicurl/` reads;
  check its options before writing custom raster code.
- [hyriver/seamless-3dep](https://github.com/hyriver/seamless-3dep) (MIT): light USGS 3DEP downloader (static
  DEMs and dynamic hillshade/slope); patterns for coverage checks and tiling.
- [hyriver/py3dep](https://github.com/hyriver/py3dep): older sibling; 1 m availability checks and 3 m/10 m
  fallback ideas (not updated since 2025: read, do not depend on).
- [PDAL/PDAL](https://github.com/PDAL/PDAL): point-cloud pipelines, only if we ever build our own DEM from raw
  lidar. [hobuinc/usgs-lidar](https://github.com/hobuinc/usgs-lidar): index of USGS lidar on AWS (no license:
  reference only).

## Parcels and ArcGIS
- [openaddresses/openaddresses](https://github.com/openaddresses/openaddresses) (BSD-3): per-county source files
  that list parcel ArcGIS REST URLs and field names: the fastest way to add counties to `counties.json`.
- [openaddresses/pyesridump](https://github.com/openaddresses/pyesridump) (MIT): paging ArcGIS REST layers to
  GeoJSON, if we ever pull many parcels at once.
- [Esri/arcgis-python-api](https://github.com/Esri/arcgis-python-api) (Apache-2.0) and
  [Esri/field-maps-scripts](https://github.com/Esri/field-maps-scripts) (Apache-2.0): samples for publishing,
  web maps, offline areas and forms, for the Field Maps route in `docs/PHONE.md`.

## 3D terrain viewer (three.js idea)
- [geotiffjs/geotiff.js](https://github.com/geotiffjs/geotiff.js) (MIT): read `dem_ft.tif` / `imagery.tif` in the
  browser.
- [mapbox/delatin](https://github.com/mapbox/delatin) (ISC): light terrain mesh from a DEM of any size;
  [mapbox/martini](https://github.com/mapbox/martini) (ISC) for 2^k+1 grids.
- [w3reality/three-geo](https://github.com/w3reality/three-geo) (MIT): patterns for draping imagery on terrain and
  placing points; [tentone/geo-three](https://github.com/tentone/geo-three) (MIT) only if we need streamed tiles.
