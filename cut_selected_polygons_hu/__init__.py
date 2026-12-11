# -*- coding: utf-8 -*-
from .cut_selected_polygons_hu import CutSelectedPolygonsHU

def classFactory(iface):
    return CutSelectedPolygonsHU(iface)
