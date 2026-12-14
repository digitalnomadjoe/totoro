"""Build the offline site package for a parcel: lidar DEM -> contours (ft) + hillshade, and orthoimagery.

Inputs: <site_dir>/parcel.geojson (from parcels.save_parcel).
Outputs in <site_dir>: dem_m.tif, dem_ft.tif, contours.gpkg (contours_5ft, contours_2ft), hillshade.tif,
imagery.tif, site.json (what was used, for the record).
Sources (US public domain): USGS 3DEP 1 m lidar DEM tiles (newest project covering the area), falling back to the
3DEP dynamic elevation service; USGS The National Map orthoimagery (NAIP-based).
"""
import json
import math
import os
import tempfile
from datetime import date

from osgeo import gdal, ogr, osr

from . import http_get, http_json, say

gdal.UseExceptions()
ogr.UseExceptions()

FT_PER_M = 3.280839895
TNM_API = "https://tnmaccess.nationalmap.gov/api/v1/products"
DEM_SERVICE = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
IMAGERY_SERVICE = "https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/export"
CONTOURS = (  # (layer, interval ft, index every ft)
    ("contours_5ft", 5, 25),
    ("contours_2ft", 2, 10),
)


def _srs(epsg):
    s = osr.SpatialReference()
    s.ImportFromEPSG(epsg)
    s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)  # x=lon, y=lat everywhere
    return s


def utm_epsg(lon, lat):
    """NAD83 / UTM zone EPSG code (269xx) for a point in the US."""
    zone = int((lon + 180) // 6) + 1
    if lat < 0 or not 1 <= zone <= 23:
        raise SystemExit("this pipeline uses NAD83 UTM zones 1-23 (North America)")
    return 26900 + zone


def parcel_geometry(site_dir):
    ds = ogr.Open(os.path.join(site_dir, "parcel.geojson"))
    lyr = ds.GetLayer(0)
    geom = None
    for f in lyr:
        g = f.GetGeometryRef().Clone()
        geom = g if geom is None else geom.Union(g)
    return geom  # WGS84


def extents(site_dir, dem_buffer_m, imagery_margin_m):
    g = parcel_geometry(site_dir)
    c = g.Centroid()
    epsg = utm_epsg(c.GetX(), c.GetY())
    gu = g.Clone()
    gu.Transform(osr.CoordinateTransformation(_srs(4326), _srs(epsg)))
    xmin, xmax, ymin, ymax = gu.GetEnvelope()
    dem = (math.floor(xmin - dem_buffer_m), math.floor(ymin - dem_buffer_m),
           math.ceil(xmax + dem_buffer_m), math.ceil(ymax + dem_buffer_m))
    img = (dem[0] - imagery_margin_m, dem[1] - imagery_margin_m, dem[2] + imagery_margin_m, dem[3] + imagery_margin_m)
    return epsg, dem, img


def _to_wgs84_box(box, epsg):
    ring = ogr.Geometry(ogr.wkbLinearRing)
    for x, y in ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3]), (box[0], box[1])):
        ring.AddPoint_2D(x, y)
    poly = ogr.Geometry(ogr.wkbPolygon)
    poly.AddGeometry(ring)
    poly.Transform(osr.CoordinateTransformation(_srs(epsg), _srs(4326)))
    return poly


def _rect(b):
    return ogr.CreateGeometryFromWkt(
        f"POLYGON(({b['minX']} {b['minY']},{b['maxX']} {b['minY']},{b['maxX']} {b['maxY']},"
        f"{b['minX']} {b['maxY']},{b['minX']} {b['minY']}))")


def lidar_tiles(area_wgs84):
    """1 m DEM tiles from the newest lidar project that fully covers the area, else None."""
    xmin, xmax, ymin, ymax = area_wgs84.GetEnvelope()
    res = http_json(TNM_API, {"datasets": "Digital Elevation Model (DEM) 1 meter",
                              "bbox": f"{xmin},{ymin},{xmax},{ymax}", "outputFormat": "JSON", "max": 200})
    projects = {}
    for it in res.get("items", []):
        url = it.get("downloadURL", "")
        if not url.lower().endswith(".tif") or "/Projects/" not in url:
            continue
        proj = url.split("/Projects/")[1].split("/")[0]
        p = projects.setdefault(proj, {"tiles": [], "date": it.get("publicationDate", ""), "cover": None})
        p["tiles"].append(url)
        p["date"] = max(p["date"], it.get("publicationDate", ""))
        r = _rect(it["boundingBox"])
        p["cover"] = r if p["cover"] is None else p["cover"].Union(r)
    for proj, p in sorted(projects.items(), key=lambda kv: kv[1]["date"], reverse=True):
        if p["cover"].Buffer(1e-6).Contains(area_wgs84):
            return proj, p["date"], sorted(set(p["tiles"]))
    return None


def build_dem(site_dir, epsg, box):
    """dem_m.tif (1 m, metres NAVD88) over box = (xmin, ymin, xmax, ymax) in EPSG:epsg."""
    out = os.path.join(site_dir, "dem_m.tif")
    try:
        found = lidar_tiles(_to_wgs84_box(box, epsg))
    except RuntimeError as e:  # USGS's index API is flaky; the dynamic service serves the same lidar
        say(f"  lidar index unavailable ({e}); falling back to the 3DEP elevation service")
        found = None
    common = dict(outputBounds=box, xRes=1, yRes=1, dstSRS=f"EPSG:{epsg}", resampleAlg="bilinear",
                  dstNodata=-9999, creationOptions=["COMPRESS=DEFLATE", "TILED=YES"])
    if found:
        proj, pub, tiles = found
        say(f"  lidar: {proj} ({len(tiles)} tile(s), published {pub})")
        gdal.Warp(out, ["/vsicurl/" + t for t in tiles], **common)
        src = {"type": "USGS 3DEP 1 m DEM", "project": proj, "published": pub, "tiles": tiles}
    else:
        say("  lidar: no single 1 m project covers the area; using the 3DEP dynamic service (best available)")
        w, h = box[2] - box[0], box[3] - box[1]
        if max(w, h) > 8000:
            raise SystemExit("area too large for one elevation request; reduce --dem-buffer")
        tmp = os.path.join(site_dir, "_dem_raw.tif")
        with open(tmp, "wb") as f:
            f.write(http_get(DEM_SERVICE, {
                "bbox": ",".join(map(str, box)), "bboxSR": epsg, "imageSR": epsg, "size": f"{w},{h}",
                "format": "tiff", "pixelType": "F32", "noData": -9999,
                "interpolation": "RSP_BilinearInterpolation", "f": "image"}, timeout=300))
        gdal.Warp(out, tmp, **common)
        os.remove(tmp)
        src = {"type": "USGS 3DEP dynamic elevation service (best available resolution)", "url": DEM_SERVICE}
    return out, src


def dem_feet(site_dir):
    src = gdal.Open(os.path.join(site_dir, "dem_m.tif"))
    band = src.GetRasterBand(1)
    nd = band.GetNoDataValue()
    arr = band.ReadAsArray().astype("float32")
    mask = arr == nd
    arr = arr * FT_PER_M
    arr[mask] = nd
    out = os.path.join(site_dir, "dem_ft.tif")
    dst = gdal.GetDriverByName("GTiff").Create(out, src.RasterXSize, src.RasterYSize, 1, gdal.GDT_Float32,
                                                ["COMPRESS=DEFLATE", "TILED=YES"])
    dst.SetGeoTransform(src.GetGeoTransform())
    dst.SetProjection(src.GetProjection())
    b = dst.GetRasterBand(1)
    b.SetNoDataValue(nd)
    b.WriteArray(arr)
    b = band = dst = src = None  # close everything (Windows keeps files locked while open)
    return out


def contours(site_dir):
    """contours.gpkg with whole-foot elev_ft and is_index (1 on index lines). Built from a 2 m average of
    the 1 m DEM, which keeps lines true to the lidar but less jagged."""
    smooth = "/vsimem/dem_ft_2m.tif"
    gdal.Warp(smooth, os.path.join(site_dir, "dem_ft.tif"), xRes=2, yRes=2, resampleAlg="average")
    src = gdal.Open(smooth)
    band = src.GetRasterBand(1)
    srs = osr.SpatialReference(wkt=src.GetProjection())
    path = os.path.join(site_dir, "contours.gpkg")
    if os.path.exists(path):
        os.remove(path)
    ds = ogr.GetDriverByName("GPKG").CreateDataSource(path, options=["VERSION=1.2"])  # widest reader support
    counts = {}
    for name, interval, index_every in CONTOURS:
        lyr = ds.CreateLayer(name, srs, ogr.wkbLineString)
        lyr.CreateField(ogr.FieldDefn("id", ogr.OFTInteger))
        lyr.CreateField(ogr.FieldDefn("elev_ft", ogr.OFTReal))
        lyr.CreateField(ogr.FieldDefn("is_index", ogr.OFTInteger))
        gdal.ContourGenerateEx(band, lyr, options=[f"LEVEL_INTERVAL={interval}", "ID_FIELD=0", "ELEV_FIELD=1"])
        lyr.StartTransaction()
        for f in lyr:
            e = int(round(f.GetField("elev_ft")))
            f.SetField("elev_ft", e)
            f.SetField("is_index", int(e % index_every == 0))
            lyr.SetFeature(f)
        lyr.CommitTransaction()
        counts[name] = lyr.GetFeatureCount()
    lyr = band = ds = src = None
    gdal.Unlink(smooth)
    return path, counts


def hillshade(site_dir):
    out = os.path.join(site_dir, "hillshade.tif")
    gdal.DEMProcessing(out, os.path.join(site_dir, "dem_m.tif"), "hillshade", multiDirectional=True,
                       creationOptions=["COMPRESS=DEFLATE", "TILED=YES"])
    ds = gdal.Open(out, gdal.GA_Update)
    ds.BuildOverviews("AVERAGE", [2, 4, 8])
    ds = None
    return out


def imagery(site_dir, epsg, box):
    """imagery.tif: USGS orthoimagery for box. The cached service returns an un-georeferenced PNG, so ask
    for JSON (image URL + the exact extent it rendered) and georeference from that extent."""
    w, h = box[2] - box[0], box[3] - box[1]
    res = max(1.0, math.ceil(max(w, h) / 4096))  # service max 4096 px a side
    meta = http_json(IMAGERY_SERVICE, {
        "bbox": ",".join(map(str, box)), "bboxSR": epsg, "imageSR": epsg,
        "size": f"{int(w / res)},{int(h / res)}", "format": "png24", "dpi": 96, "f": "json"}, timeout=300)
    e = meta["extent"]
    got = e["spatialReference"].get("latestWkid", e["spatialReference"].get("wkid"))
    if got != epsg:
        raise RuntimeError(f"imagery came back in EPSG:{got}, expected {epsg}")
    fd, png = tempfile.mkstemp(suffix=".png", dir=site_dir)
    with os.fdopen(fd, "wb") as f:
        f.write(http_get(meta["href"], timeout=300))
    out = os.path.join(site_dir, "imagery.tif")
    gdal.Translate(out, png, bandList=[1, 2, 3], outputSRS=f"EPSG:{epsg}",
                   outputBounds=[e["xmin"], e["ymax"], e["xmax"], e["ymin"]],
                   creationOptions=["COMPRESS=JPEG", "PHOTOMETRIC=YCBCR", "TILED=YES"])
    os.remove(png)
    ds = gdal.Open(out, gdal.GA_Update)
    ds.BuildOverviews("AVERAGE", [2, 4, 8, 16])
    ds = None
    return out, res


def stats(path):
    ds = gdal.Open(path)
    mn, mx, mean, _ = ds.GetRasterBand(1).ComputeStatistics(False)
    ds = None
    return mn, mx, mean


def prepare(site_dir, dem_buffer_m=500, imagery_margin_m=750):
    epsg, dem_box, img_box = extents(site_dir, dem_buffer_m, imagery_margin_m)
    say(f"  area: EPSG:{epsg}, elevation {dem_box[2] - dem_box[0]} x {dem_box[3] - dem_box[1]} m")
    _, dem_src = build_dem(site_dir, epsg, dem_box)
    dem_feet(site_dir)
    _, counts = contours(site_dir)
    hillshade(site_dir)
    _, img_res = imagery(site_dir, epsg, img_box)
    mn, mx, _ = stats(os.path.join(site_dir, "dem_ft.tif"))
    say(f"  elevation {mn:.0f}-{mx:.0f} ft; contours " + ", ".join(f"{k}: {v}" for k, v in counts.items())
        + f"; imagery {img_res:g} m/px")
    info = {"epsg": epsg, "dem_box": dem_box, "imagery_box": img_box, "dem_source": dem_src,
            "imagery_source": IMAGERY_SERVICE, "imagery_m_per_px": img_res, "contours": counts,
            "elevation_ft_range": [round(mn, 1), round(mx, 1)], "built": date.today().isoformat()}
    with open(os.path.join(site_dir, "site.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)
    return info
