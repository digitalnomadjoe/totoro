#!/usr/bin/env bash
# Prepare offline site data for one parcel: lidar DEM -> contours (ft) + hillshade, NAIP-based orthoimagery.
# Usage: ./prep_site.sh <data_dir containing parcel.geojson> <xmin ymin xmax ymax in EPSG:26910>
# Sources (public domain): USGS 3DEP 1 m lidar DEM (CA_NorthernCA_B22, NAVD88 m), USGS NAIP-based orthoimagery.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
D="$(cd "$1" && pwd)"; shift
read -r XMIN YMIN XMAX YMAX <<<"$*"
export FLATPAK_USER_DIR="$ROOT/flatpak"
run() { local out rc=0
        out=$(flatpak --user run --filesystem="$ROOT" --filesystem="$D" --command=sh org.qgis.qgis -c "$1" 2>&1) || rc=$?
        grep -v "QStandardPaths\|Application path" <<<"$out" || true
        return $rc; }

U=/vsicurl/https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/1m/Projects/CA_NorthernCA_B22/TIFF/USGS_1M_10_
run "set -e; cd '$D'
gdalwarp -q -overwrite -te $XMIN $YMIN $XMAX $YMAX -tr 1 1 -t_srs EPSG:26910 -r bilinear -co COMPRESS=DEFLATE \
  ${U}x58y453_CA_NorthernCA_B22.tif ${U}x59y453_CA_NorthernCA_B22.tif dem_lidar2022_m.tif
# elevation in feet (international ft), lightly smoothed to 2 m so contours read cleanly
gdal_calc.py --quiet --overwrite -A dem_lidar2022_m.tif --outfile=dem_ft.tif --calc='A*3.280839895' --NoDataValue=-9999 --co COMPRESS=DEFLATE
gdalwarp -q -overwrite -tr 2 2 -r average dem_ft.tif dem_ft_2m.tif
rm -f contours.gpkg c5.gpkg c2.gpkg
gdal_contour -q -a elev_ft -i 5 -f GPKG -nln c dem_ft_2m.tif c5.gpkg
gdal_contour -q -a elev_ft -i 2 -f GPKG -nln c dem_ft_2m.tif c2.gpkg
# whole-foot elevations; index = every 25 ft (5 ft set) / every 10 ft (2 ft set)
ogr2ogr -q -f GPKG contours.gpkg c5.gpkg -nln contours_5ft -dialect SQLite \
  -sql \"SELECT geom, CAST(round(elev_ft) AS INTEGER) AS elev_ft, (CAST(round(elev_ft) AS INTEGER) % 25 = 0) AS is_index FROM c\"
ogr2ogr -q -update contours.gpkg c2.gpkg -nln contours_2ft -dialect SQLite \
  -sql \"SELECT geom, CAST(round(elev_ft) AS INTEGER) AS elev_ft, (CAST(round(elev_ft) AS INTEGER) % 10 = 0) AS is_index FROM c\"
rm -f c5.gpkg c2.gpkg
gdaldem hillshade -q -multidirectional -co COMPRESS=DEFLATE dem_lidar2022_m.tif hillshade.tif
gdaladdo -q -r average hillshade.tif 2 4 8
"

# Orthoimagery (USGS The National Map, NAIP-based, public domain) over a 750 m margin, as an offline basemap.
# (USDA's NAIP ImageServer can reset TLS connections from scripts, so use USGS's MapServer export.)
IX0=$((XMIN-750)); IY0=$((YMIN-750)); IX1=$((XMAX+750)); IY1=$((YMAX+750))
W=$(( (IX1-IX0) )); H=$(( (IY1-IY0) ))   # 1 m pixels (max 4096)
# The cached service ignores format=tiff and returns an un-georeferenced PNG, so ask for JSON
# (image URL + the exact extent it rendered) and georeference from that extent.
J=$(curl -sf -m 300 -G "https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/export" \
  --data-urlencode "bbox=$IX0,$IY0,$IX1,$IY1" --data-urlencode "bboxSR=26910" --data-urlencode "imageSR=26910" \
  --data-urlencode "size=$W,$H" --data-urlencode "format=png24" --data-urlencode "dpi=96" --data-urlencode "f=json")
read -r HREF EX0 EY0 EX1 EY1 EW EH <<<"$(python3 -c 'import json,sys; d=json.loads(sys.argv[1]); e=d["extent"]
assert e["spatialReference"].get("latestWkid", e["spatialReference"].get("wkid")) in (26910,), e["spatialReference"]
print(d["href"], e["xmin"], e["ymin"], e["xmax"], e["ymax"], d["width"], d["height"])' "$J")"
curl -sf -m 300 -o "$D/naip_raw.png" "$HREF"
file "$D/naip_raw.png" | grep -q "PNG image data, $EW x $EH" || { echo "imagery download failed"; exit 1; }
echo "imagery extent $EX0 $EY0 $EX1 $EY1 ($EW x $EH px)"
run "set -e; cd '$D'
gdal_translate -q -b 1 -b 2 -b 3 -a_srs EPSG:26910 -a_ullr $EX0 $EY1 $EX1 $EY0 -of GTiff -co COMPRESS=JPEG -co PHOTOMETRIC=YCBCR -co TILED=YES naip_raw.png imagery.tif
gdaladdo -q -r average imagery.tif 2 4 8 16
rm -f naip_raw.png dem_ft_2m.tif
gdalinfo imagery.tif | grep -E 'Size is|Pixel Size'
ogrinfo -so contours.gpkg contours_5ft | grep -E 'Feature Count'
ogrinfo -so contours.gpkg contours_2ft | grep -E 'Feature Count'
"
