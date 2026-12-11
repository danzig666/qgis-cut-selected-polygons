# -*- coding: utf-8 -*-
"""Build dist/cut_selected_polygons_hu.zip (installable via Plugins > Install from ZIP)."""
import os
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
PLUGIN = "cut_selected_polygons_hu"


def main():
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    out = os.path.join(ROOT, "dist", PLUGIN + ".zip")
    src = os.path.join(ROOT, PLUGIN)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for dirpath, dirnames, filenames in os.walk(src):
            dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
            for name in sorted(filenames):
                if name.endswith((".pyc", ".pyo")):
                    continue
                full = os.path.join(dirpath, name)
                z.write(full, os.path.relpath(full, ROOT).replace(os.sep, "/"))
        z.write(os.path.join(ROOT, "LICENSE"), PLUGIN + "/LICENSE")
    print(out)


if __name__ == "__main__":
    main()
