"""Cartouche icon provider.

Icons are single SVGs drawn with two placeholder colours (tokens.ICON_INK and
tokens.ICON_ACCENT). For each palette the provider writes a recoloured copy to a
cache folder inside the active QGIS profile and returns a QIcon backed by Qt's
SVG engine, so icons stay sharp at any size and on Retina screens.
"""

import hashlib
import os

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtGui import QIcon

from . import tokens

ICON_DIR = os.path.join(os.path.dirname(__file__), "icons")


class IconProvider:
    def __init__(self, palette: "tokens.Palette"):
        self._palette = palette
        self._cache = {}
        self._cache_on = {}
        base = os.path.join(QgsApplication.qgisSettingsDirPath(), "cache", "cartouche_ui", "icons")
        # named after the colours actually written, so Increase Contrast and token
        # changes in a plugin update always get fresh files (review C5/L4)
        p = palette
        colours = (p.icon_ink, p.icon_accent, p.icon_disabled, p.danger, p.warning, p.success, p.on_accent_fill)
        digest = hashlib.sha1(repr(colours).encode()).hexdigest()[:10]
        self._dir = os.path.join(base, f"{palette.name}-{digest}")
        os.makedirs(self._dir, exist_ok=True)

    @staticmethod
    def has(key: str) -> bool:
        return bool(key) and os.path.exists(os.path.join(ICON_DIR, key + ".svg"))

    def _variant(self, key: str, ink: str, accent: str, suffix: str, status=None) -> str:
        src = os.path.join(ICON_DIR, key + ".svg")
        dst = os.path.join(self._dir, f"{key}{suffix}.svg")
        try:
            if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src):
                return dst
            with open(src, encoding="utf-8") as fh:
                svg = fh.read()
            danger, warning, success = status or (accent, accent, accent)
            pairs = (
                (tokens.ICON_INK, ink),
                (tokens.ICON_ACCENT, accent),
                (tokens.ICON_DANGER, danger),
                (tokens.ICON_WARNING, warning),
                (tokens.ICON_SUCCESS, success),
            )
            for placeholder, colour in pairs:
                svg = svg.replace(placeholder, colour).replace(placeholder.lower(), colour)
            tmp = dst + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                fh.write(svg)
            os.replace(tmp, dst)  # a lazily loading SVG engine never reads half a file
        except OSError:
            return src
        return dst

    def icon(self, key: str) -> QIcon:
        """Cartouche icon for key, or a null QIcon when there is none."""
        if key in self._cache:
            return self._cache[key]
        if not self.has(key):
            self._cache[key] = QIcon()
            return self._cache[key]
        p = self._palette
        icon = QIcon()
        normal = self._variant(key, p.icon_ink, p.icon_accent, "", (p.danger, p.warning, p.success))
        disabled = self._variant(key, p.icon_disabled, p.icon_disabled, ".disabled", (p.icon_disabled,) * 3)
        for mode, path in ((QIcon.Mode.Normal, normal), (QIcon.Mode.Active, normal), (QIcon.Mode.Selected, normal), (QIcon.Mode.Disabled, disabled)):
            icon.addFile(path, QSize(), mode, QIcon.State.Off)
            icon.addFile(path, QSize(), mode, QIcon.State.On)
        self._cache[key] = icon
        return icon

    def icon_on_fill(self, key: str) -> QIcon:
        """Cartouche icon for key drawn entirely in the on-accent colour (white), for
        rows selected with an accent band; null when there is none."""
        if key in self._cache_on:
            return self._cache_on[key]
        if not self.has(key):
            self._cache_on[key] = QIcon()
            return self._cache_on[key]
        white = self._palette.on_accent_fill
        path = self._variant(key, white, white, ".on", (white,) * 3)
        icon = QIcon()
        for mode in (QIcon.Mode.Normal, QIcon.Mode.Active, QIcon.Mode.Selected, QIcon.Mode.Disabled):
            icon.addFile(path, QSize(), mode, QIcon.State.Off)
            icon.addFile(path, QSize(), mode, QIcon.State.On)
        self._cache_on[key] = icon
        return icon
