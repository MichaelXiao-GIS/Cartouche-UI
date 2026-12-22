"""Ribbon scroll probe: run inside QGIS with --code (tools/run_qgis.sh ribbon <label>).

A ribbon page may scroll sideways in a narrow window, never up or down. For the main
window and for a layout designer, at several widths and on every tab, this records how
tall the page's content wants to be, the room it has, both scroll ranges, and what a
vertical and a sideways wheel turn move (sent to the page and to a button on it, as a
trackpad does: pixel deltas with phases; and as a mouse does: angle deltas only).
Writes <out>/<label>.ribbon.json, <label>-ribbon-*.png and quits QGIS.

What makes a page fail: see ribbon_measure.py.
"""

import json
import os
import sys
import traceback

from qgis.core import Qgis, QgsApplication, QgsProject, QgsSettings
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QApplication, QWidget
from qgis.utils import iface

sys.path.insert(0, os.environ.get("CARTOUCHE_TOOLS") or os.path.dirname(os.path.abspath(globals().get("__file__", ""))))
import ribbon_measure  # noqa: E402
from ribbon_measure import pump  # noqa: E402

ARGS = sys.argv[1:]
OUT_DIR = ARGS[0] if ARGS else os.path.expanduser("~/Desktop")
LABEL = ARGS[1] if len(ARGS) > 1 else "ribbon"
RESULT = {"label": LABEL, "errors": [], "pythonErrors": [], "windows": {}, "failures": []}
MW = iface.mainWindow()
RESULT_SAVED = {}  # designer window settings to put back
MAIN_WIDTHS = (1500, 1100, 800)
DESIGNER_WIDTHS = (1300, 900, 560)


def _on_message(message, tag, level):
    lvl = int(level.value) if hasattr(level, "value") else int(level)
    if tag.lower().startswith("python") or (tag == "Cartouche UI" and lvl >= int(Qgis.MessageLevel.Warning.value)):
        RESULT["pythonErrors"].append({"tag": tag, "message": str(message)[:3000]})


QgsApplication.messageLog().messageReceived[str, str, Qgis.MessageLevel].connect(_on_message)


def run_window(name, window, chrome, widths):
    RESULT["windows"][name], failures = ribbon_measure.run_window(name, window, chrome, widths, OUT_DIR, LABEL)
    RESULT["failures"] += failures


def designer_settings(restore=None):
    """What QGIS saves about designer windows: read it, or put it back as it was."""
    s, app, none = QgsSettings(), QgsSettings.Section.App, QgsSettings.Section.NoSection
    keys = [("LayoutDesigner/state", app), ("LayoutDesigner/geometry", app), ("Windows/QgsLayoutDesignerBase/geometry", none)]
    if restore is None:
        return {k: s.value(k, None, section=sec) for k, sec in keys}
    for k, sec in keys:
        if restore[k] is None:
            s.remove(k, section=sec)
        else:
            s.setValue(k, restore[k], section=sec)


def plugin():
    import qgis.utils

    return qgis.utils.plugins.get("cartouche_ui")


def main_window():
    MW.showNormal()
    pump()
    chrome = plugin().chrome
    RESULT["metrics"] = str(chrome.metrics)
    RESULT["font"] = QApplication.font().toString()
    RESULT["style"] = QApplication.style().metaObject().className()
    RESULT["dpr"] = MW.devicePixelRatioF()
    run_window("main", MW, chrome, MAIN_WIDTHS)


def designer():
    from qgis.core import QgsPrintLayout

    from cartouche_ui.ribbon import Chrome

    RESULT_SAVED.update(designer_settings())
    layout = QgsPrintLayout(QgsProject.instance())
    layout.initializeDefaults()
    layout.setName("Ribbon probe")
    QgsProject.instance().layoutManager().addLayout(layout)
    d = iface.openLayoutDesigner(layout)
    win = d.window()
    QTimer.singleShot(1500, lambda: guarded(lambda: _designer_ready(win, Chrome)))


def _designer_ready(win, Chrome):
    chrome = next(c for c in win.findChildren(QWidget, "CartoucheChrome") if isinstance(c, Chrome))
    chrome.set_collapsed(False)
    pump()
    run_window("designer", win, chrome, DESIGNER_WIDTHS)
    win.close()
    pump()
    QTimer.singleShot(300, finish)


def finish():
    if RESULT_SAVED:
        designer_settings(RESULT_SAVED)
    with open(os.path.join(OUT_DIR, f"{LABEL}.ribbon.json"), "w") as f:
        json.dump(RESULT, f, indent=1)
    QgsProject.instance().removeAllMapLayers()
    QgsProject.instance().clear()
    QgsProject.instance().setDirty(False)
    QTimer.singleShot(300, QgsApplication.instance().quit)


def guarded(fn):
    try:
        fn()
    except Exception:  # noqa: BLE001
        RESULT["errors"].append(traceback.format_exc())
        finish()


def start():
    if plugin() is None or not plugin().active:
        RESULT["errors"].append("Cartouche is not on")
        return finish()
    main_window()
    designer()


QTimer.singleShot(2500, lambda: guarded(start))
