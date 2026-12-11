# -*- coding: utf-8 -*-
"""Minimal translation helper.

Source strings are English. When the QGIS user interface runs in Hungarian the
Hungarian text from ``_HU`` is returned. A plain dictionary is used instead of
Qt ``.ts``/``.qm`` files, so no ``lrelease`` build step is needed and it works
the same way on Qt5 and Qt6.

To add a language, add a dictionary and register it in ``_CATALOGS``.
"""
from qgis.core import QgsApplication, QgsSettings
from qgis.PyQt.QtCore import QLocale


def ui_language():
    """Two-letter language code of the QGIS user interface (e.g. 'en', 'hu')."""
    loc = ""
    try:  # language QGIS actually loaded for its own UI (set by the desktop app)
        app = QgsApplication.instance()
        loc = (app.translation() if app is not None else "") or ""
    except Exception:
        loc = ""
    if not loc:
        try:
            s = QgsSettings()
            if s.value("locale/overrideFlag", False, type=bool):
                loc = s.value("locale/userLocale", "") or ""
            else:
                loc = QLocale.system().name()
        except Exception:  # pragma: no cover
            loc = QgsApplication.locale() or ""
    return (loc or "en")[:2].lower()


_HU = {
    # plugin / action
    "Cut Selected Polygons": "Kijelölt poligonok vágása",
    "Cut selected polygons with lines or polygons":
        "Kijelölt poligonok vágása vonalakkal/poligonokkal",
    "Cut polygons": "Vágás",
    "Cut polygons (preview)": "Vágás (előnézet)",
    "Cut polygons - error": "Vágás - hiba",
    # dialog
    "Cutter layer (line or polygon):": "Vágó réteg (vonal vagy poligon):",
    "Search cutter layer...": "Vágó réteg keresése...",
    "Only selected features of the cutter layer": "Csak a vágó réteg kijelölt elemei",
    "Settings": "Beállítások",
    "Snap tolerance:": "Snap tolerancia:",
    "Line extension - start:": "Vonalhosszabbítás - kezdő:",
    "Line extension - end:": "Vonalhosszabbítás - vég:",
    "Drop pieces smaller than:": "Ennél kisebb darabok elhagyása:",
    "Preview only (result in a new temporary layer)":
        "Csak előnézet (eredmény ideiglenes új rétegben)",
    "Refresh layer list": "Réteglista frissítése",
    "Start cutting": "Vágás indítása",
    "Cancel": "Mégse",
    "units": "egység",
    "Target layer: {name}": "Vágandó réteg: {name}",
    "HELP_HTML": (
        "<b>Használat:</b><br>"
        "• Állj arra a <b>poligon</b> rétegre, amelyen <b>kijelölt</b> elemeket szeretnél vágni.<br>"
        "• Válaszd ki a <b>vágó réteget</b> (vonal- vagy poligonréteg).<br>"
        "• Ha nincs kijelölés, a művelet a réteg azon elemein fut, amelyeket a vágó réteg <b>metsz</b>.<br>"
        "• Csak a ténylegesen kettévágott elemek cserélődnek; a többi érintetlen marad.<br>"
        "• A darabok az eredeti elem összes attribútumát öröklik.<br>"
        "• Eltérő vetület esetén a vágó réteg automatikusan átvetítődik; a tűrések a vágandó réteg mértékegységében értendők.<br>"
        "• Vonal vágónál: geometria-javítás → csattanás (snap) → vonalhosszabbítás → szétvágás (kereszteződő és T-csatlakozású vonalakkal is) → zárt vonalak poligonizálása + unió.<br>"
        "• Poligon vágónál: geometria-javítás → körvonalak → szétvágás + unió (átfedő vágó poligonok is helyesen).<br>"
        "• A beállítások a projektben elmentődnek.<br>"
        "• <b>Csak előnézet</b> módban az eredmény külön ideiglenes rétegbe kerül; az eredeti réteg nem módosul.<br>"
        "• A vágás egy lépésben visszavonható (Ctrl+Z), a réteg szerkesztési módban marad."
    ),
    # run-time messages
    "Please select a polygon layer in the Layers panel (the features to cut).":
        "Kérlek állj egy poligon rétegre a Rétegek panelen (ezen fut a művelet).",
    "No selection: cutting all features touched by the cutter layer.":
        "Nincs kijelölés: a vágó réteg által érintett összes elem vágása.",
    "No cutter layer selected.": "Nincs kiválasztott vágó réteg.",
    "The cutter layer has no selected features.": "A vágó rétegen nincs kijelölt elem.",
    "Reprojecting cutter layer to the target CRS...": "Vágó réteg átvetítése a vágandó réteg vetületébe...",
    "Collecting affected features...": "Érintett elemek gyűjtése...",
    "Invalid geometries on the target layer (feature ids: {ids}). "
    "Fix them first (e.g. Vector ▸ Geometry Tools ▸ Fix Geometries).":
        "Hibás geometriák a vágandó rétegen (elem azonosítók: {ids}). "
        "Előbb javítsd ki őket (pl. Vektor ▸ Geometria eszközök ▸ Geometriák javítása).",
    "The cutter layer is neither a line nor a polygon layer.":
        "A vágó réteg nem vonal és nem poligon.",
    "The cutter layer cannot be the layer being cut.":
        "A vágó réteg nem lehet azonos a vágandó réteggel.",
    "Fixing geometries (lines)...": "Geometria javítás (vonal)...",
    "Snapping lines to each other...": "Csattanás (snap) saját magára...",
    "Dissolving...": "Feloldás (dissolve)...",
    "Extending lines...": "Vonalhosszabbítás...",
    "Splitting with lines...": "Szétvágás vonalakkal...",
    "Polygonizing closed lines...": "Poligonizálás zárt vonalakból...",
    "Union with closed polygons...": "Unió a zárt poligonokkal...",
    "Fixing geometries (polygons)...": "Geometria javítás (poligon)...",
    "The layer cannot be edited.": "A réteg nem szerkeszthető.",
    "Could not write the cut features into the layer; nothing was changed.":
        "A vágott elemeket nem sikerült a rétegbe írni; nem történt módosítás.",
    "No features are touched by the cutter layer - nothing to do.":
        "Nincs a vágó réteg által érintett elem – nincs teendő.",
    "None of the {n} examined features were cut - nothing changed.":
        "A vizsgált {n} elem egyikét sem vágta el a vágó réteg – nem történt módosítás.",
    "{name} - cut preview": "{name} - vágás előnézet",
    "Preview created: {pieces} pieces from {changed} cut features. The original layer is unchanged.":
        "Előnézet létrehozva: {changed} elvágott elemből {pieces} darab. Az eredeti réteg változatlan.",
    "Done! {changed} of {examined} features were cut into {pieces} pieces. "
    "The layer is still in edit mode - check the result, then save or undo (Ctrl+Z).":
        "Kész! {examined} vizsgált elemből {changed} lett elvágva, {pieces} darabra. "
        "A réteg szerkesztési módban maradt – ellenőrizd, majd mentsd vagy vond vissza (Ctrl+Z).",
    " ({n} sliver pieces dropped)": " ({n} apró darab elhagyva)",
}

_HELP_EN = (
    "<b>Usage:</b><br>"
    "• Make the <b>polygon</b> layer whose <b>selected</b> features you want to cut the active layer.<br>"
    "• Choose the <b>cutter layer</b> (line or polygon layer).<br>"
    "• Without a selection, every feature <b>intersected</b> by the cutter layer is processed.<br>"
    "• Only features that are actually cut are replaced; the others stay untouched.<br>"
    "• The pieces inherit all attributes of the original feature.<br>"
    "• If the CRSs differ, the cutter is reprojected automatically; tolerances are in the target layer's units.<br>"
    "• Line cutter: fix geometries → snap → extend lines → split (crossing and T-junction lines work too) → polygonize closed lines + union.<br>"
    "• Polygon cutter: fix geometries → outlines → split + union (overlapping cutter polygons are handled).<br>"
    "• Settings are stored in the project.<br>"
    "• In <b>preview only</b> mode the result goes to a separate temporary layer; the original layer is not modified.<br>"
    "• The cut is a single undo step (Ctrl+Z); the layer stays in edit mode."
)

_CATALOGS = {"hu": _HU}


def tr(text):
    """Translate an English source string to the QGIS UI language."""
    cat = _CATALOGS.get(ui_language())
    if cat is not None and text in cat:
        return cat[text]
    if text == "HELP_HTML":
        return _HELP_EN
    return text
