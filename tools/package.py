"""Build the installable plugin ZIP: dist/cartouche_ui-<version>.zip.

    python3 tools/package.py            # build and check
    python3 tools/package.py --check    # checks only, no ZIP

The ZIP holds one top folder, cartouche_ui/, as QGIS's Plugins > Manage and Install
Plugins > Install from ZIP expects. Left out: Python caches, hidden files (.DS_Store),
copies a file-sync tool made ("plugin 2.py") and development-only files. The build is
reproducible: sorted entries, fixed timestamps and permissions, so the same sources
give the same bytes (and the same SHA-256, written next to the ZIP).

Checks before writing: metadata.txt has the fields QGIS needs; every Python file
compiles; icon_map.json parses and every icon it names exists; the plugin icon exists.
"""

import configparser
import hashlib
import json
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "plugin", "cartouche_ui")
DIST = os.path.join(ROOT, "dist")
TOP = "cartouche_ui"
DEV_ONLY = {"icon_manifest.json"}  # icon labels and provenance for the icon tools; not read at runtime
REQUIRED = ("name", "qgisMinimumVersion", "description", "about", "version", "author", "email")
SYNC_COPY = re.compile(r" \d+(\.[^.]+)?$")  # "plugin 2.py", "icons 2"
STAMP = (2026, 1, 1, 0, 0, 0)


def fail(msg):
    print(f"error: {msg}", file=sys.stderr)
    sys.exit(1)


def metadata():
    cp = configparser.ConfigParser(interpolation=None)
    with open(os.path.join(SRC, "metadata.txt"), encoding="utf-8") as fh:
        cp.read_file(fh)
    if "general" not in cp:
        fail("metadata.txt has no [general] section")
    meta = cp["general"]
    missing = [k for k in REQUIRED if not meta.get(k, "").strip()]
    if missing:
        fail(f"metadata.txt lacks {missing}")
    return meta


def files():
    out = []
    for dirpath, dirnames, filenames in os.walk(SRC):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__" and not d.startswith(".") and not SYNC_COPY.search(d))
        for f in sorted(filenames):
            if f.startswith(".") or f.endswith((".pyc", ".pyo")) or SYNC_COPY.search(f):
                continue
            rel = os.path.relpath(os.path.join(dirpath, f), SRC)
            if rel in DEV_ONLY:
                continue
            out.append(rel)
    return out


def check(meta, rels):
    for rel in rels:
        if rel.endswith(".py"):
            path = os.path.join(SRC, rel)
            with open(path, encoding="utf-8") as fh:
                compile(fh.read(), path, "exec")
    with open(os.path.join(SRC, "icon_map.json"), encoding="utf-8") as fh:
        mapping = json.load(fh)
    keys = set(mapping.values()) if isinstance(mapping, dict) else set()
    missing = sorted(k for k in keys if f"icons/{k}.svg" not in rels)
    if missing:
        fail(f"icon_map.json names icons that do not exist: {missing[:10]}")
    if meta.get("icon") and meta["icon"] not in rels:
        fail(f"metadata icon {meta['icon']} is missing")
    if "metadata.txt" not in rels or "__init__.py" not in rels:
        fail("metadata.txt and __init__.py must be in the package")
    # plugins.qgis.org (not Install from ZIP) also needs a real repository and tracker
    placeholders = [k for k in ("email", "homepage", "repository", "tracker") if "example.invalid" in meta.get(k, "")]
    placeholders += [k for k in ("repository", "tracker") if not meta.get(k, "").strip()]
    return placeholders


def build(meta, rels):
    os.makedirs(DIST, exist_ok=True)
    path = os.path.join(DIST, f"{TOP}-{meta['version']}.zip")
    tmp = path + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for d in sorted({os.path.dirname(r) for r in rels if os.path.dirname(r)} | {""}):
            info = zipfile.ZipInfo(f"{TOP}/{d}/".replace("//", "/"), STAMP)
            info.external_attr = (0o40755 << 16) | 0x10
            zf.writestr(info, b"")
        for rel in rels:
            info = zipfile.ZipInfo(f"{TOP}/{rel}", STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            with open(os.path.join(SRC, rel), "rb") as fh:
                zf.writestr(info, fh.read())
    os.replace(tmp, path)
    with open(path, "rb") as fh:
        digest = hashlib.sha256(fh.read()).hexdigest()
    with open(path + ".sha256", "w") as fh:
        fh.write(f"{digest}  {os.path.basename(path)}\n")
    # read it back the way QGIS does: the shortest metadata.txt path names the plugin
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        if zf.testzip() is not None:
            fail("the ZIP failed its CRC check")
    meta_files = sorted(n for n in names if n.endswith("metadata.txt"))
    if not meta_files or os.path.split(meta_files[0])[0] != TOP:
        fail("QGIS would not find cartouche_ui/metadata.txt at the top of the ZIP")
    return path, digest, len(names)


def main():
    meta = metadata()
    rels = files()
    placeholders = check(meta, rels)
    n_icons = sum(1 for r in rels if r.startswith("icons/") and r.endswith(".svg"))
    print(f"{meta['name']} {meta['version']}: {len(rels)} files ({n_icons} icons), checks passed")
    if placeholders:
        print(f"note: metadata.txt has no real {', '.join(placeholders)} (fine for Install from ZIP; plugins.qgis.org needs them)")
    if "--check" in sys.argv[1:]:
        return
    path, digest, entries = build(meta, rels)
    size = os.path.getsize(path)
    print(f"wrote {os.path.relpath(path, ROOT)} ({size / 1024 / 1024:.2f} MiB, {entries} entries)\nsha256 {digest}")


if __name__ == "__main__":
    main()
