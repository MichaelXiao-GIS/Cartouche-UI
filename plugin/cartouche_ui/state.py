"""Make QGIS's saved window layout (UI/state) free of Cartouche, without rewriting it.

At quit QGIS saves UI/state (QMainWindow.saveState) *before* it unloads plugins,
so the saved layout shows the toolbars Cartouche had hidden as hidden. Saving the
layout again from Cartouche's unload() would be wrong too: by then other plugins
may already have removed their panels and toolbars.

Instead Cartouche patches QGIS's own blob: it sets the "shown" bit of exactly the
toolbars it had hidden and nothing else. QToolBarAreaLayout::saveState writes
each toolbar as its objectName (QDataStream QString: uint32 byte length, then
UTF-16BE) followed by one byte whose bit 0 means "shown" and bit 1 "vertical".
Cartouche's own toolbar entry (CartoucheRibbonBar, or a designer's ribbon) must
also go: QMainWindow.restoreState skips a name it does not know but keeps its
toolbar row as an empty row, which the next save keeps, so every session would
add one (Stage 2 designer-ribbon verification). remove_toolbars() takes the
entry out and drops the row it leaves empty, using a strict parser of the
toolbar section; anything that does not parse exactly is left untouched.

A name that is missing, appears more than once, or is not followed by a
plausible flag byte is left untouched.
"""

import struct


def _key(name: str) -> bytes:
    enc = name.encode("utf-16-be")
    return struct.pack(">I", len(enc)) + enc


def set_toolbars_shown(blob: bytes, names) -> tuple:
    """Return (patched blob, names actually changed).

    Flags are set only on entries of the parsed toolbar section, every entry with a
    listed name: a dock widget can share a toolbar's name (review stateparser-
    duplicate-name). A blob whose toolbar section does not parse falls back to a
    search of the whole blob that leaves an ambiguous name alone."""
    wanted = {n for n in names if n}
    start, parsed = _find_toolbars(blob)
    if parsed is not None:
        out = bytearray(blob)
        changed = []
        for _area, items in parsed[1]:
            for name, begin, _end in items:
                if name not in wanted:
                    continue
                flag = begin + 4 + len(name.encode("utf-16-be"))
                if not out[flag] & 1:
                    out[flag] |= 1
                    if name not in changed:
                        changed.append(name)
        return bytes(out), sorted(changed)
    out = bytearray(blob)
    changed = []
    for name in sorted(wanted):
        if not name:
            continue
        key = _key(name)
        first = out.find(key)
        if first < 0 or out.find(key, first + 1) >= 0:
            continue
        flag = first + len(key)
        if flag >= len(out) or out[flag] > 3:
            continue
        if not out[flag] & 1:
            out[flag] |= 1
            changed.append(name)
    return bytes(out), changed


def toolbar_shown(blob: bytes, name: str):
    """True/False from the saved flag, None if the toolbar cannot be found unambiguously."""
    key = _key(name)
    first = blob.find(key)
    if first < 0 or blob.find(key, first + 1) >= 0:
        return None
    flag = first + len(key)
    if flag >= len(blob) or blob[flag] > 3:
        return None
    return bool(blob[flag] & 1)


# ---- the toolbar section of QMainWindow::saveState -------------------------------
# QToolBarAreaLayout::saveState (Qt 6): uchar marker (0xfc), int line count, then
# per line: int area, int item count, then per item: QString objectName (uint32
# byte length or 0xffffffff for null, UTF-16BE), uchar shown|vertical, int pos,
# int preferred size, uint geom0, uint geom1. It is the last section of the blob.
_TOOLBAR_MARKERS = (0xFC, 0xFE)


def _parse_toolbars(blob: bytes, start: int):
    """Parse the toolbar section starting at start; None unless it ends exactly at
    the end of the blob. Returns (marker, [(area, [(name, begin, end)])]), with the
    byte offsets of each toolbar entry in blob."""
    n = len(blob)
    if start >= n or blob[start] not in _TOOLBAR_MARKERS:
        return None
    marker = blob[start]
    i = start + 1
    if i + 4 > n:
        return None
    (lines,) = struct.unpack_from(">i", blob, i)
    i += 4
    if not 0 <= lines <= 256:
        return None
    parsed = []
    extended = marker == 0xFC
    for _ in range(lines):
        if i + 8 > n:
            return None
        area, count = struct.unpack_from(">ii", blob, i)
        i += 8
        if not 0 <= area <= 4 or not 0 <= count <= 256:
            return None
        items = []
        for _ in range(count):
            begin = i
            if i + 4 > n:
                return None
            (length,) = struct.unpack_from(">I", blob, i)
            i += 4
            if length == 0xFFFFFFFF:
                name = ""
            else:
                if length % 2 or i + length > n:
                    return None
                try:
                    name = blob[i : i + length].decode("utf-16-be")
                except UnicodeDecodeError:
                    return None
                i += length
            i += 1 + 4 + 4 + (8 if extended else 0)  # flags, pos, size, (geometry)
            if i > n or blob[begin + 4 + (0 if length == 0xFFFFFFFF else length)] > 3:
                return None  # past the end, or not a shown/vertical flag byte
            items.append((name, begin, i))
        parsed.append((area, items))
    if i != n:
        return None
    return marker, parsed


def _find_toolbars(blob: bytes):
    """(start, parsed) of the toolbar section, or (None, None)."""
    for start in range(len(blob) - 5, -1, -1):
        if blob[start] in _TOOLBAR_MARKERS:
            parsed = _parse_toolbars(blob, start)
            if parsed is not None:
                return start, parsed
    return None, None


def toolbar_names(blob: bytes):
    """[(area, [names])] per toolbar row, or None if the blob does not parse."""
    start, parsed = _find_toolbars(blob)
    if parsed is None:
        return None
    return [(area, [item[0] for item in items]) for area, items in parsed[1]]


TOP_AREA = 2  # QInternal::TopDock: QToolBarAreaLayout's areas are Left 0, Right 1, Top 2, Bottom 3


def first_toolbar_of_area(blob: bytes, area: int = TOP_AREA):
    """Name of the first toolbar of the first non-empty row in area (hidden toolbars
    count: they keep their place), '' if that toolbar is unnamed, None if the area
    has no toolbar or the blob does not parse."""
    rows = toolbar_names(blob)
    if rows is None:
        return None
    for a, names in rows:
        if a == area and names:
            return names[0]
    return None


def has_rows(blob: bytes, area: int = TOP_AREA) -> bool:
    rows = toolbar_names(blob)
    return bool(rows) and any(a == area for a, _ in rows)


def remove_toolbars(blob: bytes, names, keep_rows: bool = False) -> tuple:
    """Return (blob, removed names): the entries named in names taken out of the
    toolbar section, and every row that only they occupied dropped, unless
    keep_rows (the toolbar had joined one of QGIS's own empty rows). QGIS's own
    empty rows are kept. Unparseable blobs come back unchanged."""
    names = set(names)
    start, parsed = _find_toolbars(blob)
    if parsed is None:
        return blob, []
    marker, lines = parsed
    removed = []
    out_lines = []
    for area, items in lines:
        kept = [(n, b, e) for n, b, e in items if n not in names]
        removed.extend(n for n, _b, _e in items if n in names)
        if items and not kept and not keep_rows:
            continue  # a row that only Cartouche's toolbar occupied
        out_lines.append((area, kept))
    if not removed:
        return blob, []
    body = bytearray([marker]) + struct.pack(">i", len(out_lines))
    for area, items in out_lines:
        body += struct.pack(">ii", area, len(items))
        for _, begin, end in items:
            body += blob[begin:end]
    return bytes(blob[:start]) + bytes(body), removed
