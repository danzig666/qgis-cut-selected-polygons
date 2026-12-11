# -*- coding: utf-8 -*-
"""Small compatibility layer for QGIS 3 (Qt5 / PyQt5) and QGIS 4 (Qt6 / PyQt6).

Rules used throughout the plugin:
* Qt enums are always accessed fully scoped (``Qt.CaseSensitivity.CaseInsensitive``),
  which works on PyQt5 >= 5.11 and is mandatory on PyQt6.
* ``exec()`` is used instead of ``exec_()`` (removed in PyQt6).
* QGIS enums are taken from the new scoped ``Qgis.*`` enums when they exist, with a
  fallback to the old class-level aliases for older QGIS 3 releases.
"""
from qgis.core import Qgis, QgsWkbTypes, QgsMapLayer, QgsFeatureRequest

try:  # QAction lives in QtGui on Qt6, in QtWidgets on Qt5
    from qgis.PyQt.QtGui import QAction  # noqa: F401
except ImportError:  # pragma: no cover - old QGIS 3
    from qgis.PyQt.QtWidgets import QAction  # noqa: F401

try:
    GEOM_LINE = Qgis.GeometryType.Line
    GEOM_POLYGON = Qgis.GeometryType.Polygon
except AttributeError:  # QGIS < 3.30
    GEOM_LINE = QgsWkbTypes.LineGeometry
    GEOM_POLYGON = QgsWkbTypes.PolygonGeometry

try:
    LAYER_VECTOR = Qgis.LayerType.Vector
except AttributeError:  # QGIS < 3.30
    LAYER_VECTOR = QgsMapLayer.VectorLayer

try:
    GEOMCHECK_NONE = Qgis.InvalidGeometryCheck.NoCheck
except AttributeError:  # QGIS < 3.36
    GEOMCHECK_NONE = QgsFeatureRequest.GeometryNoCheck

MSG_INFO = Qgis.MessageLevel.Info
MSG_WARNING = Qgis.MessageLevel.Warning
MSG_CRITICAL = Qgis.MessageLevel.Critical
MSG_SUCCESS = Qgis.MessageLevel.Success
