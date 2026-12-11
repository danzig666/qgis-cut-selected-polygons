# -*- coding: utf-8 -*-
from qgis.PyQt import QtWidgets, QtCore
from qgis.core import QgsProject, QgsUnitTypes

from .compat import GEOM_LINE, GEOM_POLYGON, LAYER_VECTOR
from .i18n import tr

SETTINGS_PREFIX = "/CutSelectedPolygonsHU"  # kept for compatibility with existing projects


def _proj_get(key, default=""):
    return QgsProject.instance().readEntry(SETTINGS_PREFIX, key, default)[0]


def _proj_set(key, value):
    QgsProject.instance().writeEntry(SETTINGS_PREFIX, key, str(value))


def _proj_float(key, default):
    try:
        return float(_proj_get(key, str(default)))
    except (TypeError, ValueError):
        return float(default)


def _proj_bool(key, default):
    return _proj_get(key, "true" if default else "false").lower() == "true"


def load_settings():
    return {
        "snap_tol": _proj_float("snap_tol", 0.2),
        "extend_start": _proj_float("extend_start", 0.2),
        "extend_end": _proj_float("extend_end", 0.2),
        "min_area": _proj_float("min_area", 0.0),
        "cutter_layer_id": _proj_get("cutter_layer_id", ""),
        "cutter_layer_name": _proj_get("cutter_layer_name", ""),
        "cutter_selected_only": _proj_bool("cutter_selected_only", False),
        "preview_only": _proj_bool("preview_only", False),
    }


class CutDialog(QtWidgets.QDialog):
    def __init__(self, target_layer=None, parent=None):
        super().__init__(parent)
        self.target_layer = target_layer
        self.setWindowTitle(tr("Cut Selected Polygons"))
        self.resize(600, 580)

        units = tr("units")
        if target_layer is not None:
            try:
                units = QgsUnitTypes.toAbbreviatedString(target_layer.crs().mapUnits()) or units
            except Exception:
                pass

        # Searchable layer picker (item data = layer id, so duplicate names are fine)
        self.layerCombo = QtWidgets.QComboBox()
        self.layerCombo.setEditable(True)
        self.layerCombo.setInsertPolicy(QtWidgets.QComboBox.InsertPolicy.NoInsert)
        self.layerCombo.lineEdit().setPlaceholderText(tr("Search cutter layer..."))
        self.cutterSelectedCheck = QtWidgets.QCheckBox(tr("Only selected features of the cutter layer"))

        grp = QtWidgets.QGroupBox(tr("Settings"))
        form = QtWidgets.QFormLayout(grp)

        def spin(decimals=4):
            s = QtWidgets.QDoubleSpinBox()
            s.setDecimals(decimals)
            s.setRange(0.0, 999999.0)
            s.setSingleStep(0.1)
            s.setSuffix(" " + units)
            return s

        self.snapTolSpin = spin()
        self.extendStartSpin = spin()
        self.extendEndSpin = spin()
        self.minAreaSpin = spin(6)
        self.minAreaSpin.setSuffix(" " + units + "²")
        self.minAreaSpin.setSingleStep(0.01)

        self.previewCheck = QtWidgets.QCheckBox(tr("Preview only (result in a new temporary layer)"))

        form.addRow(tr("Snap tolerance:"), self.snapTolSpin)
        form.addRow(tr("Line extension - start:"), self.extendStartSpin)
        form.addRow(tr("Line extension - end:"), self.extendEndSpin)
        form.addRow(tr("Drop pieces smaller than:"), self.minAreaSpin)
        form.addRow("", self.previewCheck)

        self.infoLabel = QtWidgets.QTextBrowser()
        self.infoLabel.setHtml(tr("HELP_HTML"))
        self.infoLabel.setMinimumHeight(170)

        self.refreshBtn = QtWidgets.QPushButton(tr("Refresh layer list"))
        self.okBtn = QtWidgets.QPushButton(tr("Start cutting"))
        self.okBtn.setDefault(True)
        self.cancelBtn = QtWidgets.QPushButton(tr("Cancel"))

        btns = QtWidgets.QHBoxLayout()
        btns.addWidget(self.refreshBtn)
        btns.addStretch(1)
        btns.addWidget(self.okBtn)
        btns.addWidget(self.cancelBtn)

        layout = QtWidgets.QVBoxLayout(self)
        if target_layer is not None:
            layout.addWidget(QtWidgets.QLabel(tr("Target layer: {name}").format(name=target_layer.name())))
        layout.addWidget(QtWidgets.QLabel(tr("Cutter layer (line or polygon):")))
        layout.addWidget(self.layerCombo)
        layout.addWidget(self.cutterSelectedCheck)
        layout.addWidget(grp)
        layout.addWidget(self.infoLabel)
        layout.addLayout(btns)

        self.cancelBtn.clicked.connect(self.reject)
        self.okBtn.clicked.connect(self.accept)
        self.refreshBtn.clicked.connect(self.populateLayers)

        self.populateLayers()
        self.loadSettings()

    # ------------------------------------------------------------------
    def populateLayers(self):
        current = self.selectedCutterLayer()
        self.layerCombo.clear()
        target_id = self.target_layer.id() if self.target_layer is not None else None
        layers = []
        for lyr in QgsProject.instance().mapLayers().values():
            if lyr.type() != LAYER_VECTOR or lyr.id() == target_id:
                continue
            if lyr.geometryType() in (GEOM_LINE, GEOM_POLYGON):
                layers.append(lyr)
        layers.sort(key=lambda l: l.name().lower())
        for lyr in layers:
            self.layerCombo.addItem(lyr.name(), lyr.id())

        names = [l.name() for l in layers]
        comp = QtWidgets.QCompleter(names, self.layerCombo)
        comp.setCaseSensitivity(QtCore.Qt.CaseSensitivity.CaseInsensitive)
        comp.setFilterMode(QtCore.Qt.MatchFlag.MatchContains)
        comp.setCompletionMode(QtWidgets.QCompleter.CompletionMode.PopupCompletion)
        self.layerCombo.setCompleter(comp)
        if current is not None:
            self._selectLayerId(current.id())

    def _selectLayerId(self, layer_id):
        ix = self.layerCombo.findData(layer_id)
        if ix >= 0:
            self.layerCombo.setCurrentIndex(ix)
            return True
        return False

    def selectedCutterLayer(self):
        text = self.layerCombo.currentText().strip()
        if not text:
            return None
        ix = self.layerCombo.currentIndex()
        if ix < 0 or self.layerCombo.itemText(ix) != text:  # typed text, not picked from list
            ix = self.layerCombo.findText(text, QtCore.Qt.MatchFlag.MatchFixedString)
        if ix < 0:
            return None
        return QgsProject.instance().mapLayer(self.layerCombo.itemData(ix))

    def loadSettings(self):
        s = load_settings()
        self.snapTolSpin.setValue(s["snap_tol"])
        self.extendStartSpin.setValue(s["extend_start"])
        self.extendEndSpin.setValue(s["extend_end"])
        self.minAreaSpin.setValue(s["min_area"])
        self.cutterSelectedCheck.setChecked(s["cutter_selected_only"])
        self.previewCheck.setChecked(s["preview_only"])
        if not (s["cutter_layer_id"] and self._selectLayerId(s["cutter_layer_id"])):
            if s["cutter_layer_name"]:
                ix = self.layerCombo.findText(s["cutter_layer_name"], QtCore.Qt.MatchFlag.MatchExactly)
                if ix >= 0:
                    self.layerCombo.setCurrentIndex(ix)

    def saveSettings(self):
        lyr = self.selectedCutterLayer()
        _proj_set("snap_tol", self.snapTolSpin.value())
        _proj_set("extend_start", self.extendStartSpin.value())
        _proj_set("extend_end", self.extendEndSpin.value())
        _proj_set("min_area", self.minAreaSpin.value())
        _proj_set("cutter_layer_id", lyr.id() if lyr else "")
        _proj_set("cutter_layer_name", lyr.name() if lyr else self.layerCombo.currentText().strip())
        _proj_set("cutter_selected_only", "true" if self.cutterSelectedCheck.isChecked() else "false")
        _proj_set("preview_only", "true" if self.previewCheck.isChecked() else "false")
