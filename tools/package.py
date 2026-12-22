"""Build the installable plugin ZIP: dist/cartouche_ui-<version>-<edition>.zip.

    python3 tools/package.py                      # the macOS edition: build and check
    python3 tools/package.py --edition windows    # the Windows edition
    python3 tools/package.py --check              # checks only, no ZIP

Both editions hold the same code (it adapts to the platform it runs on) under the same
plugin ID, so installing one replaces the other. They differ in metadata.txt only: the
Windows edition takes the fields in tools/editions/windows.ini in place of the source's.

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


EDITIONS = ("macos", "windows")


def edition() -> str:
    args = sys.argv[1:]
    if "--edition" in args:
        i = args.index("--edition")
        if i + 1 >= len(args) or args[i + 1] not in EDITIONS:
            fail(f"--edition takes one of {EDITIONS}")
        return args[i + 1]
    return "macos"


def metadata_text(ed: str) -> str:
    """metadata.txt for an edition: the source file, with the fields of
    tools/editions/<edition>.ini (if any) put in place of the source's, each with its
    continuation lines. Comments and the order of other fields are kept."""
    with open(os.path.join(SRC, "metadata.txt"), encoding="utf-8") as fh:
        text = fh.read()
    over = os.path.join(ROOT, "tools", "editions", f"{ed}.ini")
    if not os.path.exists(over):
        if ed != "macos":
            fail(f"Missing metadata for {ed}: {over}")
        return text
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str  # keep camelCase field names (qgisMinimumVersion...)
    with open(over, encoding="utf-8") as fh:
        cp.read_file(fh)
    lines = text.split("\n")
    for key, value in cp["general"].items():
        new = [f"{key}={value.splitlines()[0]}"] + [f"  {v}" for v in value.splitlines()[1:]]
        idx = next((i for i, ln in enumerate(lines) if ln.split("=", 1)[0].strip().lower() == key.lower() and not ln.startswith((" ", "\t"))), None)
        if idx is None:
            fail(f"{over}: {key} is not a field of metadata.txt")
        end = idx + 1
        while end < len(lines) and lines[end].startswith((" ", "\t")) and lines[end].strip():
            end += 1
        lines[idx:end] = new
    return "\n".join(lines)


def metadata(ed: str = "macos"):
    text = metadata_text(ed)
    # read it the way QGIS does (configparser with its default interpolation): a stray
    # '%' would make QGIS's plugin manager show an empty About
    strict = configparser.ConfigParser()
    try:
        strict.read_string(text)
        for k in strict["general"]:
            strict.get("general", k)
    except (configparser.Error, KeyError) as exc:
        fail(f"QGIS could not read the {ed} metadata.txt: {exc}")
    cp = configparser.ConfigParser(interpolation=None)
    cp.read_string(text)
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
            rel = os.path.relpath(os.path.join(dirpath, f), SRC).replace(os.sep, "/")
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


def build(meta, rels, ed):
    os.makedirs(DIST, exist_ok=True)
    path = os.path.join(DIST, f"{TOP}-{meta['version']}-{ed}.zip")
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
            if rel == "metadata.txt":
                zf.writestr(info, metadata_text(ed).encode("utf-8"))
                continue
            with open(os.path.join(SRC, rel), "rb") as fh:
                zf.writestr(info, fh.read())
    # a delivered build keeps its name: here, or prepared for a GitHub release
    released = os.path.join(DIST, "github", f"v{meta['version']}", os.path.basename(path))
    for taken in (path, released):
        if not os.path.exists(taken) or "--force" in sys.argv[1:]:
            continue
        with open(taken, "rb") as a, open(tmp, "rb") as b:
            same = a.read() == b.read()
        if not same:
            os.remove(tmp)
            fail(f"{os.path.relpath(taken, ROOT)} exists with other content: bump the version in metadata.txt, "
                 "or pass --force to build it anyway")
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
    ed = edition()
    meta = metadata(ed)
    rels = files()
    placeholders = check(meta, rels)
    n_icons = sum(1 for r in rels if r.startswith("icons/") and r.endswith(".svg"))
    print(f"{meta['name']} {meta['version']} ({ed} edition): {len(rels)} files ({n_icons} icons), checks passed")
    if placeholders:
        print(f"note: metadata.txt has no real {', '.join(placeholders)} (fine for Install from ZIP; plugins.qgis.org needs them)")
    if "--check" in sys.argv[1:]:
        return
    path, digest, entries = build(meta, rels, ed)
    size = os.path.getsize(path)
    print(f"wrote {os.path.relpath(path, ROOT)} ({size / 1024 / 1024:.2f} MiB, {entries} entries)\nsha256 {digest}")


if __name__ == "__main__":
    main()
