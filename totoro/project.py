"""Build an empty QField-ready QGIS project: observations (points + photos), lines, areas, GPS tracks.

build(out_dir) writes <out_dir>/field_survey.qgz + field_survey.gpkg + DCIM/ (photo folder).
Call totoro.qgisenv.start_qgis() first.
"""
import os

from qgis.core import (
    Qgis, QgsProject, QgsVectorLayer, QgsRasterLayer, QgsField,
    QgsFields, QgsVectorFileWriter, QgsCoordinateReferenceSystem,
    QgsCoordinateTransformContext, QgsWkbTypes, QgsEditorWidgetSetup,
    QgsDefaultValue, QgsFieldConstraints, QgsEditFormConfig,
    QgsAttributeEditorContainer, QgsAttributeEditorField,
)
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor

PROJECT_FILE = "field_survey.qgz"
DATA_FILE = "field_survey.gpkg"
WGS84 = QgsCoordinateReferenceSystem("EPSG:4326")

# Common attributes on every layer. (name, type, alias)
COMMON = [
    ("uuid", QVariant.String, "ID"),
    ("created", QVariant.DateTime, "Date / time"),
    ("surveyor", QVariant.String, "Surveyor"),
    ("category", QVariant.String, "Category"),
    ("name", QVariant.String, "Name / label"),
    ("notes", QVariant.String, "Notes"),
]

LAYERS = {
    "observations": dict(
        geom=QgsWkbTypes.Point, title="Observations (points)",
        categories=["Feature", "Hazard", "Asset", "Sighting", "Sample", "Other"],
        extra=[("photo", QVariant.String, "Photo 1"),
               ("photo2", QVariant.String, "Photo 2"),
               ("gps_accuracy_m", QVariant.Double, "GPS accuracy (m)"),
               ("altitude_m", QVariant.Double, "Altitude (m)")],
        color="#e4572e"),
    "lines": dict(
        geom=QgsWkbTypes.LineString, title="Lines",
        categories=["Trail", "Road", "Fence", "Stream", "Boundary", "Other"],
        extra=[("photo", QVariant.String, "Photo"),
               ("length_m", QVariant.Double, "Length (m)")],
        color="#2e86ab"),
    "areas": dict(
        geom=QgsWkbTypes.Polygon, title="Areas (polygons)",
        categories=["Plot", "Site", "Zone", "Habitat", "Building", "Other"],
        extra=[("photo", QVariant.String, "Photo"),
               ("area_m2", QVariant.Double, "Area (m²)")],
        color="#3bb273"),
    "tracks": dict(
        geom=QgsWkbTypes.LineStringZM, title="GPS tracks",
        categories=["Walk", "Drive", "Survey transect", "Other"],
        extra=[("length_m", QVariant.Double, "Length (m)")],
        color="#f2a541"),
}


def make_fields(spec):
    f = QgsFields()
    for name, typ, _ in COMMON + spec["extra"]:
        f.append(QgsField(name, typ))
    return f


def write_layers(OUT, GPKG):
    os.makedirs(os.path.join(OUT, "DCIM"), exist_ok=True)
    # keep the (empty) photo folder in git so the project folder is complete when cloned
    open(os.path.join(OUT, "DCIM", ".gitkeep"), "a").close()
    if os.path.exists(GPKG):
        raise SystemExit(f"{GPKG} exists; refusing to overwrite collected data")
    ctx = QgsCoordinateTransformContext()
    first = True
    for lname, spec in LAYERS.items():
        opts = QgsVectorFileWriter.SaveVectorOptions()
        opts.driverName = "GPKG"
        opts.datasourceOptions = ["VERSION=1.2"]  # GeoPackage 1.2: readable by older QGIS/QField
        opts.layerName = lname
        opts.actionOnExistingFile = (QgsVectorFileWriter.CreateOrOverwriteFile if first
                                     else QgsVectorFileWriter.CreateOrOverwriteLayer)
        w = QgsVectorFileWriter.create(GPKG, make_fields(spec), spec["geom"], WGS84, ctx, opts)
        err = w.hasError()
        del w
        if err:
            raise SystemExit(f"failed writing {lname}")
        first = False


def set_default(layer, field, expr, on_update=False):
    layer.setDefaultValueDefinition(layer.fields().indexOf(field), QgsDefaultValue(expr, on_update))


def set_widget(layer, field, wtype, cfg=None):
    layer.setEditorWidgetSetup(layer.fields().indexOf(field), QgsEditorWidgetSetup(wtype, cfg or {}))


def configure(layer, lname, spec):
    for name, _, alias in COMMON + spec["extra"]:
        layer.setFieldAlias(layer.fields().indexOf(name), alias)

    # Hidden/auto fields
    set_default(layer, "uuid", "uuid('WithoutBraces')")
    set_widget(layer, "uuid", "Hidden")
    set_default(layer, "created", "now()")
    set_widget(layer, "created", "DateTime", {
        "display_format": "yyyy-MM-dd HH:mm", "field_format": "yyyy-MM-dd HH:mm:ss",
        "calendar_popup": True, "allow_null": True})
    # QField: cloud user if logged in, else remember last value typed
    set_default(layer, "surveyor", "coalesce(@cloud_username, '')")
    cfg = layer.editFormConfig()
    cfg.setReuseLastValue(layer.fields().indexOf("surveyor"), True)
    cfg.setReuseLastValue(layer.fields().indexOf("category"), True)

    # Category dropdown
    set_widget(layer, "category", "ValueMap",
               {"map": [{c: c} for c in spec["categories"]]})
    layer.setFieldConstraint(layer.fields().indexOf("category"),
                             QgsFieldConstraints.ConstraintNotNull,
                             QgsFieldConstraints.ConstraintStrengthSoft)
    set_widget(layer, "notes", "TextEdit", {"IsMultiline": True, "UseHtml": False})

    # Photos: stored relative to the project, in DCIM/<layer>/
    for f in ("photo", "photo2"):
        if layer.fields().indexOf(f) < 0:
            continue
        set_widget(layer, f, "ExternalResource", {
            "DocumentViewer": 1, "DocumentViewerHeight": 0, "DocumentViewerWidth": 0,
            "FileWidget": True, "FileWidgetButton": True, "UseLink": False,
            "FullUrl": False, "RelativeStorage": 1, "StorageMode": 0,
            "PropertyCollection": {"name": None, "type": "collection", "properties": {
                "propertyRootPath": {"active": True, "type": 3,
                                     "expression": "@project_home || '/DCIM/" + lname + "'"}}},
        })

    # Auto-computed measurements (ellipsoidal, metres), refreshed on edit
    if layer.fields().indexOf("length_m") >= 0:
        set_default(layer, "length_m", "round($length, 1)", on_update=True)
        set_widget(layer, "length_m", "TextEdit")
        cfg.setReadOnly(layer.fields().indexOf("length_m"), True)
    if layer.fields().indexOf("area_m2") >= 0:
        set_default(layer, "area_m2", "round($area, 1)", on_update=True)
        cfg.setReadOnly(layer.fields().indexOf("area_m2"), True)
    if layer.fields().indexOf("gps_accuracy_m") >= 0:
        set_default(layer, "gps_accuracy_m", "round(@position_horizontal_accuracy, 1)")
        set_default(layer, "altitude_m", "round(z(@position_coordinate), 1)")
        cfg.setReadOnly(layer.fields().indexOf("gps_accuracy_m"), True)
        cfg.setReadOnly(layer.fields().indexOf("altitude_m"), True)

    # Drag-and-drop form: main fields first, auto fields in a collapsed group
    cfg.setLayout(QgsEditFormConfig.TabLayout)
    cfg.clearTabs()
    root = cfg.invisibleRootContainer()
    main = QgsAttributeEditorContainer("Details", root)
    main.setIsGroupBox(True)
    auto = QgsAttributeEditorContainer("Auto (GPS / measurements)", root)
    auto.setIsGroupBox(True)
    auto_names = {"uuid", "created", "length_m", "area_m2", "gps_accuracy_m", "altitude_m"}
    for name, _, _ in COMMON + spec["extra"]:
        tgt = auto if name in auto_names else main
        tgt.addChildElement(QgsAttributeEditorField(name, layer.fields().indexOf(name), tgt))
    root.addChildElement(main)
    root.addChildElement(auto)
    layer.setEditFormConfig(cfg)

    # QField's search bar matches this label: include name AND category so either finds the feature
    layer.setDisplayExpression("concat(coalesce(\"name\", 'unnamed'), ' - ', coalesce(\"category\", ''))")
    # photo paths would match searches like "jpg"; hide them from QField's per-layer search (QGIS 3.34+)
    flags = getattr(Qgis, "FieldConfigurationFlag", None)
    if flags is not None and hasattr(layer, "setFieldConfigurationFlag"):
        for f in ("photo", "photo2"):
            i = layer.fields().indexOf(f)
            if i >= 0:
                layer.setFieldConfigurationFlag(i, flags.NotSearchable, True)

    # Style
    sym = layer.renderer().symbol()
    sym.setColor(QColor(spec["color"]))
    if spec["geom"] == QgsWkbTypes.Point:
        sym.setSize(3.2)
    elif spec["geom"] == QgsWkbTypes.Polygon:
        sym.setOpacity(0.55)
    else:
        sym.symbolLayer(0).setWidth(0.9)


def build(out_dir):
    OUT = os.path.abspath(out_dir)
    GPKG = os.path.join(OUT, DATA_FILE)
    QGZ = os.path.join(OUT, PROJECT_FILE)
    write_layers(OUT, GPKG)
    proj = QgsProject.instance()
    proj.clear()
    proj.setTitle("Field survey")
    proj.setCrs(QgsCoordinateReferenceSystem("EPSG:3857"))
    proj.setEllipsoid("EPSG:7030")  # WGS84 ellipsoid → $length/$area in metres

    osm = QgsRasterLayer(
        "type=xyz&url=https://tile.openstreetmap.org/{z}/{x}/{y}.png&zmax=19&zmin=0",
        "OpenStreetMap (online)", "wms")
    if not osm.isValid():
        raise SystemExit("basemap layer invalid")
    proj.addMapLayer(osm)

    for lname in ("areas", "lines", "tracks", "observations"):
        spec = LAYERS[lname]
        lyr = QgsVectorLayer(f"{GPKG}|layername={lname}", spec["title"], "ogr")
        if not lyr.isValid():
            raise SystemExit(f"layer {lname} invalid")
        configure(lyr, lname, spec)
        proj.addMapLayer(lyr)

    proj.writeEntryBool("Paths", "/Absolute", False)  # relative paths → portable
    if not proj.write(QGZ):
        raise SystemExit("project write failed")
    return QGZ
