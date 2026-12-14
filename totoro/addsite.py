"""Add a prepared site (totoro.site output) to a QField project, fully offline.

add(project_dir, site_dir, label) copies the data into <project_dir>/site/, adds styled layers and sets the
start view to the parcel. Call totoro.qgisenv.start_qgis() first.
"""
import json
import os
import shutil

from qgis.core import (
    Qgis, QgsMapLayer, QgsProject, QgsVectorLayer, QgsRasterLayer, QgsField,
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsReferencedRectangle,
    QgsRuleBasedRenderer, QgsLineSymbol, QgsFillSymbol, QgsPalLayerSettings,
    QgsTextFormat, QgsTextBufferSettings, QgsRuleBasedLabeling,
    QgsDefaultValue, QgsEditorWidgetSetup, QgsAttributeEditorField,
)
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor, QFont

from .project import PROJECT_FILE


def set_searchable(layer, on):
    """QField's search bar only looks in layers flagged Searchable (Project Properties > Data Sources)."""
    flag = getattr(QgsMapLayer, "Searchable", None) or QgsMapLayer.LayerFlag.Searchable
    flags = layer.flags() | flag if on else layer.flags() & ~flag
    if isinstance(flags, int):  # PyQt6 turns "& ~flag" into a plain int; Qt5 keeps the flags type
        flags = type(flag)(flags)
    layer.setFlags(flags)

FILES = ["contours.gpkg", "imagery.tif", "hillshade.tif", "dem_ft.tif", "site.json"]


def copy_data(SITE_DIR, OUT):
    """Copy site data into the project. The parcel is converted GeoJSON -> GeoPackage with GDAL, which closes
    files immediately. (A QGIS layer would keep the GeoJSON open until QGIS exits, and Windows cannot delete
    or replace an open file.)"""
    os.makedirs(OUT, exist_ok=True)
    for f in FILES:
        shutil.copy2(os.path.join(SITE_DIR, f), os.path.join(OUT, f))
    from osgeo import gdal
    gdal.UseExceptions()
    ds = gdal.VectorTranslate(os.path.join(OUT, "parcel.gpkg"), os.path.join(SITE_DIR, "parcel.geojson"),
                              format="GPKG", layerName="parcel", datasetCreationOptions=["VERSION=1.2"])
    ds = None


def contour_layer(OUT, name, title, minor_w, index_w, max_scale=0):
    lyr = QgsVectorLayer(f"{OUT}/contours.gpkg|layername={name}", title, "ogr")
    assert lyr.isValid(), name
    root = QgsRuleBasedRenderer.Rule(None)
    for expr, w, lab in (('"is_index" = 1', index_w, "Index"), ("ELSE", minor_w, "Minor")):
        sym = QgsLineSymbol.createSimple({"line_color": "#ffd27a", "line_width": str(w),
                                          "line_width_unit": "MM", "capstyle": "round"})
        r = QgsRuleBasedRenderer.Rule(sym, 0, 0, None if expr == "ELSE" else expr, lab)
        if expr == "ELSE":
            r.setIsElse(True)
        root.appendChild(r)
    lyr.setRenderer(QgsRuleBasedRenderer(root))
    lyr.setOpacity(0.9)
    # labels on index lines only, e.g. 2,350'
    pal = QgsPalLayerSettings()
    pal.fieldName = "format_number(\"elev_ft\", 0) || ' ft'"
    pal.isExpression = True
    pal.placement = Qgis.LabelPlacement.Line
    tf = QgsTextFormat()
    font = QFont("Sans", 8)
    font.setBold(True)  # works on Qt5 (QGIS 3.x) and Qt6 (QGIS 4.x)
    tf.setFont(font)
    tf.setSize(8)
    tf.setColor(QColor("#fff4dc"))
    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(0.8)
    buf.setColor(QColor("#3a2a10"))
    tf.setBuffer(buf)
    pal.setFormat(tf)
    pal.repeatDistance = 80  # mm between repeated labels along a line
    lroot = QgsRuleBasedLabeling.Rule(None)
    lroot.appendChild(QgsRuleBasedLabeling.Rule(pal, 0, 0, '"is_index" = 1', "Index labels"))
    lyr.setLabeling(QgsRuleBasedLabeling(lroot))
    lyr.setLabelsEnabled(True)
    if max_scale:
        lyr.setScaleBasedVisibility(True)
        lyr.setMaximumScale(1)
        lyr.setMinimumScale(max_scale)
    return lyr


def add(project_dir, site_dir, label):
    PROJ_DIR, SITE_DIR = os.path.abspath(project_dir), os.path.abspath(site_dir)
    QGZ = os.path.join(PROJ_DIR, PROJECT_FILE)
    OUT = os.path.join(PROJ_DIR, "site")
    with open(os.path.join(SITE_DIR, "site.json"), encoding="utf-8") as f:
        info = json.load(f)
    proj = QgsProject.instance()
    proj.clear()
    if not proj.read(QGZ):
        raise SystemExit(f"cannot read {QGZ}")
    if any(l.name().startswith("Parcel ") for l in proj.mapLayers().values()):
        raise SystemExit(f"{QGZ} already has a site; build a fresh project for another site")
    copy_data(SITE_DIR, OUT)
    tree = proj.layerTreeRoot()

    # --- rasters
    img = QgsRasterLayer(f"{OUT}/imagery.tif", "Aerial imagery (offline, USGS/NAIP)")
    hs = QgsRasterLayer(f"{OUT}/hillshade.tif", "Hillshade (USGS lidar)")
    dem = QgsRasterLayer(f"{OUT}/dem_ft.tif", "DEM (ft, USGS lidar)")
    for r in (img, hs, dem):
        assert r.isValid(), r.name()
    hs.setOpacity(0.35)

    # --- parcel
    parcel = QgsVectorLayer(f"{OUT}/parcel.gpkg|layername=parcel", f"Parcel {label}", "ogr")
    assert parcel.isValid()
    fill = QgsFillSymbol.createSimple({"color": "0,0,0,0", "outline_color": "#ffef3a",
                                       "outline_width": "0.9", "outline_width_unit": "MM"})
    halo_sym = QgsFillSymbol.createSimple({"color": "0,0,0,0", "outline_color": "#000000",
                                           "outline_width": "1.6", "outline_width_unit": "MM"})
    fill.insertSymbolLayer(0, halo_sym.symbolLayer(0).clone())  # keep halo_sym alive while cloning
    parcel.renderer().setSymbol(fill)
    parcel.setReadOnly(True)
    # search: typing the APN (or part of it) in QField's search bar finds the parcel
    # (both "027-310-011" and "027310011" match; concat() never turns the label NULL)
    parcel.setDisplayExpression(
        "concat('APN ', \"apn\", ' (', replace(\"apn\", '-', ''), ') - ', \"acres\", ' ac')")

    c5 = contour_layer(OUT, "contours_5ft", "Contours 5 ft (index 25 ft)", 0.25, 0.6)
    c2 = contour_layer(OUT, "contours_2ft", "Contours 2 ft (zoom in, index 10 ft)", 0.18, 0.45, max_scale=2500)

    # add without auto-placement, then order explicitly: data layers stay on top
    for lyr in (parcel, c2, c5, hs, dem, img):
        proj.addMapLayer(lyr, False)
    osm_node = next(n for n in tree.findLayers() if n.layer().providerType() == "wms")
    osm_idx = tree.children().index(osm_node)
    for i, lyr in enumerate((parcel, c2, c5, hs, img, dem)):
        tree.insertLayer(osm_idx + i, lyr)
    tree.findLayer(dem.id()).setItemVisibilityChecked(False)
    tree.findLayer(c2.id()).setItemVisibilityChecked(False)
    osm_node.setItemVisibilityChecked(False)  # offline-first; turn on when you have signal
    # keep search results clean: only the parcel and the survey layers are searchable
    for lyr in (c2, c5, hs, img, dem, osm_node.layer()):
        set_searchable(lyr, False)
    set_searchable(parcel, True)

    # --- ground elevation (lidar) on observations
    obs = next(l for l in proj.mapLayers().values() if l.name().startswith("Observations"))
    if obs.fields().indexOf("ground_elev_ft") < 0:
        assert obs.dataProvider().addAttributes([QgsField("ground_elev_ft", QVariant.Double)])
        obs.updateFields()
    i = obs.fields().indexOf("ground_elev_ft")
    obs.setFieldAlias(i, "Ground elevation (ft, lidar)")
    obs.setDefaultValueDefinition(i, QgsDefaultValue(
        f"round(raster_value('{dem.id()}', 1, transform($geometry, layer_property(@layer, 'crs'), "
        f"'{dem.crs().authid()}')), 1)", True))
    cfg = obs.editFormConfig()
    cfg.setReadOnly(i, True)
    auto = next(c for c in cfg.tabs() if c.name().startswith("Auto"))
    auto.addChildElement(QgsAttributeEditorField("ground_elev_ft", i, auto))
    obs.setEditFormConfig(cfg)
    obs.setEditorWidgetSetup(i, QgsEditorWidgetSetup("TextEdit", {}))

    # --- start view on the parcel (+ margin)
    ext = QgsCoordinateTransform(parcel.crs(), proj.crs(), proj).transformBoundingBox(parcel.extent())
    ext.scale(2.2)
    proj.viewSettings().setDefaultViewExtent(QgsReferencedRectangle(ext, proj.crs()))
    proj.setTitle(f"Field survey – APN {label}")

    if not proj.write(QGZ):
        raise SystemExit("project write failed")
    return QGZ
