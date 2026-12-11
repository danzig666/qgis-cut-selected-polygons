# Cut Selected Polygons for QGIS

Split parcels, zones or any other polygons with a line or polygon layer in one click, keep every
attribute on every piece, and undo it in one step if you don't like the result.

![Line cutter: before and after](docs/line_cutter.png)

QGIS has a *Split Features* tool and a *Split with lines* algorithm, but in practice the cutter lines
never quite reach the parcel boundary, cross each other, end on another cutter line, or form closed
rings inside a parcel. This plugin cleans up the cutter first and then cuts only the polygons you
selected, directly in the layer's edit buffer.

Works on **QGIS 3.26 – 3.44 (Qt5)** and **QGIS 4.x (Qt6)**. The interface is **English**, or
**Hungarian** when QGIS runs in Hungarian.

## Features

- **Line or polygon cutter.** Polygon cutters are cut along their outlines, so overlapping cutter
  polygons work without creating duplicated pieces.
- **Tolerant line handling.** Cutter lines are snapped to each other and their ends are extended by
  a configurable distance, so a line that stops 10 cm short of the boundary still cuts.
  Crossing lines, T-junctions and closed rings inside a polygon (which cut out an island) all work.
- **Attributes are kept.** Every piece gets all attributes of the polygon it came from.
  Primary keys (e.g. the GeoPackage `fid`) get a new value.
- **Only what is really cut changes.** Polygons that the cutter merely touches keep their feature id
  and stay untouched. Nothing from the cutter that lies outside your polygons is added to the layer.
- **One undo step.** The result goes into the edit buffer; the layer stays in edit mode so you can
  check it, then save or press Ctrl+Z.
- **Preview mode.** Writes the result to a temporary layer instead and leaves your data alone.
- **Other CRS?** The cutter is reprojected to the target layer automatically; tolerances are in the
  target layer's units.
- **Optional:** use only the selected features of the cutter layer, drop sliver pieces below a given area.
- Invalid target geometries are reported by feature id instead of producing a broken result.
- Settings are stored in the project.

![Polygon cutter: before and after](docs/polygon_cutter.png)

## Usage

1. In the Layers panel, make the polygon layer to cut the active layer and select the features to
   cut. With no selection, every feature touched by the cutter is processed.
2. Click the scissors icon (or *Vector ▸ Cut Selected Polygons*).
3. Pick the cutter layer (type to search), adjust the settings and press **Start cutting**.

![Dialog](docs/dialog.png)

| Setting | Meaning |
| --- | --- |
| Only selected features of the cutter layer | Cut with the selected cutter features only |
| Snap tolerance | Cutter line vertices/ends closer than this are snapped together (0 = off) |
| Line extension – start / end | Each cutter line is extended at its ends by this distance (0 = off) |
| Drop pieces smaller than | Pieces with a smaller area are discarded (0 = keep all) |
| Preview only | Put the result into a new temporary layer instead of editing the layer |

## Installation

Download `cut_selected_polygons_hu.zip` from the
[latest release](https://github.com/danzig666/qgis-cut-selected-polygons/releases/latest) and install it via
*Plugins ▸ Manage and Install Plugins ▸ Install from ZIP*.

## How it works

1. **Candidates:** the selected features, or the features that intersect the cutter (spatial
   filter, CRS-aware).
2. **Cutter preparation:** reproject if needed, fix geometries, snap the lines to each other, extend
   the line ends. Polygon cutters are converted to their outlines.
3. **Split:** *Split with lines* is repeated until the number of pieces stops growing. A single pass
   depends on the order of the lines: a T-junction stem tried before the line it ends on doesn't cut.
4. **Closed rings:** the noded cutter lines are polygonized and unioned with the pieces, so rings
   lying completely inside a polygon cut out an island.
5. **Write back:** every piece carries the id of its original feature in a temporary field. Pieces
   without an id (cutter areas outside your polygons) are dropped. Originals that ended up in more
   pieces than they had parts are deleted and their pieces added, with the original attributes, in
   one edit command.

## Development

Headless tests on synthetic data cover:
- line and polygon cutters, crossing and T-junction lines, closed rings, overlapping cutter polygons;
- zero tolerances, lines ending short, a cutter in another CRS;
- multipart targets, NULL attributes, a GeoPackage target with commit;
- undo, preview, translations, and plugin load/unload.

```powershell
& "C:\Program Files\QGIS 4.4.0\bin\python-qgis.bat" tests\run_tests.py
& "C:\Program Files\QGIS 3.44.9\bin\python-qgis-ltr.bat" tests\run_tests.py
```

The tests use a throw-away QGIS profile, never your real one.

Other scripts:
- `python build_zip.py` builds the installable zip into `dist/`.
- `docs/make_screenshots.py` re-renders the images above from synthetic data.

Translations live in `cut_selected_polygons_hu/i18n.py` (English source text → Hungarian). To add a
language, add a dictionary there and `name[xx]` / `description[xx]` / `about[xx]` keys to `metadata.txt`.

## License

GPL-2.0, see [LICENSE](LICENSE).
