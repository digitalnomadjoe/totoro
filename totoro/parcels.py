"""Find an assessor parcel by APN in public county services and save its outline as GeoJSON (WGS84).

Only the APN, county and acreage are kept: owner names and street addresses never leave the county service.
"""
import json
import os
from datetime import date

from . import http_json, say

COUNTIES_FILE = os.path.join(os.path.dirname(__file__), "counties.json")


def load_counties():
    with open(COUNTIES_FILE, encoding="utf-8") as f:
        return {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def digits(apn):
    return "".join(c for c in apn if c.isdigit())


def formatted(apn, style):
    d = digits(apn)
    if style == "digits":
        return d
    if style == "dashed":
        parts = [d[i:i + 3] for i in range(0, len(d), 3)]
        return "-".join(parts)
    raise ValueError(f"unknown apn_format {style!r}")


def query(county_key, apn, counties=None):
    """Return the list of GeoJSON features for this APN in one county (may be empty)."""
    c = (counties or load_counties())[county_key]
    value = formatted(apn, c["apn_format"]).replace("'", "''")
    fc = http_json(c["url"] + "/query", {
        "where": f"{c['field']}='{value}'", "outFields": c["field"],
        "outSR": "4326", "returnGeometry": "true", "f": "geojson"})
    return fc.get("features", [])


def find(apn, county=None):
    """Look the APN up in one county, or in every known county. Refuses to guess when it is ambiguous:
    county APNs are numbered independently, so the same number can exist in several counties."""
    counties = load_counties()
    keys = [county] if county else list(counties)
    for k in keys:
        if k not in counties:
            raise SystemExit(f"unknown county {k!r}; known: {', '.join(counties)} (add it to totoro/counties.json)")
    hits = {}
    for k in keys:
        try:
            feats = query(k, apn, counties)
        except Exception as e:  # one county service being down should not hide the others
            say(f"  warning: {counties[k]['name']} lookup failed: {e}")
            continue
        if feats:
            hits[k] = feats
    if not hits:
        raise SystemExit(f"APN {apn} not found in: {', '.join(counties[k]['name'] for k in keys)}")
    if len(hits) > 1:
        names = ", ".join(f"{counties[k]['name']} (--county {k})" for k in hits)
        raise SystemExit(f"APN {apn} exists in more than one county: {names}. Pick one with --county.")
    (k, feats), = hits.items()
    return k, counties[k], feats


def save_parcel(apn, out_dir, county=None):
    """Write <out_dir>/parcel.geojson with one merged polygon; return (county_key, path)."""
    from osgeo import ogr, osr

    key, info, feats = find(apn, county)
    # Some services return the same parcel more than once: merge into one (multi)polygon.
    geom = None
    for f in feats:
        g = ogr.CreateGeometryFromJson(json.dumps(f["geometry"]))
        geom = g if geom is None else geom.Union(g)
    # area in acres, measured in an equal-area projection (CONUS Albers)
    wgs, albers = osr.SpatialReference(), osr.SpatialReference()
    wgs.ImportFromEPSG(4326)
    albers.ImportFromEPSG(5070)
    for s in (wgs, albers):
        s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    g2 = geom.Clone()
    g2.Transform(osr.CoordinateTransformation(wgs, albers))
    acres = round(g2.GetArea() / 4046.8564224, 2)

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "parcel.geojson")
    out = {"type": "FeatureCollection", "features": [{
        "type": "Feature",
        "properties": {"apn": formatted(apn, "dashed"), "county": info["name"], "acres": acres,
                       "source": info["url"], "fetched": date.today().isoformat()},
        "geometry": json.loads(geom.ExportToJson())}]}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    say(f"  parcel: {info['name']} APN {formatted(apn, 'dashed')}, {acres} ac -> {path}")
    return key, path
