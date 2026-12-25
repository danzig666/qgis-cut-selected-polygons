# -*- coding: utf-8 -*-
"""GUI-independent cutting logic (testable headless on QGIS 3 and QGIS 4)."""
from collections import OrderedDict

from qgis.core import (
    QgsCoordinateTransform,
    QgsFeature,
    QgsFeatureRequest,
    QgsField,
    QgsFields,
    QgsGeometry,
    QgsMemoryProviderUtils,
    QgsProcessingContext,
    QgsProcessingFeatureSourceDefinition,
    QgsProcessingFeedback,
    QgsProject,
    QgsVectorLayerUtils,
    QgsWkbTypes,
)
from qgis.PyQt.QtCore import QVariant
from qgis import processing

from .compat import GEOM_LINE, GEOM_POLYGON, GEOMCHECK_NONE
from .i18n import tr

MARKER_FIELD = "__cut_src_fid"
PART_FIELD = "__cut_src_part"


class CutError(Exception):
    """Error with a user-facing (already translated) message."""


class CutParams:
    def __init__(self, snap_tolerance=0.2, extend_start=0.2, extend_end=0.2,
                 cutter_selected_only=False, min_area=0.0):
        self.snap_tolerance = float(snap_tolerance)
        self.extend_start = float(extend_start)
        self.extend_end = float(extend_end)
        self.cutter_selected_only = bool(cutter_selected_only)
        self.min_area = float(min_area)


class CutResult:
    def __init__(self):
        self.candidate_ids = []      # source features examined
        self.changed_ids = []        # source features that were actually cut
        self.pieces = OrderedDict()  # source fid -> [QgsGeometry, ...] (changed only)
        self.dropped_slivers = 0

    @property
    def piece_count(self):
        return sum(len(v) for v in self.pieces.values())


def _qvariant_longlong():
    try:
        from qgis.PyQt.QtCore import QMetaType
        return QMetaType.Type.LongLong
    except (ImportError, AttributeError):  # pragma: no cover
        return QVariant.LongLong


def _make_marker_field(name=MARKER_FIELD):
    t = _qvariant_longlong()
    try:
        return QgsField(name, t)
    except TypeError:  # older QGIS 3: QgsField only accepts QVariant.Type
        return QgsField(name, QVariant.LongLong)


class PolygonCutter:
    """Cut polygons of ``target`` with the features of ``cutter``.

    ``run()`` does not touch ``target``; it returns a :class:`CutResult`.
    ``apply()`` writes the result into the target's edit buffer (undoable),
    ``to_preview_layer()`` builds a temporary memory layer instead.
    """

    MAX_SPLIT_PASSES = 10

    def __init__(self, target, cutter, params=None, feedback=None, log=None):
        self.target = target
        self.cutter = cutter
        self.params = params or CutParams()
        self.feedback = feedback or QgsProcessingFeedback()
        self.log = log or (lambda msg: None)
        self.context = QgsProcessingContext()
        self.context.setProject(QgsProject.instance())
        self.context.setInvalidGeometryCheck(GEOMCHECK_NONE)
        self.context.setFeedback(self.feedback)

    # ------------------------------------------------------------------ utils
    def _run(self, alg, params):
        params = dict(params)
        params.setdefault("OUTPUT", "TEMPORARY_OUTPUT")
        return processing.run(alg, params, context=self.context, feedback=self.feedback)["OUTPUT"]

    def _cutter_source(self):
        if self.params.cutter_selected_only:
            if self.cutter.selectedFeatureCount() == 0:
                raise CutError(tr("The cutter layer has no selected features."))
            return QgsProcessingFeatureSourceDefinition(self.cutter.id(), True)
        return self.cutter

    def _cutter_in_target_crs(self):
        """Cutter features reprojected to the target CRS (tolerances are in target units)."""
        src = self._cutter_source()
        if self.cutter.crs() != self.target.crs():
            self.log(tr("Reprojecting cutter layer to the target CRS..."))
            return self._run("native:reprojectlayer", {"INPUT": src, "TARGET_CRS": self.target.crs()})
        if isinstance(src, QgsProcessingFeatureSourceDefinition):
            return self._run("native:saveselectedfeatures", {"INPUT": self.cutter})
        return src

    def _cutter_geometries(self):
        """Cutter geometries transformed to the target CRS (Python side, for candidate search)."""
        xform = None
        if self.cutter.crs() != self.target.crs():
            xform = QgsCoordinateTransform(self.cutter.crs(), self.target.crs(), QgsProject.instance())
        feats = (self.cutter.getSelectedFeatures() if self.params.cutter_selected_only
                 else self.cutter.getFeatures())
        geoms = []
        for f in feats:
            g = QgsGeometry(f.geometry())
            if g.isNull() or g.isEmpty():
                continue
            if xform is not None:
                g.transform(xform)
            geoms.append(g)
        return geoms

    def find_candidates(self, selected_ids=None):
        """Selected ids if given, otherwise target features intersecting the cutter."""
        if selected_ids:
            return sorted(selected_ids)
        ids = set()
        for g in self._cutter_geometries():
            engine = QgsGeometry.createGeometryEngine(g.constGet())
            engine.prepareGeometry()
            req = QgsFeatureRequest().setFilterRect(g.boundingBox()).setNoAttributes()
            for f in self.target.getFeatures(req):
                if f.id() in ids or not f.hasGeometry():
                    continue
                if engine.intersects(f.geometry().constGet()):
                    ids.add(f.id())
        return sorted(ids)

    def _source_copy(self, fids):
        """Memory layer with the candidate polygons (single part) + marker fields holding the original fid and part number."""
        wkb = QgsWkbTypes.singleType(self.target.wkbType())
        mem = QgsMemoryProviderUtils.createMemoryLayer("cut_src", QgsFields(), wkb, self.target.crs())
        mem.dataProvider().addAttributes([_make_marker_field(), _make_marker_field(PART_FIELD)])
        mem.updateFields()
        invalid = []
        feats = []
        for f in self.target.getFeatures(QgsFeatureRequest().setFilterFids(fids).setNoAttributes()):
            g = f.geometry()
            if g.isNull() or g.isEmpty():
                continue
            if not g.isGeosValid():
                invalid.append(f.id())
                continue
            for n, part in enumerate(g.asGeometryCollection() if g.isMultipart() else [g]):
                nf = QgsFeature(mem.fields())
                nf.setGeometry(part)
                nf.setAttributes([f.id(), n])
                feats.append(nf)
        if invalid:
            shown = ", ".join(str(i) for i in invalid[:20]) + (" ..." if len(invalid) > 20 else "")
            raise CutError(tr("Invalid geometries on the target layer (feature ids: {ids}). "
                              "Fix them first (e.g. Vector ▸ Geometry Tools ▸ Fix Geometries).").format(ids=shown))
        mem.dataProvider().addFeatures(feats)
        return mem

    # -------------------------------------------------------------- main step
    def run(self, selected_ids=None):
        gtype = self.cutter.geometryType()
        if gtype not in (GEOM_LINE, GEOM_POLYGON):
            raise CutError(tr("The cutter layer is neither a line nor a polygon layer."))
        if self.cutter.id() == self.target.id():
            raise CutError(tr("The cutter layer cannot be the layer being cut."))

        if self.params.cutter_selected_only and self.cutter.selectedFeatureCount() == 0:
            raise CutError(tr("The cutter layer has no selected features."))

        result = CutResult()
        self.log(tr("Collecting affected features..."))
        result.candidate_ids = self.find_candidates(selected_ids)
        if not result.candidate_ids:
            return result

        src = self._source_copy(result.candidate_ids)
        cutter = self._cutter_in_target_crs()

        if gtype == GEOM_LINE:
            self.log(tr("Fixing geometries (lines)..."))
            lines = self._run("native:fixgeometries", {"INPUT": cutter})
            lines = self._run("native:multiparttosingleparts", {"INPUT": lines})
            if self.params.snap_tolerance > 0:
                self.log(tr("Snapping lines to each other..."))
                lines = self._run("native:snapgeometries", {
                    "INPUT": lines, "REFERENCE_LAYER": lines,
                    "TOLERANCE": self.params.snap_tolerance, "BEHAVIOR": 3})
            if self.params.extend_start > 0 or self.params.extend_end > 0:
                self.log(tr("Extending lines..."))
                lines = self._run("native:extendlines", {
                    "INPUT": lines, "START_DISTANCE": self.params.extend_start,
                    "END_DISTANCE": self.params.extend_end})
        else:
            # Polygon cutter -> its outlines. (A plain union with overlapping cutter
            # polygons would create overlapping, i.e. duplicated, pieces.)
            self.log(tr("Fixing geometries (polygons)..."))
            polys = self._run("native:fixgeometries", {"INPUT": cutter})
            lines = self._run("native:polygonstolines", {"INPUT": polys})
            lines = self._run("native:multiparttosingleparts", {"INPUT": lines})

        # Split with the whole lines. They must NOT be dissolved/exploded first: that
        # breaks crossing lines into node-to-node pieces which no longer cross the
        # polygon, so a "+" or "T" shaped cut would not split anything.
        # splitwithlines is order dependent: a T-junction stem that is tried before the
        # line it ends on does not split, and is not retried. Repeat until stable.
        self.log(tr("Splitting with lines..."))
        out, prev_count = src, src.featureCount()
        for _ in range(self.MAX_SPLIT_PASSES):
            out = self._run("native:splitwithlines", {"INPUT": out, "LINES": lines})
            out = self._run("native:multiparttosingleparts", {"INPUT": out})
            if out.featureCount() == prev_count:
                break
            prev_count = out.featureCount()

        # Closed rings lying completely inside a polygon do not split it:
        # polygonize the noded line network and union it to cut those out too.
        self.log(tr("Dissolving..."))
        noded = self._run("native:dissolve", {"INPUT": lines, "FIELD": []})
        self.log(tr("Polygonizing closed lines..."))
        closed = self._run("native:polygonize", {"INPUT": noded, "KEEP_FIELDS": False})
        if closed.featureCount():
            self.log(tr("Union with closed polygons..."))
            out = self._run("native:union", {"INPUT": out, "OVERLAY": closed,
                                             "OVERLAY_FIELDS_PREFIX": "ovl_"})
            out = self._run("native:multiparttosingleparts", {"INPUT": out})

        self._collect(out, result)
        return result

    def _collect(self, out, result):
        idx = out.fields().indexFromName(MARKER_FIELD)
        part_idx = out.fields().indexFromName(PART_FIELD)
        if idx < 0 or part_idx < 0:  # should never happen
            raise CutError("internal error: marker field lost")
        pieces = OrderedDict((fid, {}) for fid in result.candidate_ids)  # fid -> {part number: geometries}
        for f in out.getFeatures():
            src_fid = f.attribute(idx)
            # pieces outside the original polygons (from the cutter) have no marker
            if src_fid is None or (hasattr(src_fid, "isNull") and src_fid.isNull()):
                continue
            src_fid = int(src_fid)
            if src_fid not in pieces:
                continue
            g = f.geometry()
            if g.isNull() or g.isEmpty() or QgsWkbTypes.geometryType(g.wkbType()) != GEOM_POLYGON:
                continue
            pieces[src_fid].setdefault(int(f.attribute(part_idx)), []).append(g)

        for fid, parts in pieces.items():
            geoms, cut = [], False
            for part in parts.values():
                kept = part
                if len(part) > 1:  # an uncut part is not a sliver, however small it is
                    kept = [g for g in part if g.area() > self.params.min_area]
                    result.dropped_slivers += len(part) - len(kept)
                cut = cut or len(kept) > 1
                geoms.extend(kept)
            if not cut:
                continue  # not cut -> leave the original feature untouched
            result.changed_ids.append(fid)
            result.pieces[fid] = geoms

    # ---------------------------------------------------------- output steps
    def _new_features(self, result, fields, pk_idx, default_clause):
        originals = {f.id(): f for f in self.target.getFeatures(QgsFeatureRequest().setFilterFids(result.changed_ids))}
        feats = []
        for fid, geoms in result.pieces.items():
            attrs = list(originals[fid].attributes())
            for i in pk_idx:
                attrs[i] = default_clause(i)
            for g in geoms:
                nf = QgsFeature(fields)
                nf.setAttributes(list(attrs))
                nf.setGeometry(QgsGeometry(g))
                feats.append(nf)
        return feats

    def apply(self, result, command_text="Cut polygons"):
        """Replace the cut features in the target's edit buffer (one undo step)."""
        layer = self.target
        if not result.changed_ids:
            return 0
        if not layer.isEditable() and not layer.startEditing():
            raise CutError(tr("The layer cannot be edited."))
        dp = layer.dataProvider()
        pk_idx = [i for i in dp.pkAttributeIndexes() if 0 <= i < layer.fields().count()]
        # gpkg 'fid' is not always reported as pk -> treat it the same way
        # (anywhere else 'fid' is an ordinary attribute, its values must be kept)
        fid_idx = layer.fields().indexFromName("fid")
        if fid_idx >= 0 and not pk_idx and dp.storageType() == "GPKG":
            pk_idx.append(fid_idx)

        def clause(i):
            c = dp.defaultValueClause(i)
            return c if c else None

        feats = self._new_features(result, layer.fields(), pk_idx, clause)
        feats = QgsVectorLayerUtils.makeFeaturesCompatible(feats, layer)

        layer.beginEditCommand(command_text)
        ok = layer.deleteFeatures(result.changed_ids) and layer.addFeatures(feats)
        if not ok:
            layer.destroyEditCommand()
            raise CutError(tr("Could not write the cut features into the layer; nothing was changed."))
        layer.endEditCommand()
        return len(feats)

    def to_preview_layer(self, result, name):
        layer = QgsMemoryProviderUtils.createMemoryLayer(name, self.target.fields(), self.target.wkbType(), self.target.crs())
        feats = self._new_features(result, layer.fields(), [], lambda i: None)
        feats = QgsVectorLayerUtils.makeFeaturesCompatible(feats, layer)
        layer.dataProvider().addFeatures(feats)
        layer.updateExtents()
        return layer
