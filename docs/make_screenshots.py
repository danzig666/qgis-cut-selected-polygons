# -*- coding: utf-8 -*-
"""Render the README screenshots from synthetic data (uses the plugin's own cutting code).

  set QT_QPA_PLATFORM=windows
  "C:\\Program Files\\QGIS 4.4.0\\bin\\python-qgis.bat" docs\\make_screenshots.py
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from qgis.core import (  # noqa: E402
    QgsApplication, QgsCoordinateReferenceSystem, QgsFeature, QgsField, QgsFields, QgsGeometry,
    QgsMapRendererCustomPainterJob, QgsMapSettings, QgsMemoryProviderUtils, QgsPalLayerSettings,
    QgsProject, QgsProperty, QgsRectangle, QgsSettings, QgsSymbolLayer, QgsTextBufferSettings,
    QgsTextFormat, QgsVectorLayerSimpleLabeling, QgsWkbTypes, QgsFillSymbol, QgsLineSymbol,
    QgsSingleSymbolRenderer,
)
from qgis.PyQt.QtCore import QCoreApplication, QSettings, QSize, Qt, QVariant, QRectF, QPointF  # noqa: E402
from qgis.PyQt.QtGui import QColor, QFont, QImage, QPainter, QPen, QPolygonF  # noqa: E402
from qgis.PyQt.QtWidgets import QApplication  # noqa: E402

shutil.rmtree(os.path.join(os.environ.get("APPDATA", tempfile.gettempdir()), "cutpoly_test"), ignore_errors=True)
QCoreApplication.setOrganizationName("cutpoly_test")
QCoreApplication.setApplicationName("cutpoly_test")
QSettings.setDefaultFormat(QSettings.Format.IniFormat)
app = QgsApplication([], True)
QCoreApplication.setOrganizationName("cutpoly_test")
QCoreApplication.setApplicationName("cutpoly_test")
QgsApplication.initQgis()
assert "cutpoly_test" in QgsSettings().fileName()
sys.path.append(os.path.join(os.environ.get("QGIS_PREFIX_PATH", ""), "python", "plugins"))
from processing.core.Processing import Processing  # noqa: E402
Processing.initialize()
QgsSettings().setValue("locale/overrideFlag", True)
QgsSettings().setValue("locale/userLocale", "en_US")
QApplication.setStyle("Fusion")
try:  # Qt >= 6.8: ignore the Windows dark mode for the screenshots
    QApplication.styleHints().setColorScheme(Qt.ColorScheme.Light)
except AttributeError:
    pass
QApplication.setPalette(QApplication.style().standardPalette())

from cut_selected_polygons_hu.cutter import PolygonCutter, CutParams  # noqa: E402
from cut_selected_polygons_hu.dialog import CutDialog  # noqa: E402

CRS = QgsCoordinateReferenceSystem("EPSG:23700")
X0, Y0 = 650000.0, 230000.0


def wkt_poly(pts):
    return QgsGeometry.fromWkt("POLYGON((" + ",".join(f"{X0+x} {Y0+y}" for x, y in pts + [pts[0]]) + "))")


def wkt_line(pts):
    return QgsGeometry.fromWkt("LINESTRING(" + ",".join(f"{X0+x} {Y0+y}" for x, y in pts) + ")")


def parcels_layer(name="parcels"):
    f = QgsFields()
    f.append(QgsField("hrsz", QVariant.String))
    lyr = QgsMemoryProviderUtils.createMemoryLayer(name, f, QgsWkbTypes.MultiPolygon, CRS)
    bottom = [0, 52, 108, 171, 233, 300]
    top = [0, 61, 117, 163, 241, 300]
    feats = []
    for i in range(5):
        g = wkt_poly([(bottom[i], 0), (bottom[i + 1], 0), (top[i + 1], 140), (top[i], 140)])
        ft = QgsFeature(lyr.fields())
        ft.setGeometry(g)
        ft.setAttributes([f"{412 + i}"])
        feats.append(ft)
    # second row
    for i, (a, b) in enumerate([(0, 95), (95, 190), (190, 300)]):
        ft = QgsFeature(lyr.fields())
        ft.setGeometry(wkt_poly([(a, 160), (b, 160), (b, 260), (a, 260)]))
        ft.setAttributes([f"{420 + i}"])
        feats.append(ft)
    lyr.dataProvider().addFeatures(feats)
    QgsProject.instance().addMapLayer(lyr)
    return lyr


def simple_layer(name, wkb, geoms):
    lyr = QgsMemoryProviderUtils.createMemoryLayer(name, QgsFields(), wkb, CRS)
    feats = []
    for g in geoms:
        ft = QgsFeature(lyr.fields())
        ft.setGeometry(g)
        feats.append(ft)
    lyr.dataProvider().addFeatures(feats)
    QgsProject.instance().addMapLayer(lyr)
    return lyr


def style_parcels(lyr, colored):
    sym = QgsFillSymbol.createSimple({"color": "#f3efe2", "outline_color": "#4a4a4a", "outline_width": "0.5"})
    if colored:
        sym.symbolLayer(0).setDataDefinedProperty(
            QgsSymbolLayer.Property.PropertyFillColor if hasattr(QgsSymbolLayer, "Property") else QgsSymbolLayer.PropertyFillColor,
            QgsProperty.fromExpression("color_hsl((($id * 73) % 360), 55, 82)"))
    lyr.setRenderer(QgsSingleSymbolRenderer(sym))
    pal = QgsPalLayerSettings()
    pal.fieldName = "hrsz"
    fmt = QgsTextFormat()
    fmt.setFont(QFont("Segoe UI"))
    fmt.setSize(11)
    buf = QgsTextBufferSettings()
    buf.setEnabled(True)
    buf.setSize(1)
    fmt.setBuffer(buf)
    pal.setFormat(fmt)
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(pal))
    lyr.setLabelsEnabled(True)


def style_cutter(lyr, polygon=False):
    if polygon:
        sym = QgsFillSymbol.createSimple({"color": "255,60,60,40", "outline_color": "#d62728",
                                          "outline_width": "0.9", "outline_style": "dash"})
    else:
        sym = QgsLineSymbol.createSimple({"color": "#d62728", "width": "0.9", "line_style": "dash"})
    lyr.setRenderer(QgsSingleSymbolRenderer(sym))


def render(layers, extent, size=(620, 520)):
    ms = QgsMapSettings()
    ms.setLayers(layers)
    ms.setDestinationCrs(CRS)
    ms.setOutputSize(QSize(*size))
    ms.setExtent(extent)
    ms.setBackgroundColor(QColor("white"))
    img = QImage(QSize(*size), QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    job = QgsMapRendererCustomPainterJob(ms, p)
    job.start()
    job.waitForFinished()
    p.end()
    return img


def side_by_side(left, right, left_title, right_title, out):
    pad, head = 24, 46
    w = left.width() + right.width() + pad * 3 + 40
    h = max(left.height(), right.height()) + head + pad
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    f = QFont("Segoe UI", 15)
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("#222222"))
    x2 = pad * 2 + left.width() + 40
    p.drawText(QRectF(pad, 8, left.width(), head - 8), Qt.AlignmentFlag.AlignCenter, left_title)
    p.drawText(QRectF(x2, 8, right.width(), head - 8), Qt.AlignmentFlag.AlignCenter, right_title)
    p.drawImage(pad, head, left)
    p.drawImage(x2, head, right)
    for x, im in ((pad, left), (x2, right)):
        p.setPen(QPen(QColor("#cccccc"), 1))
        p.drawRect(x, head, im.width() - 1, im.height() - 1)
    # arrow
    cy = head + left.height() / 2
    ax = pad + left.width() + pad / 2 + 4
    p.setPen(QPen(QColor("#555555"), 4))
    p.drawLine(QPointF(ax, cy), QPointF(ax + 26, cy))
    p.setBrush(QColor("#555555"))
    p.drawPolygon(QPolygonF([QPointF(ax + 36, cy), QPointF(ax + 24, cy - 9), QPointF(ax + 24, cy + 9)]))
    p.end()
    img.save(out)
    print("saved", out)


def scenario(name, cutter_geoms, polygon, out, left_title, right_title):
    QgsProject.instance().removeAllMapLayers()
    parcels = parcels_layer()
    cutter = simple_layer("cutter", QgsWkbTypes.Polygon if polygon else QgsWkbTypes.LineString, cutter_geoms)
    style_parcels(parcels, colored=False)
    style_cutter(cutter, polygon)
    extent = QgsRectangle(X0 - 25, Y0 - 25, X0 + 325, Y0 + 285)
    before = render([cutter, parcels], extent)
    pc = PolygonCutter(parcels, cutter, CutParams())
    res = pc.run(None)
    pc.apply(res)
    parcels.commitChanges()
    style_parcels(parcels, colored=True)
    after = render([parcels], extent)
    side_by_side(before, after, left_title, right_title, out)
    print(f"  {name}: {len(res.changed_ids)} parcels cut into {res.piece_count} pieces")


# 1) line cutter: regulation line across the block, a T-junction and a line ending 0.1 m short
scenario("lines", [
    wkt_line([(-15, 95), (120, 102), (315, 92)]),
    wkt_line([(140, 102 - 200 / 195 + 0.05), (152, 30), (233 + 8 * 30 / 140 - 0.1, 30)]),  # starts/ends 0.05 / 0.1 m short -> extended
    wkt_line([(40, 200), (60, 200), (60, 230), (40, 230), (40, 200)]),  # closed ring inside a parcel
], False, os.path.join(HERE, "line_cutter.png"), "Before: parcels + cutter lines", "After: pieces keep their attributes")

# 2) polygon cutter: two overlapping zones
scenario("polygons", [
    wkt_poly([(-20, 60), (130, 60), (130, 200), (-20, 200)]),
    wkt_poly([(75, 110), (260, 110), (260, 280), (75, 280)]),
], True, os.path.join(HERE, "polygon_cutter.png"), "Before: parcels + zone polygons", "After: cut along the zone outlines")

# 3) dialog
QgsProject.instance().removeAllMapLayers()
t = parcels_layer("parcels")
simple_layer("regulation lines", QgsWkbTypes.LineString, [wkt_line([(0, 0), (1, 1)])])
d = CutDialog(t)
d.show()
QgsApplication.processEvents()
d.grab().save(os.path.join(HERE, "dialog.png"))
d.close()
print("saved dialog.png")
QgsProject.instance().clear()
