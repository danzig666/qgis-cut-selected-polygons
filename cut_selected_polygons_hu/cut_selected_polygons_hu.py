# -*- coding: utf-8 -*-
import os
import traceback

from qgis.PyQt import QtGui, QtWidgets, QtCore
from qgis.core import QgsApplication, QgsProject, QgsVectorLayer

from .compat import QAction, GEOM_POLYGON, MSG_INFO, MSG_CRITICAL
from .cutter import CutError, CutParams, PolygonCutter
from .dialog import CutDialog, load_settings
from .i18n import tr

LOG_TAG = "CutSelectedPolygonsHU"


class CutSelectedPolygonsHU:
    def __init__(self, iface_):
        self.iface = iface_
        self.action = None
        self.toolbar = None
        self.menu_name = tr("Cut Selected Polygons")

    # ----------------------------------------------------------------- GUI
    def initGui(self):
        icon = QtGui.QIcon(os.path.join(os.path.dirname(__file__), "icons", "scissors.svg"))
        self.action = QAction(icon, tr("Cut Selected Polygons"), self.iface.mainWindow())
        self.action.setObjectName("CutSelectedPolygonsHU_Action")
        self.action.setToolTip(tr("Cut selected polygons with lines or polygons"))
        self.action.triggered.connect(self.run)
        self.iface.addPluginToVectorMenu(self.menu_name, self.action)
        self.toolbar = self.iface.addToolBar(tr("Cut polygons"))
        self.toolbar.setObjectName("CutSelectedPolygonsHU_Toolbar")
        self.toolbar.addAction(self.action)

    def unload(self):
        if self.action:
            self.iface.removePluginVectorMenu(self.menu_name, self.action)
            if self.toolbar:
                self.toolbar.removeAction(self.action)
            self.action.deleteLater()
            self.action = None
        if self.toolbar:
            self.iface.mainWindow().removeToolBar(self.toolbar)
            self.toolbar.deleteLater()
            self.toolbar = None

    # ------------------------------------------------------------- helpers
    def _bar(self):
        return self.iface.messageBar()

    def info(self, text):
        self._bar().pushMessage(tr("Cut polygons"), text, level=MSG_INFO, duration=3)
        QgsApplication.processEvents()

    # ---------------------------------------------------------------- run
    def run(self):
        title = tr("Cut polygons")
        polylayer = self.iface.layerTreeView().currentLayer()
        if not isinstance(polylayer, QgsVectorLayer) or polylayer.geometryType() != GEOM_POLYGON:
            self._bar().pushWarning(title, tr("Please select a polygon layer in the Layers panel (the features to cut)."))
            return

        dlg = CutDialog(polylayer, self.iface.mainWindow())
        if not dlg.exec():
            return
        dlg.saveSettings()
        cutter_layer = dlg.selectedCutterLayer()
        if cutter_layer is None:
            self._bar().pushWarning(title, tr("No cutter layer selected."))
            return

        s = load_settings()

        selected = list(polylayer.selectedFeatureIds())
        if not selected:
            self._bar().pushWarning(title, tr("No selection: cutting all features touched by the cutter layer."))

        params = CutParams(snap_tolerance=s["snap_tol"], extend_start=s["extend_start"],
                           extend_end=s["extend_end"], cutter_selected_only=s["cutter_selected_only"],
                           min_area=s["min_area"])
        QtWidgets.QApplication.setOverrideCursor(QtGui.QCursor(QtCore.Qt.CursorShape.WaitCursor))
        try:
            cutter = PolygonCutter(polylayer, cutter_layer, params, log=self.info)
            result = cutter.run(selected or None)
            QtWidgets.QApplication.restoreOverrideCursor()
            self._report(cutter, result, polylayer, s["preview_only"])
        except CutError as e:
            QtWidgets.QApplication.restoreOverrideCursor()
            self._bar().pushCritical(tr("Cut polygons - error"), str(e))
        except Exception as e:  # unexpected: log traceback
            QtWidgets.QApplication.restoreOverrideCursor()
            QgsApplication.messageLog().logMessage(traceback.format_exc(), LOG_TAG, MSG_CRITICAL)
            self._bar().pushCritical(tr("Cut polygons - error"), str(e))

    def _report(self, cutter, result, polylayer, preview_only):
        title = tr("Cut polygons")
        if not result.candidate_ids:
            self._bar().pushWarning(title, tr("No features are touched by the cutter layer - nothing to do."))
            return
        if not result.changed_ids:
            self._bar().pushWarning(title, tr("None of the {n} examined features were cut - nothing changed.")
                                    .format(n=len(result.candidate_ids)))
            return
        sliver = tr(" ({n} sliver pieces dropped)").format(n=result.dropped_slivers) if result.dropped_slivers else ""
        if preview_only:
            layer = cutter.to_preview_layer(result, tr("{name} - cut preview").format(name=polylayer.name()))
            QgsProject.instance().addMapLayer(layer)
            self._bar().pushSuccess(tr("Cut polygons (preview)"), tr(
                "Preview created: {pieces} pieces from {changed} cut features. The original layer is unchanged."
            ).format(pieces=result.piece_count, changed=len(result.changed_ids)) + sliver)
            return
        n = cutter.apply(result, tr("Cut polygons"))
        polylayer.removeSelection()
        polylayer.triggerRepaint()
        self._bar().pushSuccess(title, tr(
            "Done! {changed} of {examined} features were cut into {pieces} pieces. "
            "The layer is still in edit mode - check the result, then save or undo (Ctrl+Z)."
        ).format(changed=len(result.changed_ids), examined=len(result.candidate_ids), pieces=n) + sliver)
