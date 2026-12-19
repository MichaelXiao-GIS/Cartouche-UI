"""Snapshot harness: run inside QGIS with --code.

Usage (see tools/run_qgis.sh):
    QGIS --profiles-path <dir> --profile <name> --code tools/qgis_snapshot.py \
         --py-args <out_dir> <label> [quit] [nodata] --

After the event loop starts it optionally loads the bundled world map, waits for
rendering, saves a PNG of the main window plus a JSON report of the window
structure and any Python errors, then (if "quit" is given) exits QGIS.
Everything it writes goes to <out_dir>; it never touches the user's profile.
"""

import json
import os
import sys
import traceback

from qgis.core import Qgis, QgsApplication, QgsProject, QgsVectorLayer
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QApplication, QDockWidget, QToolBar
from qgis.utils import iface

ARGS = sys.argv[1:]
OUT_DIR = ARGS[0] if ARGS else os.path.expanduser("~/Desktop")
LABEL = ARGS[1] if len(ARGS) > 1 else "snapshot"
QUIT = "quit" in ARGS[2:]
NODATA = "nodata" in ARGS[2:]
_GEOM = {}
os.makedirs(OUT_DIR, exist_ok=True)

_messages = []


def _level(value):
    return int(value.value) if hasattr(value, "value") else int(value)


def _collect(message, tag, level):
    try:
        lvl = _level(level)
        if lvl >= _level(Qgis.MessageLevel.Warning) or tag == "Cartouche UI":
            _messages.append({"tag": tag, "level": lvl, "message": message[:3000]})
    except Exception:  # noqa: BLE001
        _messages.append({"tag": tag, "level": -1, "message": str(message)[:3000]})


try:
    QgsApplication.messageLog().messageReceived[str, str, Qgis.MessageLevel].connect(_collect)
except (KeyError, TypeError):
    QgsApplication.messageLog().messageReceived.connect(_collect)


def _layout(win):
    """Where QMainWindow put each toolbar and panel (for layout comparisons)."""

    def rect(w):
        g = w.geometry()
        return [g.x(), g.y(), g.width(), g.height()]

    tbs = {
        t.objectName(): {"visible": t.isVisible(), "area": int(win.toolBarArea(t).value), "break": win.toolBarBreak(t), "rect": rect(t) if t.isVisible() else None}
        for t in win.findChildren(QToolBar)
        if t.parent() is win and t.objectName()
    }
    docks = {
        d.objectName(): {"visible": d.isVisible(), "area": int(win.dockWidgetArea(d).value), "floating": d.isFloating(), "size": [d.width(), d.height()] if d.isVisible() else None}
        for d in win.findChildren(QDockWidget)
        if d.objectName()
    }
    return {"toolbars": tbs, "docks": docks, "central": rect(win.centralWidget()) if win.centralWidget() else None}


def _report():
    win = iface.mainWindow()
    toolbars = [
        {"objectName": t.objectName(), "title": t.windowTitle(), "visible": t.isVisible(), "actions": len(t.actions())}
        for t in win.findChildren(QToolBar)
    ]
    docks = [
        {"objectName": d.objectName(), "title": d.windowTitle(), "visible": d.isVisible(), "floating": d.isFloating()}
        for d in win.findChildren(QDockWidget)
    ]
    debug = {}
    try:
        from qgis.gui import QgsLocatorWidget

        debug["mainClass"] = win.metaObject().className()
        debug["mainObjectName"] = win.objectName()
        debug["dockParents"] = sorted({(d.parentWidget().metaObject().className() if d.parentWidget() else None) or "" for d in win.findChildren(QDockWidget)})
        sb = win.statusBar()
        debug["statusBar"] = [sb.metaObject().className(), sb.parentWidget().metaObject().className() if sb.parentWidget() else None]
        loc = win.findChild(QgsLocatorWidget)
        if loc is None:
            for cand in QApplication.allWidgets():
                if cand.metaObject().className() == "QgsLocatorWidget":
                    loc = cand
                    break
        debug["locatorType"] = type(loc).__name__ if loc is not None else None
        chain = []
        w = loc
        while w is not None and len(chain) < 8:
            chain.append(f"{w.metaObject().className()}#{w.objectName()}")
            w = w.parentWidget()
        debug["locatorChain"] = chain
        sbi = iface.statusBarIface()
        debug["statusBarIface"] = [sbi.metaObject().className(), sbi.layout().metaObject().className() if sbi.layout() else None, sbi.layout().indexOf(loc) if sbi.layout() and loc else None]
        sheet = win.styleSheet()
        debug["mainSheetLen"] = len(sheet)
        debug["mainSheetHead"] = sheet[:300]
        debug["hasCartoucheBlock"] = "cartouche-ui:begin" in sheet
        debug["qappSheetLen"] = len(QApplication.instance().styleSheet())
        handle = win.windowHandle()
        if handle is not None:
            m = handle.safeAreaMargins()
            debug["safeArea"] = [m.left(), m.top(), m.right(), m.bottom()]
            debug["flags"] = hex(int(handle.flags().value if hasattr(handle.flags(), "value") else handle.flags()))
        tbs = {}
        for t in win.findChildren(QToolBar):
            if t.parent() is win and t.isVisible():
                tbs[t.objectName()] = [
                    (a.objectName() or a.text(), type(a).__name__, (t.widgetForAction(a).metaObject().className() if t.widgetForAction(a) else None))
                    for a in t.actions()
                ]
        debug["visibleToolbars"] = tbs
    except Exception:  # noqa: BLE001
        debug["error"] = traceback.format_exc()
    return {
        "label": LABEL,
        "debug": debug,
        "geometryAtStart": _GEOM.get("atStart"),
        "qgis": Qgis.version(),
        "uiTheme": QgsApplication.themeName(),
        "style": QApplication.style().name(),
        "font": QApplication.font().toString(),
        "windowSize": [win.width(), win.height()],
        "toolbars": toolbars,
        "docks": docks,
        "layout": _layout(win),
        "plugins": sorted(__import__("qgis.utils", fromlist=["plugins"]).plugins.keys()),
        "messages": _messages,
        "cartoucheLog": list(getattr(sys.modules.get("cartouche_ui.diag"), "BUFFER", [])),
    }


def _load_data():
    if NODATA:
        return
    path = os.path.join(QgsApplication.pkgDataPath(), "resources", "data", "world_map.gpkg")
    layer = QgsVectorLayer(path + "|layername=countries", "Countries", "ogr")
    if layer.isValid():
        QgsProject.instance().addMapLayer(layer)
        iface.mapCanvas().setExtent(layer.extent())
        QgsProject.instance().setDirty(False)  # scratch project: never prompt on quit
        iface.mapCanvas().refresh()


def _shoot():
    QgsProject.instance().setDirty(False)  # scratch project: never prompt on quit
    try:
        win = iface.mainWindow()
        QApplication.processEvents()
        pix = win.grab()
        png = os.path.join(OUT_DIR, f"{LABEL}.png")
        pix.save(png, "PNG")
        with open(os.path.join(OUT_DIR, f"{LABEL}.json"), "w") as fh:
            json.dump(_report(), fh, indent=2)
    except Exception:  # noqa: BLE001 - harness must never crash QGIS
        with open(os.path.join(OUT_DIR, f"{LABEL}.error.txt"), "w") as fh:
            fh.write(traceback.format_exc())
    if "tabs" in ARGS[2:]:
        _tab_tour(list(_TAB_IDS))
        return
    if QUIT:
        QTimer.singleShot(500, QgsApplication.instance().quit)
    else:
        _live.timeout.connect(_dump_live)
        _live.start(2000)


_live = QTimer()
_TAB_IDS = ("home", "data", "edit", "analysis", "style", "view", "layout", "plugins", "settings", "help")


def _tab_tour(remaining):
    """Grab the ribbon area once per tab: <label>-tab-<id>.png, then continue."""
    import qgis.utils

    plugin = qgis.utils.plugins.get("cartouche_ui")
    chrome = getattr(plugin, "chrome", None)
    if not remaining or chrome is None:
        if chrome is not None:
            chrome.select_tab("home")
        if QUIT:
            QTimer.singleShot(500, QgsApplication.instance().quit)
        return
    tab = remaining.pop(0)
    chrome.select_tab(tab)

    def grab():
        try:
            bar = iface.mainWindow().findChild(QToolBar, "CartoucheRibbonBar")
            if bar is not None:
                bar.grab().save(os.path.join(OUT_DIR, f"{LABEL}-tab-{tab}.png"), "PNG")
        except Exception:  # noqa: BLE001
            pass
        _tab_tour(remaining)

    QTimer.singleShot(400, grab)


def _dump_live():
    """Interactive runs: keep <label>.live.json current (window state + Cartouche trace)."""
    try:
        win = iface.mainWindow()
        scr = win.screen()
        state = {
            "windowState": str(win.windowState()),
            "isMaximized": win.isMaximized(),
            "geometry": [win.x(), win.y(), win.width(), win.height()],
            "screenAvailable": [scr.availableGeometry().x(), scr.availableGeometry().y(), scr.availableGeometry().width(), scr.availableGeometry().height()] if scr else None,
            "safeArea": [win.windowHandle().safeAreaMargins().left(), win.windowHandle().safeAreaMargins().top()] if win.windowHandle() else None,
            "cartoucheLog": list(getattr(sys.modules.get("cartouche_ui.diag"), "BUFFER", [])),
        }
        with open(os.path.join(OUT_DIR, f"{LABEL}.live.json"), "w") as fh:
            json.dump(state, fh, indent=1)
    except Exception:  # noqa: BLE001
        pass


def _start():
    if "trace" in ARGS[2:]:
        diag = sys.modules.get("cartouche_ui.diag")
        if diag is not None:
            diag.TRACE_EVENTS = True
    try:
        win = iface.mainWindow()
        g, fg = win.geometry(), win.frameGeometry()
        _GEOM["atStart"] = {"geometry": [g.x(), g.y(), g.width(), g.height()], "frame": [fg.x(), fg.y(), fg.width(), fg.height()]}
        if "small" in ARGS[2:]:
            win.showNormal()
            win.setGeometry(200, 250, 1100, 600)
        elif not win.isMaximized() and "noresize" not in ARGS[2:]:
            win.resize(1600, 1000)
        _load_data()
    except Exception:  # noqa: BLE001
        with open(os.path.join(OUT_DIR, f"{LABEL}.error.txt"), "w") as fh:
            fh.write(traceback.format_exc())
    QTimer.singleShot(4000, _shoot)


QTimer.singleShot(1500, _start)
