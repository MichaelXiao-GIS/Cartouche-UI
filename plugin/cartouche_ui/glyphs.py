"""Small interface glyphs for Cartouche's stylesheets (research/08 section 6.7).

Qt stylesheets take images as files, so every glyph is written once per palette
into the profile's cache (cache/cartouche_ui/glyphs/<palette>/), next to the
recoloured icons. The files are regenerated when the palette or this module
changes. Each glyph is drawn on the exact canvas Qt renders it at, so nothing is
scaled (Fusion draws dock-title glyphs at 5/8 of icon-size: a 24-unit canvas
lands in a 12 px box).
"""

import hashlib
import os

from qgis.core import QgsApplication

from .tokens import Palette


def _svg(view: str, body: str) -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view}" fill="none" stroke-linecap="round" stroke-linejoin="round">{body}</svg>'


def _header_close(c):
    return _svg("0 0 24 24", f'<path d="M7 7L17 17M17 7L7 17" stroke="{c}" stroke-width="2.6"/>')


def _header_float(c):
    # "open in its own window": an open rounded square with an arrow leaving its corner
    return _svg(
        "0 0 24 24",
        f'<path d="M11 5.5H7.5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h9a2 2 0 0 0 2-2V13" stroke="{c}" stroke-width="2.4"/>'
        f'<path d="M14 5.5h4.5V10M18.5 5.5L11.5 12.5" stroke="{c}" stroke-width="2.4"/>',
    )


def _chevron_right(c):  # branch, closed: 20 x 20 canvas, 3.5 x 7 px chevron
    return _svg("0 0 20 20", f'<path d="M8.25 6.5L11.75 10L8.25 13.5" stroke="{c}" stroke-width="1.5"/>')


def _chevron_left(c):  # branch, closed, right-to-left
    return _svg("0 0 20 20", f'<path d="M11.75 6.5L8.25 10L11.75 13.5" stroke="{c}" stroke-width="1.5"/>')


def _rtl() -> bool:
    try:
        from qgis.PyQt.QtCore import Qt
        from qgis.PyQt.QtWidgets import QApplication

        return QApplication.layoutDirection() == Qt.LayoutDirection.RightToLeft
    except Exception:  # noqa: BLE001
        return False


def _chevron_down(c):  # branch, open
    return _svg("0 0 20 20", f'<path d="M6.5 8.25L10 11.75L13.5 8.25" stroke="{c}" stroke-width="1.5"/>')


def _menu_chevron(c):  # 7 px drop-down indicator for tool buttons and push buttons
    return _svg("0 0 8 8", f'<path d="M1.5 3L4 5.5L6.5 3" stroke="{c}" stroke-width="1.3"/>')


def _updown(c):  # pop-up button (non-editable combo) arrows, 8 x 10
    return _svg("0 0 8 10", f'<path d="M1.75 3.75L4 1.5L6.25 3.75M1.75 6.25L4 8.5L6.25 6.25" stroke="{c}" stroke-width="1.3"/>')


def _spin_up(c):  # spin box step arrows, 8 x 5
    return _svg("0 0 8 5", f'<path d="M1.5 4L4 1.5L6.5 4" stroke="{c}" stroke-width="1.3"/>')


def _spin_down(c):
    return _svg("0 0 8 5", f'<path d="M1.5 1L4 3.5L6.5 1" stroke="{c}" stroke-width="1.3"/>')


def _dots(c):  # a "..." button's glyph, centred (the text "..." sits on the baseline)
    return _svg("0 0 14 4", f'<circle cx="2" cy="2" r="1.35" fill="{c}"/><circle cx="7" cy="2" r="1.35" fill="{c}"/><circle cx="12" cy="2" r="1.35" fill="{c}"/>')


def _folder(c):  # a file-browse "..." button's glyph
    return _svg("0 0 14 12", f'<path d="M1.6 3.1V9.6c0 .6.4 1 1 1h8.8c.6 0 1-.4 1-1V4.6c0-.6-.4-1-1-1H6.7L5.4 2.1c-.2-.2-.4-.3-.7-.3H2.6c-.6 0-1 .4-1 1z" stroke="{c}" stroke-width="1.2"/>')


def _submenu(c):  # 10 px submenu arrow
    return _svg("0 0 10 10", f'<path d="M3.75 2L6.75 5L3.75 8" stroke="{c}" stroke-width="1.4"/>')


def _menu_check(c):
    return _svg("0 0 10 10", f'<path d="M1.8 5.3L4 7.4L8.2 2.6" stroke="{c}" stroke-width="1.5"/>')


def _menu_dot(c):
    return _svg("0 0 10 10", f'<circle cx="5" cy="5" r="2.2" fill="{c}"/>')


def _box(fill, edge, mark=None, mark_kind="check", width=14):
    body = f'<rect x="0.5" y="0.5" width="{width - 1}" height="{width - 1}" rx="3.5" fill="{fill}" stroke="{edge}" stroke-width="1"/>'
    if mark and mark_kind == "check":
        body += f'<path d="M3.6 7.3L6 9.6L10.4 4.6" stroke="{mark}" stroke-width="1.6"/>'
    elif mark and mark_kind == "mixed":
        body += f'<path d="M4 7H10" stroke="{mark}" stroke-width="1.6"/>'
    return _svg(f"0 0 {width} {width}", body)


def _radio(fill, edge, dot=None):
    body = f'<circle cx="7" cy="7" r="6.5" fill="{fill}" stroke="{edge}" stroke-width="1"/>'
    if dot:
        body += f'<circle cx="7" cy="7" r="2.6" fill="{dot}"/>'
    return _svg("0 0 14 14", body)


def specs(p: Palette) -> dict:
    """name -> svg text for palette p."""
    white = p.on_accent_fill
    fill_off = p.field
    closed = _chevron_left if _rtl() else _chevron_right  # points at the text
    out = {
        "hdr-close-muted": _header_close(p.icon_muted),
        "hdr-close-ink": _header_close(p.icon_ink),
        "hdr-float-muted": _header_float(p.icon_muted),
        "hdr-float-ink": _header_float(p.icon_ink),
        "branch-closed": closed(p.icon_muted),
        "branch-open": _chevron_down(p.icon_muted),
        "branch-closed-on": closed(white),
        "branch-open-on": _chevron_down(white),
        "menu-chevron": _menu_chevron(p.icon_muted),
        "menu-chevron-on": _menu_chevron(white),
        "updown": _updown(p.icon_muted),
        "updown-disabled": _updown(p.text3),
        "menu-chevron-disabled": _menu_chevron(p.text3),
        "dots": _dots(p.icon_ink),
        "dots-disabled": _dots(p.text3),
        "folder": _folder(p.icon_ink),
        "folder-disabled": _folder(p.text3),
        "spin-up": _spin_up(p.icon_muted),
        "spin-down": _spin_down(p.icon_muted),
        "spin-up-disabled": _spin_up(p.text3),
        "spin-down-disabled": _spin_down(p.text3),
        "submenu": _submenu(p.text2),
        "submenu-on": _submenu(white),
        "menu-check": _menu_check(p.text),
        "menu-check-on": _menu_check(white),
        "menu-dot": _menu_dot(p.text),
        "menu-dot-on": _menu_dot(white),
        "check-off": _box(fill_off, p.control_edge),
        "check-on": _box(p.accent_fill, p.accent_fill, white),
        "check-mixed": _box(p.accent_fill, p.accent_fill, white, "mixed"),
        "check-off-disabled": _box("none", p.hairline),
        "check-on-disabled": _box("none", p.hairline, p.text3),
        "check-mixed-disabled": _box("none", p.hairline, p.text3, "mixed"),
        # on an active selected row the band is accent: invert so the box stays visible
        "check-off-inv": _box("none", white),
        "check-on-inv": _box(white, white, p.accent_fill),
        "check-mixed-inv": _box(white, white, p.accent_fill, "mixed"),
        "radio-off": _radio(fill_off, p.control_edge),
        "radio-on": _radio(p.accent_fill, p.accent_fill, white),
        "radio-off-disabled": _radio("none", p.hairline),
        "radio-on-disabled": _radio("none", p.hairline, p.text3),
    }
    return out


def _palette_id(p: Palette) -> str:
    digest = hashlib.sha1(repr(sorted(specs(p).items())).encode()).hexdigest()[:10]
    return f"{p.name}-{digest}"


def write(p: Palette, base=None) -> dict:
    """Write the glyph files for p (if missing) and return name -> absolute path."""
    root = base or os.path.join(QgsApplication.qgisSettingsDirPath(), "cache", "cartouche_ui", "glyphs")
    base = os.path.join(root, _palette_id(p))
    os.makedirs(base, exist_ok=True)
    paths = {}
    for name, svg in specs(p).items():
        path = os.path.join(base, name + ".svg")
        if not os.path.exists(path):
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(svg)
            os.replace(tmp, path)  # never leave a half-written file a live stylesheet points at
        paths[name] = path.replace("\\", "/")
    return paths
