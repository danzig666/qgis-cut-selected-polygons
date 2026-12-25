# -*- coding: utf-8 -*-
"""Headless tests on synthetic data.

Run with the QGIS Python (Windows examples):
  "C:\\Program Files\\QGIS 3.44.9\\bin\\python-qgis-ltr.bat" tests\\run_tests.py
  "C:\\Program Files\\QGIS 4.4.0\\bin\\python-qgis.bat"      tests\\run_tests.py
"""
import os
import shutil
import sys
import tempfile
import traceback

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DIR = os.path.join(os.path.dirname(HERE), "cut_selected_polygons_hu")
sys.path.insert(0, os.path.dirname(PLUGIN_DIR))
PKG = os.path.basename(PLUGIN_DIR)

from qgis.core import (  # noqa: E402
    Qgis, QgsApplication, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFeature,
    QgsField, QgsFields, QgsGeometry, QgsMemoryProviderUtils, QgsProject, QgsSettings,
    QgsVectorFileWriter, QgsVectorLayer, QgsWkbTypes, QgsPointXY,
)
from qgis.PyQt import QtWidgets  # noqa: E402
from qgis.PyQt.QtCore import QVariant, QT_VERSION_STR  # noqa: E402

PROFILE = tempfile.mkdtemp(prefix="cutpoly_profile_")  # isolated settings: never touch the user's QGIS profile
from qgis.PyQt.QtCore import QSettings, QCoreApplication  # noqa: E402
# QGIS keeps its throw-away test profile in %APPDATA%\\cutpoly_test (locked while running,
# so it is removed at the start of the next run). The real QGIS profile is never used.
shutil.rmtree(os.path.join(os.environ.get("APPDATA", tempfile.gettempdir()), "cutpoly_test"), ignore_errors=True)
QCoreApplication.setOrganizationName("cutpoly_test")
QCoreApplication.setApplicationName("cutpoly_test")
QSettings.setDefaultFormat(QSettings.Format.IniFormat)
QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, PROFILE)
app = QgsApplication([], True)
QCoreApplication.setOrganizationName("cutpoly_test")
QCoreApplication.setApplicationName("cutpoly_test")
QgsApplication.initQgis()
SETTINGS_FILE = QgsSettings().fileName()
assert "cutpoly_test" in SETTINGS_FILE, SETTINGS_FILE  # never the real QGIS profile
prefix = os.environ.get("QGIS_PREFIX_PATH", "")
sys.path.append(os.path.join(prefix, "python", "plugins"))
import processing  # noqa: E402
from processing.core.Processing import Processing  # noqa: E402
Processing.initialize()

import importlib  # noqa: E402
plugin_pkg = importlib.import_module(PKG)
cutter_mod = importlib.import_module(PKG + ".cutter")
i18n = importlib.import_module(PKG + ".i18n")
dialog_mod = importlib.import_module(PKG + ".dialog")
main_mod = importlib.import_module(PKG + ".cut_selected_polygons_hu")
PolygonCutter, CutParams, CutError = cutter_mod.PolygonCutter, cutter_mod.CutParams, cutter_mod.CutError

EOV = QgsCoordinateReferenceSystem("EPSG:23700")
X0, Y0 = 650000.0, 230000.0  # somewhere in Hungary
TMP = tempfile.mkdtemp(prefix="cutpoly_")
RESULTS = []


def sq(x, y, s=100.0):
    x, y = X0 + x, Y0 + y
    return QgsGeometry.fromWkt(f"POLYGON(({x} {y},{x+s} {y},{x+s} {y+s},{x} {y+s},{x} {y}))")


def line(*pts):
    return QgsGeometry.fromWkt("LINESTRING(" + ",".join(f"{X0+a} {Y0+b}" for a, b in pts) + ")")


def fields_target():
    f = QgsFields()
    f.append(QgsField("hrsz", QVariant.String))
    f.append(QgsField("zone", QVariant.String))
    f.append(QgsField("num", QVariant.Int))
    return f


def make_target(kind="memory"):
    """3x3 grid of 100 m squares + one multipart feature. Square 0 has NULL hrsz."""
    geoms = [sq(c * 100, r * 100) for r in range(3) for c in range(3)]
    multi = QgsGeometry.fromWkt(
        f"MULTIPOLYGON((({X0+400} {Y0},{X0+500} {Y0},{X0+500} {Y0+100},{X0+400} {Y0+100},{X0+400} {Y0})),"
        f"(({X0+400} {Y0+200},{X0+500} {Y0+200},{X0+500} {Y0+300},{X0+400} {Y0+300},{X0+400} {Y0+200})))")
    mem = QgsMemoryProviderUtils.createMemoryLayer("target", fields_target(), QgsWkbTypes.MultiPolygon, EOV)
    feats = []
    for i, g in enumerate(geoms + [multi]):
        f = QgsFeature(mem.fields())
        g = QgsGeometry(g)
        g.convertToMultiType()
        f.setGeometry(g)
        f.setAttributes([None if i == 0 else f"{100 + i}", "Lke-1", i])
        feats.append(f)
    mem.dataProvider().addFeatures(feats)
    if kind == "memory":
        QgsProject.instance().addMapLayer(mem)
        return mem
    path = os.path.join(TMP, f"target_{len(os.listdir(TMP))}.gpkg")
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = "GPKG"
    QgsVectorFileWriter.writeAsVectorFormatV3(mem, path, QgsProject.instance().transformContext(), opts)
    lyr = QgsVectorLayer(path, "target_gpkg", "ogr")
    assert lyr.isValid()
    QgsProject.instance().addMapLayer(lyr)
    return lyr


def make_layer(name, wkb, geoms, crs=EOV):
    f = QgsFields()
    f.append(QgsField("hrsz", QVariant.String))  # same name as target field -> must not leak
    f.append(QgsField("kind", QVariant.String))
    lyr = QgsMemoryProviderUtils.createMemoryLayer(name, f, wkb, crs)
    feats = []
    for g in geoms:
        ft = QgsFeature(lyr.fields())
        ft.setGeometry(g)
        ft.setAttributes(["CUTTER", "x"])
        feats.append(ft)
    lyr.dataProvider().addFeatures(feats)
    QgsProject.instance().addMapLayer(lyr)
    return lyr


def total_area(layer, ids=None):
    return sum(f.geometry().area() for f in layer.getFeatures() if ids is None or f.id() in ids)


def by_num(layer):
    out = {}
    for f in layer.getFeatures():
        out.setdefault(f["num"], []).append(f)
    return out


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


def test(fn):
    name = fn.__name__
    try:
        fn()
        RESULTS.append((name, True, ""))
        print("PASS", name)
    except Exception:
        RESULTS.append((name, False, traceback.format_exc()))
        print("FAIL", name)
        print(traceback.format_exc())
    finally:
        QgsProject.instance().removeAllMapLayers()


# Line cutter set:
#  * vertical line x=50 through squares 0,3,6 (row-major: 0..2 bottom row)
#  * line in square 1 that stops 0.1 m short of the top edge (needs extension)
#  * closed ring inside square 4 (not touching the boundary) -> hole + island
#  * line along the outer edge of square 8 (x=300) -> touches, must not cut
#  * line crossing both parts of the multipart feature 9 (x=450)
def line_cutters():
    ring = f"LINESTRING({X0+130} {Y0+130},{X0+170} {Y0+130},{X0+170} {Y0+170},{X0+130} {Y0+170},{X0+130} {Y0+130})"
    return [line((50, -20), (50, 320)),
            line((150, -20), (150, 99.9)),
            QgsGeometry.fromWkt(ring),
            line((300, 200), (300, 300)),
            line((450, -20), (450, 320))]


@test
def test_line_cutter_no_selection():
    t = make_target()
    c = make_layer("lines", QgsWkbTypes.LineString, line_cutters())
    a0, n0 = total_area(t), t.featureCount()
    cutter = PolygonCutter(t, c, CutParams(0.2, 0.2, 0.2))
    res = cutter.run(None)
    check(sorted(res.changed_ids) == [1, 2, 4, 5, 7, 10], f"changed ids {sorted(res.changed_ids)}")  # memory fids start at 1
    check(9 in res.candidate_ids, "edge-touched square should be examined")
    n_new = cutter.apply(res)
    check(abs(total_area(t) - a0) < 1e-3, f"area changed {a0} -> {total_area(t)}")
    groups = by_num(t)
    check(len(groups[0]) == 2 and len(groups[3]) == 2 and len(groups[6]) == 2, "x=50 should halve 0,3,6")
    check(len(groups[1]) == 2, f"short line should cut after extension, got {len(groups[1])}")
    check(len(groups[4]) == 2, f"closed ring: hole + island expected, got {len(groups[4])}")
    check(len(groups[8]) == 1 and groups[8][0].id() == 9, "edge-touching square must stay untouched (same fid)")
    check(len(groups[9]) == 4, f"multipart cut into 4, got {len(groups[9])}")
    check(all(f["hrsz"] is None or (hasattr(f["hrsz"], "isNull") and f["hrsz"].isNull()) for f in groups[0]),
          "NULL hrsz feature pieces must be kept")
    check([f["hrsz"] for f in groups[3]] == ["103", "103"], "hrsz inherited by both pieces")
    check(all(f["zone"] == "Lke-1" for f in t.getFeatures()), "attributes inherited")
    check(t.fields().indexFromName("ovl_hrsz") == -1, "cutter fields must not leak")
    check(t.featureCount() == n0 - len(res.changed_ids) + n_new, "feature count")
    # undo restores everything in one step
    t.undoStack().undo()
    check(t.featureCount() == n0 and abs(total_area(t) - a0) < 1e-6, "undo should restore the original features")
    t.rollBack()


@test
def test_line_short_without_extension_does_not_cut():
    t = make_target()
    c = make_layer("lines", QgsWkbTypes.LineString, [line((150, -20), (150, 99.9))])
    res = PolygonCutter(t, c, CutParams(0.0, 0.0, 0.0)).run(None)
    check(res.changed_ids == [], f"dangling line must not cut, got {res.changed_ids}")


@test
def test_selection_mode():
    t = make_target()
    c = make_layer("lines", QgsWkbTypes.LineString, line_cutters())
    t.selectByIds([1, 3])  # square 0 (cut) and square 2 (not touched)
    res = PolygonCutter(t, c, CutParams()).run(list(t.selectedFeatureIds()))
    check(res.candidate_ids == [1, 3], f"candidates {res.candidate_ids}")
    check(res.changed_ids == [1], f"only square 0 should change, got {res.changed_ids}")


@test
def test_polygon_cutter():
    t = make_target()
    # overlaps squares 1,2 (bottom row) and sticks out below the grid; second cutter overlaps the first
    c = make_layer("polys", QgsWkbTypes.Polygon, [
        QgsGeometry.fromWkt(f"POLYGON(({X0+150} {Y0-50},{X0+250} {Y0-50},{X0+250} {Y0+50},{X0+150} {Y0+50},{X0+150} {Y0-50}))"),
        QgsGeometry.fromWkt(f"POLYGON(({X0+200} {Y0-50},{X0+280} {Y0-50},{X0+280} {Y0+80},{X0+200} {Y0+80},{X0+200} {Y0-50}))"),
    ])
    a0 = total_area(t)
    cutter = PolygonCutter(t, c, CutParams())
    res = cutter.run(None)
    check(sorted(res.changed_ids) == [2, 3], f"changed {res.changed_ids}")
    cutter.apply(res)
    check(abs(total_area(t) - a0) < 1e-3, f"area must be conserved (no outside pieces, no overlaps): {a0} vs {total_area(t)}")
    check(all(QgsGeometry.unaryUnion([sq(0, 0, 500).buffer(0, 1), sq(0, 100, 500)]).contains(f.geometry().buffer(-0.01, 1))
              for f in t.getFeatures()), "no piece outside the grid")
    t.rollBack()


@test
def test_zero_tolerances_overlapping_lines():
    t = make_target()
    # two identical overlapping lines + a line crossing them: must still cut, no duplicates
    c = make_layer("lines", QgsWkbTypes.LineString, [line((50, -20), (50, 120)), line((50, -20), (50, 120)),
                                                     line((-20, 50), (120, 50))])
    a0 = total_area(t)
    cutter = PolygonCutter(t, c, CutParams(0.0, 0.0, 0.0))
    res = cutter.run(None)
    cutter.apply(res)
    check(len(by_num(t)[0]) == 4, f"cross should give 4 pieces, got {len(by_num(t)[0])}")
    check(abs(total_area(t) - a0) < 1e-3, "area conserved")
    t.rollBack()


@test
def test_crossing_and_t_junction_default_params():
    t = make_target()
    c = make_layer("lines", QgsWkbTypes.LineString, [
        line((50, -20), (50, 120)), line((-20, 50), (120, 50)),   # "+" through square 0
        line((150, -20), (150, 120)), line((150, 30), (199.9, 30)),  # "T" in square 1, stem stops 0.1 short
    ])
    a0 = total_area(t)
    cutter = PolygonCutter(t, c, CutParams())
    cutter.apply(cutter.run(None))
    g = by_num(t)
    check(len(g[0]) == 4, f"'+' should give 4 pieces, got {len(g[0])}")
    check(len(g[1]) == 3, f"'T' should give 3 pieces, got {len(g[1])}")
    check(abs(total_area(t) - a0) < 1e-3, "area conserved")
    t.rollBack()


@test
def test_cutter_in_other_crs():
    t = make_target()
    wgs = QgsCoordinateReferenceSystem("EPSG:4326")
    xf = QgsCoordinateTransform(EOV, wgs, QgsProject.instance())
    g = line((50, -20), (50, 320))
    g.transform(xf)
    c = make_layer("lines_wgs", QgsWkbTypes.LineString, [g], crs=wgs)
    res = PolygonCutter(t, c, CutParams()).run(None)
    check(sorted(res.changed_ids) == [1, 4, 7], f"reprojected cutter should cut 0,3,6: {res.changed_ids}")


@test
def test_cutter_selected_only():
    t = make_target()
    c = make_layer("lines", QgsWkbTypes.LineString, line_cutters())
    c.selectByIds([1])  # only the x=50 line
    res = PolygonCutter(t, c, CutParams(cutter_selected_only=True)).run(None)
    check(sorted(res.changed_ids) == [1, 4, 7], f"got {res.changed_ids}")
    c.removeSelection()
    try:
        PolygonCutter(t, c, CutParams(cutter_selected_only=True)).run(None)
        check(False, "should raise without cutter selection")
    except CutError:
        pass


@test
def test_gpkg_target_commit():
    t = make_target("gpkg")
    c = make_layer("lines", QgsWkbTypes.LineString, line_cutters())
    a0, n0 = total_area(t), t.featureCount()
    cutter = PolygonCutter(t, c, CutParams())
    res = cutter.run(None)
    n_new = cutter.apply(res)
    check(t.commitChanges(), f"commit failed: {t.commitErrors()}")
    t2 = QgsVectorLayer(t.source(), "re", "ogr")
    check(t2.featureCount() == n0 - len(res.changed_ids) + n_new, "count after commit")
    check(abs(total_area(t2) - a0) < 1e-3, "area after commit")
    fids = [f["fid"] for f in t2.getFeatures()]
    check(len(fids) == len(set(fids)), "fids unique")
    check(all(QgsWkbTypes.isMultiType(f.geometry().wkbType()) for f in t2.getFeatures()), "multipolygon layer keeps multi type")


@test
def test_ordinary_fid_field_is_kept():
    """'fid' is a key in a GeoPackage only; elsewhere (or beside another key) it is user data."""
    def layer(kind):
        mem = QgsVectorLayer("MultiPolygon?crs=EPSG:23700&field=fid:string(20)&field=n:string(20)", "mem", "memory")
        f = QgsFeature(mem.fields())
        f.setGeometry(sq(0, 0))
        f.setAttributes(["A-77", "x"])
        mem.dataProvider().addFeatures([f])
        if kind != "memory":
            opts = QgsVectorFileWriter.SaveVectorOptions()
            opts.driverName = "GPKG" if kind == "gpkg" else "ESRI Shapefile"
            if kind == "gpkg":
                opts.layerOptions = ["FID=ogc_id"]
            path = os.path.join(TMP, "ordinary_fid." + kind)
            QgsVectorFileWriter.writeAsVectorFormatV3(mem, path, QgsProject.instance().transformContext(), opts)
            mem = QgsVectorLayer(path, kind, "ogr")
            check(mem.isValid() and "fid" in mem.fields().names(), f"{kind}: test layer")
        QgsProject.instance().addMapLayer(mem)
        return mem

    for kind in ("memory", "shp", "gpkg"):
        t = layer(kind)
        c = make_layer("line", QgsWkbTypes.LineString, [line((50, -10), (50, 110))])
        cutter = PolygonCutter(t, c, CutParams())
        cutter.apply(cutter.run(None))
        check(t.commitChanges(), f"{kind}: commit failed: {t.commitErrors()}")
        got = [(f["fid"], f["n"]) for f in t.getFeatures()]
        check(got == [("A-77", "x")] * 2, f"{kind}: {got}")


@test
def test_small_uncut_part_is_not_a_sliver():
    """min_area applies to the pieces of a cut, not to the untouched parts of a multipart feature."""
    def target():
        t = QgsVectorLayer("MultiPolygon?crs=EPSG:23700&field=n:string", "t", "memory")
        f = QgsFeature(t.fields())
        f.setGeometry(QgsGeometry.collectGeometry([sq(0, 0), sq(200, 0, 1)]))
        f.setAttributes(["x"])
        t.dataProvider().addFeatures([f])
        QgsProject.instance().addMapLayer(t)
        return t

    for lines, pieces in (([line((50, -10), (50, 110))], 3),
                          ([line((50, -10), (50, 110)), line((-10, 50), (110, 50))], 5)):
        t = target()
        a0 = total_area(t)
        cutter = PolygonCutter(t, make_layer("line", QgsWkbTypes.LineString, lines), CutParams(min_area=5))
        res = cutter.run(None)
        cutter.apply(res)
        check(t.featureCount() == pieces, f"{t.featureCount()} pieces, expected {pieces}")
        check(abs(total_area(t) - a0) < 1e-6, f"area {a0} -> {total_area(t)}")
        check(res.dropped_slivers == 0, "nothing was dropped")
        t.rollBack()
    # a real sliver is still dropped, and a feature that only loses a sliver stays untouched
    t = target()
    c = make_layer("line", QgsWkbTypes.LineString, [line((50, -10), (50, 110)), line((99.99, -10), (99.99, 110))])
    res = PolygonCutter(t, c, CutParams(min_area=5)).run(None)
    check((res.dropped_slivers, res.piece_count) == (1, 3), f"{res.dropped_slivers} / {res.piece_count}")
    c = make_layer("line", QgsWkbTypes.LineString, [line((99.99, -10), (99.99, 110))])
    check(PolygonCutter(t, c, CutParams(min_area=5)).run(None).changed_ids == [], "only a sliver: untouched")


@test
def test_preview_layer():
    t = make_target()
    c = make_layer("lines", QgsWkbTypes.LineString, line_cutters())
    cutter = PolygonCutter(t, c, CutParams())
    res = cutter.run(None)
    p = cutter.to_preview_layer(res, "preview")
    check(p.featureCount() == res.piece_count, "preview count")
    check([f.name() for f in p.fields()] == [f.name() for f in t.fields()], "preview fields = target fields")
    check(not t.isEditable() and t.featureCount() == 10, "target untouched by preview")


@test
def test_invalid_target_geometry_reported():
    t = make_target()
    bow = QgsGeometry.fromWkt(f"MULTIPOLYGON((({X0} {Y0+400},{X0+100} {Y0+500},{X0+100} {Y0+400},{X0} {Y0+500},{X0} {Y0+400})))")
    f = QgsFeature(t.fields())
    f.setGeometry(bow)
    f.setAttributes(["999", "x", 99])
    t.dataProvider().addFeatures([f])
    c = make_layer("lines", QgsWkbTypes.LineString, [line((50, 380), (50, 520))])
    try:
        PolygonCutter(t, c, CutParams()).run(None)
        check(False, "invalid geometry should raise CutError")
    except CutError as e:
        check("11" in str(e), str(e))


@test
def test_translations_and_gui():
    s = QgsSettings()
    s.setValue("locale/overrideFlag", True)
    for lang, expect in (("hu", "Kijelölt poligonok vágása"), ("en_US", "Cut Selected Polygons")):
        s.setValue("locale/userLocale", lang)
        check(i18n.tr("Cut Selected Polygons") == expect, f"{lang}: {i18n.tr('Cut Selected Polygons')}")
        t = make_target()
        c = make_layer("lines", QgsWkbTypes.LineString, line_cutters())
        dlg = dialog_mod.CutDialog(t)
        check(dlg.windowTitle() == expect, "dialog title")
        check(dlg.layerCombo.count() == 1, "target itself must not be offered as cutter")
        check(dlg.selectedCutterLayer() is c, "cutter preselected / resolved by id")
        dlg.saveSettings()
        QgsProject.instance().removeAllMapLayers()
    # every Hungarian key must be an actually used source string (catch typos)
    import ast
    consts, missing = set(), []
    for n in ("cutter.py", "dialog.py", "cut_selected_polygons_hu.py"):
        with open(os.path.join(PLUGIN_DIR, n), encoding="utf8") as fh:
            tree = ast.parse(fh.read())
        for c in ast.walk(tree):
            if isinstance(c, ast.Constant) and isinstance(c.value, str):
                consts.add(c.value)
            if (isinstance(c, ast.Call) and getattr(c.func, "id", "") == "tr" and c.args
                    and isinstance(c.args[0], ast.Constant) and c.args[0].value not in i18n._HU):
                missing.append(c.args[0].value)
    unused = [k for k in i18n._HU if k not in consts]
    check(not missing, f"tr() strings without Hungarian translation: {missing}")
    check(not unused, f"translation keys not found in sources: {unused}")
    # Desktop QGIS: the language actually loaded for the UI (QgsApplication.translation()) wins
    if hasattr(QgsApplication.instance(), "setTranslation"):
        s.setValue("locale/userLocale", "en_US")
        QgsApplication.instance().setTranslation("hu")
        check(i18n.ui_language() == "hu", f"translation hu, settings en -> {i18n.ui_language()}")
        s.setValue("locale/userLocale", "hu")
        QgsApplication.instance().setTranslation("en_US")
        check(i18n.ui_language() == "en", f"translation en, settings hu -> {i18n.ui_language()}")
        QgsApplication.instance().setTranslation("")
    else:
        print("   (setTranslation not available - desktop language branch not tested)")
    s.setValue("locale/overrideFlag", False)


class _Bar:
    def __init__(self):
        self.msgs = []

    def pushMessage(self, title, text, level=None, duration=None):
        self.msgs.append(("info", text))

    def __getattr__(self, name):  # pushWarning/pushCritical/pushSuccess
        return lambda title, text: self.msgs.append((name, text))


class _Iface:
    def __init__(self, layer):
        self.win = QtWidgets.QMainWindow()
        self.bar = _Bar()
        self._layer = layer
        self.menus = []

    def mainWindow(self): return self.win
    def messageBar(self): return self.bar
    def addToolBar(self, name): return self.win.addToolBar(name)
    def addPluginToVectorMenu(self, m, a): self.menus.append(a)
    def removePluginVectorMenu(self, m, a): self.menus.remove(a)

    def layerTreeView(self):
        lyr = self._layer
        return type("V", (), {"currentLayer": lambda self_: lyr})()


@test
def test_plugin_end_to_end():
    QgsSettings().setValue("locale/overrideFlag", True)
    QgsSettings().setValue("locale/userLocale", "hu")
    t = make_target()
    c = make_layer("lines", QgsWkbTypes.LineString, line_cutters())
    iface = _Iface(t)
    plugin = plugin_pkg.classFactory(iface)
    plugin.initGui()
    check(len(iface.win.findChildren(QtWidgets.QToolBar)) == 1, "one toolbar")
    orig_exec = dialog_mod.CutDialog.exec
    dialog_mod.CutDialog.exec = lambda self: 1  # accept immediately
    try:
        plugin.run()
    finally:
        dialog_mod.CutDialog.exec = orig_exec
    kinds = [k for k, _ in iface.bar.msgs]
    check("pushSuccess" in kinds, f"messages: {iface.bar.msgs}")
    check(any("Kész" in m for _, m in iface.bar.msgs), "Hungarian success message")
    check(t.isEditable() and t.featureCount() > 10, "edits in buffer")
    t.rollBack()
    plugin.unload()
    QgsApplication.processEvents()
    check(not [tb for tb in iface.win.findChildren(QtWidgets.QToolBar) if tb.objectName() == "CutSelectedPolygonsHU_Toolbar"
               and not tb.isHidden() and tb.parent() is iface.win and tb.actions()], "toolbar removed on unload")
    check(iface.menus == [], "menu entry removed")
    QgsSettings().setValue("locale/overrideFlag", False)


print(f"\nQGIS {Qgis.version()} / Qt {QT_VERSION_STR}")
failed = [r for r in RESULTS if not r[1]]
print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)} passed")
QgsProject.instance().clear()
QgsApplication.exitQgis()
del app
shutil.rmtree(TMP, ignore_errors=True)
shutil.rmtree(PROFILE, ignore_errors=True)
sys.exit(1 if failed else 0)
