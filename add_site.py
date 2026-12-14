"""Add a prepared parcel site (prep_site.sh output) to a QField project, fully offline.

Run inside the QGIS flatpak (see README):
  python3 add_site.py <project_dir> <site_data_dir> <label>
Copies data into <project_dir>/site/, adds styled layers, sets the start view to the parcel.
"""
import os
import shutil
import sys

from qgis.core import (
    Qgis, QgsApplication, QgsProject, QgsVectorLayer, QgsRasterLayer, QgsField,
    QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsReferencedRectangle,
    QgsRuleBasedRenderer, QgsLineSymbol, QgsFillSymbol, QgsPalLayerSettings,
    QgsTextFormat, QgsTextBufferSettings, QgsRuleBasedLabeling,
    QgsDefaultValue, QgsEditorWidgetSetup, QgsAttributeEditorField, QgsLayerTreeLayer,
)
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor, QFont

PROJ_DIR, SITE_DIR, LABEL = (os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), sys.argv[3])
QGZ = os.path.join(PROJ_DIR, "field_survey.qgz")
OUT = os.path.join(PROJ_DIR, "site")
FILES = ["parcel.geojson", "contours.gpkg", "imagery.tif", "hillshade.tif", "dem_ft.tif"]


def copy_data():
    os.makedirs(OUT, exist_ok=True)
    for f in FILES:
        shutil.copy2(os.path.join(SITE_DIR, f), os.path.join(OUT, f))
    # parcel as GeoPackage (GeoJSON is read-only-ish and slower on mobile)
    src = QgsVectorLayer(os.path.join(OUT, "parcel.geojson"), "p", "ogr")
    assert src.isValid()
    from qgis.core import QgsVectorFileWriter, QgsCoordinateTransformContext
    o = QgsVectorFileWriter.SaveVectorOptions()
    o.driverName = "GPKG"
    o.layerName = "parcel"
    err = QgsVectorFileWriter.writeAsVectorFormatV3(src, os.path.join(OUT, "parcel.gpkg"),
                                                    QgsCoordinateTransformContext(), o)
    assert err[0] == QgsVectorFileWriter.NoError, err
    os.remove(os.path.join(OUT, "parcel.geojson"))


def contour_layer(name, title, minor_w, index_w, max_scale=0):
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
    tf.setFont(QFont("Sans", 8, QFont.Weight.Bold))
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


def main():
    proj = QgsProject.instance()
    assert proj.read(QGZ), "cannot read project"
    copy_data()
    tree = proj.layerTreeRoot()

    # --- rasters
    img = QgsRasterLayer(f"{OUT}/imagery.tif", "Aerial imagery (offline, USGS/NAIP)")
    hs = QgsRasterLayer(f"{OUT}/hillshade.tif", "Hillshade (lidar 2022)")
    dem = QgsRasterLayer(f"{OUT}/dem_ft.tif", "DEM (ft, lidar 2022)")
    for r in (img, hs, dem):
        assert r.isValid(), r.name()
    hs.setOpacity(0.35)

    # --- parcel
    parcel = QgsVectorLayer(f"{OUT}/parcel.gpkg|layername=parcel", f"Parcel {LABEL}", "ogr")
    assert parcel.isValid()
    fill = QgsFillSymbol.createSimple({"color": "0,0,0,0", "outline_color": "#ffef3a",
                                       "outline_width": "0.9", "outline_width_unit": "MM"})
    halo_sym = QgsFillSymbol.createSimple({"color": "0,0,0,0", "outline_color": "#000000",
                                           "outline_width": "1.6", "outline_width_unit": "MM"})
    fill.insertSymbolLayer(0, halo_sym.symbolLayer(0).clone())  # keep halo_sym alive while cloning
    parcel.renderer().setSymbol(fill)
    parcel.setReadOnly(True)

    c5 = contour_layer("contours_5ft", "Contours 5 ft (index 25 ft)", 0.25, 0.6)
    c2 = contour_layer("contours_2ft", "Contours 2 ft (zoom in, index 10 ft)", 0.18, 0.45, max_scale=2500)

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

    # --- ground elevation (lidar) on observations
    obs = next(l for l in proj.mapLayers().values() if l.name().startswith("Observations"))
    if obs.fields().indexOf("ground_elev_ft") < 0:
        assert obs.dataProvider().addAttributes([QgsField("ground_elev_ft", QVariant.Double)])
        obs.updateFields()
    i = obs.fields().indexOf("ground_elev_ft")
    obs.setFieldAlias(i, "Ground elevation (ft, lidar)")
    obs.setDefaultValueDefinition(i, QgsDefaultValue(
        f"round(raster_value('{dem.id()}', 1, transform($geometry, layer_property(@layer, 'crs'), "
        f"'EPSG:26910')), 1)", True))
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
    proj.setTitle(f"Field survey – APN {LABEL}")

    assert proj.write(QGZ), "write failed"
    print("updated", QGZ)


if __name__ == "__main__":
    QgsApplication.setPrefixPath("/app", True)
    app = QgsApplication([], False)
    app.initQgis()
    try:
        main()
    finally:
        app.exitQgis()
