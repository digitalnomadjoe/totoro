"""Start/stop a headless QGIS application, the same way on Windows, macOS and Linux."""
import os
import sys

_app = None


def start_qgis():
    """Initialise QGIS once. Needed before using providers (gpkg, xyz/wms, rasters) or writing projects."""
    global _app
    if _app is not None:
        return _app
    if sys.platform.startswith("linux"):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from osgeo import gdal  # noqa: F401  load GDAL before QGIS (avoids a library-loading clash in some Linux builds)
    from qgis.core import QgsApplication

    # Windows' python-qgis.bat and macOS' QGIS.app set QGIS_PREFIX_PATH; the Linux Flatpak installs to /app.
    prefix = os.environ.get("QGIS_PREFIX_PATH")
    if not prefix and os.path.isdir("/app/share/qgis"):
        prefix = "/app"
    if prefix:
        QgsApplication.setPrefixPath(prefix, True)
    _app = QgsApplication([], False)
    _app.initQgis()
    from qgis.core import QgsProviderRegistry
    if "ogr" not in QgsProviderRegistry.instance().providerList():
        raise RuntimeError("QGIS providers did not load: QGIS_PREFIX_PATH is wrong or unset "
                           "(run through qgis-python.cmd / qgis-python.sh)")
    return _app


def stop_qgis():
    global _app
    if _app is not None:
        _app.exitQgis()
        _app = None
