"""Cartouche UI: a modern, ribbon-based presentation layer for QGIS on macOS and Windows.

UI only. Cartouche never replaces or re-implements a QGIS feature: every ribbon
button is wired to QGIS's own QAction / QMenu / panel, and everything Cartouche
changes is recorded and put back when the plugin is unloaded.
"""


def classFactory(iface):  # noqa: N802 - QGIS plugin entry point
    from .plugin import CartouchePlugin

    return CartouchePlugin(iface)
