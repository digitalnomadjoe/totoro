"""Check a built project: every layer loads, paths are relative, no username stamped in, and the automatic
ground elevation agrees with an independent GDAL read of the DEM. Works on a throwaway copy, so the real
project's survey data is never touched. Call totoro.qgisenv.start_qgis() first."""
import atexit
import os
import re
import shutil
import tempfile
import zipfile

from osgeo import gdal, osr

from . import say

gdal.UseExceptions()


def check(project_dir):
    from qgis.core import QgsProject, QgsVectorLayer, QgsVectorLayerUtils, QgsGeometry
    problems = []
    qgz = os.path.join(project_dir, "field_survey.qgz")
    with zipfile.ZipFile(qgz) as z:
        qgs = next(z.read(n).decode("utf-8") for n in z.namelist() if n.endswith(".qgs"))
    m = re.search(r'saveUser="([^"]*)"', qgs)
    if m and m.group(1):
        problems.append(f"username stamped in project (saveUser={m.group(1)!r}): run pipeline.py scrub")
    if re.search(r"<datasource>(?:[A-Za-z]:[\\/]|/)", qgs):
        problems.append("absolute file path in a layer datasource: project will break when copied")

    tmp = tempfile.mkdtemp(prefix="totoro_check_")
    # QGIS keeps some files open until it exits (and Windows cannot delete open files), so the temp copy is
    # removed at interpreter exit, after pipeline.py has shut QGIS down.
    atexit.register(_cleanup, tmp)
    work = os.path.join(tmp, "p")
    shutil.copytree(project_dir, work)
    proj = QgsProject.instance()
    proj.clear()
    if not proj.read(os.path.join(work, "field_survey.qgz")):
        return problems + ["project does not open"]
    for node in proj.layerTreeRoot().findLayers():
        lyr = node.layer()
        ok = lyr is not None and lyr.isValid()
        say(f"  {'ok ' if ok else 'BAD'} {'[x]' if node.isVisible() else '[ ]'} {node.name()}")
        if not ok:
            problems.append(f"layer does not load: {node.name()}")
    layers = list(proj.mapLayers().values())
    parcel = next((l for l in layers if l.name().startswith("Parcel ")), None)
    obs = next((l for l in layers if l.name().startswith("Observations")), None)
    dem = next((l for l in layers if l.name().startswith("DEM ")), None)
    from qgis.core import QgsMapLayer
    flag = getattr(QgsMapLayer, "Searchable", None) or QgsMapLayer.LayerFlag.Searchable
    searchable = sorted(l.name() for l in layers if l.flags() & flag)
    say(f"  searchable in QField: {', '.join(searchable)}")
    for l in layers:
        if l.flags() & flag and not isinstance(l, QgsVectorLayer):
            problems.append(f"raster/basemap layer is searchable: {l.name()}")
        if l.flags() & flag and l.name().startswith("Contours"):
            problems.append(f"contour layer is searchable (floods search results): {l.name()}")
    if parcel:
        label = parcel.displayExpression()
        say(f"  parcel search label: {next(parcel.getFeatures()).attribute('apn') if parcel.fields().indexOf('apn') >= 0 else '?'} via {label}")
        if "apn" not in label:
            problems.append("parcel is not labelled by APN, so QField search cannot find it by APN")
    if parcel and obs and dem:
        c = next(parcel.getFeatures()).geometry().pointOnSurface().asPoint()
        obs.startEditing()
        f = QgsVectorLayerUtils.createFeature(obs, QgsGeometry.fromPointXY(c), {}, obs.createExpressionContext())
        obs.addFeature(f)
        obs.commitChanges()
        auto = next(obs.getFeatures())["ground_elev_ft"]
        ds = gdal.Open(dem.source())
        wgs, utm = osr.SpatialReference(), osr.SpatialReference(wkt=ds.GetProjection())
        wgs.ImportFromEPSG(4326)
        wgs.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        x, y, _ = osr.CoordinateTransformation(wgs, utm).TransformPoint(c.x(), c.y())
        gt = ds.GetGeoTransform()
        px, py = int((x - gt[0]) / gt[1]), int((y - gt[3]) / gt[5])
        ref = float(ds.GetRasterBand(1).ReadAsArray(px, py, 1, 1)[0][0])
        ds = None
        say(f"  ground elevation at parcel: form {auto} ft, DEM {ref:.1f} ft")
        if auto is None or abs(float(auto) - ref) > 0.5:
            problems.append(f"automatic ground elevation {auto} disagrees with DEM {ref:.1f}")
    else:
        problems.append("parcel, observations or DEM layer missing")
    proj.clear()
    return problems


def _cleanup(tmp):
    left = []
    shutil.rmtree(tmp, onerror=lambda fn, path, exc: left.append(path))
    if left:
        say(f"  note: could not remove temporary copy {tmp} ({len(left)} file(s) still in use); safe to delete")
