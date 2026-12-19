"""Reversibility test: run inside QGIS with --code (see tools/run_qgis.sh cycle).

Captures the window structure at each stage and checks that Cartouche leaves no
trace when it is switched off or unloaded:

  stock     QGIS as it starts with Cartouche switched off (run_qgis.sh cycle)
  on        "Use Cartouche UI" checked
  off       "Use Cartouche UI" unchecked          -> must equal stock
  reon      checked again                       -> must equal on
  unloaded  plugin unloaded (as on quit/disable)-> must equal stock, UI/state clean
  reloaded  plugin loaded and started again     -> must equal on

Writes <out_dir>/<label>.cycle.json and a PNG per stage, then quits QGIS.
"""

import hashlib
import json
import os
import sys
import traceback

from qgis.core import Qgis, QgsApplication, QgsProject, QgsSettings, QgsVectorLayer
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtWidgets import QApplication, QDockWidget, QToolBar, QWidget
from qgis.utils import iface

ARGS = sys.argv[1:]
OUT_DIR = ARGS[0] if ARGS else os.path.expanduser("~/Desktop")
LABEL = ARGS[1] if len(ARGS) > 1 else "cycle"
os.makedirs(OUT_DIR, exist_ok=True)
STAGES = {}
RESULT = {"label": LABEL, "stages": STAGES, "checks": {}, "errors": []}
MARK = "/* cartouche-ui:begin */"
_MOD = {}
RESULT["pythonErrors"] = []


def _on_message(message, tag, level):
    # Python exceptions raised in Qt callbacks (virtual overrides, slots) never
    # reach this script; QGIS logs them under "Python error". Any one fails the run.
    lvl = int(level.value) if hasattr(level, "value") else int(level)
    if tag.lower().startswith("python") or (tag == "Cartouche UI" and lvl >= int(Qgis.MessageLevel.Warning.value)):
        RESULT["pythonErrors"].append({"tag": tag, "level": lvl, "message": str(message)[:3000]})


try:
    QgsApplication.messageLog().messageReceived[str, str, Qgis.MessageLevel].connect(_on_message)
except (KeyError, TypeError):
    QgsApplication.messageLog().messageReceived.connect(_on_message)

# prove the capture is live: this probe must be seen, then it is dropped
QgsApplication.messageLog().logMessage("capture self-test", "Python capture-probe", Qgis.MessageLevel.Info)
RESULT["captureLive"] = any(e["tag"] == "Python capture-probe" for e in RESULT["pythonErrors"])
RESULT["pythonErrors"] = [e for e in RESULT["pythonErrors"] if e["tag"] != "Python capture-probe"]


def _locator_chain(win):
    for w in win.findChildren(QWidget):
        if w.metaObject().className() == "QgsLocatorWidget":
            chain, p = [], w
            while p is not None:
                chain.append(f"{p.metaObject().className()}#{p.objectName()}")
                p = p.parentWidget()
            return chain
    return None


def _status_items():
    sb = iface.statusBarIface()
    lay = sb.layout() if sb is not None else None
    if lay is None:
        return None
    out = []
    for i in range(lay.count()):
        w = lay.itemAt(i).widget()
        out.append(f"{w.metaObject().className()}#{w.objectName()}" if w is not None else "<item>")
    return out


def _icon_paths(icon):
    from qgis.PyQt.QtCore import QByteArray, QDataStream, QIODevice

    ba = QByteArray()
    out = QDataStream(ba, QIODevice.OpenModeFlag.WriteOnly)
    out << icon
    rd = QDataStream(ba, QIODevice.OpenModeFlag.ReadOnly)
    try:
        if rd.readQString() != "svg":
            return []
        n = rd.readUInt32()
        paths = []
        for _ in range(min(n, 8)):
            rd.readInt32()
            paths.append(rd.readQString())
        return paths
    except Exception:  # noqa: BLE001
        return []


def _stage2(win):
    """Stage 2 traces: Cartouche icons on QGIS actions and buttons, panel palettes,
    item-view delegates."""
    from qgis.PyQt.QtGui import QAction, QPalette
    from qgis.PyQt.QtWidgets import QAbstractButton, QAbstractItemView

    cartouche_icons = []
    for obj in list(win.findChildren(QAction)) + list(win.findChildren(QAbstractButton)):
        # the main window's own objects only: dialogs are tracked by dsm_state()
        host = obj
        while host is not None and not isinstance(host, QWidget):
            host = host.parent()
        if host is not None and host.window() is not win:
            continue
        if any("cartouche_ui" in p for p in _icon_paths(obj.icon())):
            parent = obj.parent()
            inside_chrome = False
            while parent is not None:
                if parent.objectName().startswith("Cartouche"):
                    inside_chrome = True
                    break
                parent = parent.parent()
            if not inside_chrome:
                cartouche_icons.append(obj.objectName() or obj.text() if hasattr(obj, "text") else "")
    palettes = {}
    for d in win.findChildren(QDockWidget):
        if d.objectName():
            pal = d.palette()
            palettes[d.objectName()] = [pal.color(QPalette.ColorRole.Window).name(), pal.color(QPalette.ColorRole.Base).name(), pal.color(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Text).name()]
    delegates = sorted(
        {v.itemDelegate().metaObject().className() for v in win.findChildren(QAbstractItemView) if v.itemDelegate() is not None}
    )
    return {"cartoucheIconCount": len(cartouche_icons), "cartoucheIconSample": sorted(cartouche_icons)[:8], "dockPalettes": palettes, "delegateClasses": delegates}


def _dsm():
    for w in QApplication.topLevelWidgets():
        if w.metaObject().className() == "QgsDataSourceManagerDialog":
            return w
    return None


def dsm_state():
    """A dialog QGIS creates once in C++ and reuses: after switch-off or unload its
    stylesheet and palette must be exactly stock (review C1/L1)."""
    from qgis.PyQt.QtGui import QPalette

    w = _dsm()
    if w is None:
        return None
    pal = w.palette()
    sheet = w.styleSheet() or ""
    return {
        "sheetSha1": hashlib.sha1(sheet.encode()).hexdigest(),
        "cartouche": "cartouche-ui:window" in sheet,
        "window": pal.color(QPalette.ColorRole.Window).name(),
        "inactiveText": pal.color(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Text).name(),
        "explicitWindow": pal.isBrushSet(QPalette.ColorGroup.Active, QPalette.ColorRole.Window),
        **titlebar_state(w),
    }


def titlebar_state(w):
    """The window's flags and its AppKit background colour (the title-bar tint)."""
    try:
        from cartouche_ui import macos

        background = macos.window_background(w)
    except Exception:  # noqa: BLE001 - the plugin may be unloaded: read it without it
        background = "unreadable"
    return {"windowFlags": int(w.windowFlags().value) if hasattr(w.windowFlags(), "value") else int(w.windowFlags()), "nsBackground": background}


_DESIGNER = {}


def open_designer():
    """A layout designer kept open through every stage (QGIS builds it in C++)."""
    from qgis.core import QgsLayoutItemMap, QgsPrintLayout

    layout = QgsPrintLayout(QgsProject.instance())
    layout.initializeDefaults()
    layout.setName("Cartouche cycle layout")
    m = QgsLayoutItemMap(layout)
    layout.addLayoutItem(m)
    QgsProject.instance().layoutManager().addLayout(layout)
    _DESIGNER["layout"] = layout
    _DESIGNER["iface"] = iface.openLayoutDesigner(layout)


def designer_state():
    from qgis.PyQt.QtGui import QAction, QPalette
    from qgis.PyQt.QtWidgets import QAbstractButton, QToolBar

    d = _DESIGNER.get("iface")
    if d is None:
        return None
    w = d.window()
    if w.layout() is not None:
        w.layout().activate()
    layout_state = bytes(w.saveState())
    _DESIGNER.setdefault("layouts", []).append(layout_state)
    pal = w.palette()
    sheet = w.styleSheet() or ""
    icons = 0
    for o in list(w.findChildren(QAction)) + list(w.findChildren(QAbstractButton)):
        if any("cartouche_ui" in p for p in _icon_paths(o.icon())):
            icons += 1
    return {
        "sheetSha1": hashlib.sha1(sheet.encode()).hexdigest(),
        "cartouche": "cartouche-ui:window" in sheet,
        "window": pal.color(QPalette.ColorRole.Window).name(),
        "inactiveText": pal.color(QPalette.ColorGroup.Inactive, QPalette.ColorRole.Text).name(),
        "cartoucheIcons": icons,
        "delegates": sorted({v.itemDelegate().metaObject().className() for v in w.findChildren(QAbstractItemView_()) if v.itemDelegate() is not None}),
        "toolbars": {t.objectName(): not t.isHidden() for t in w.findChildren(QToolBar) if t.parent() is w},
        **titlebar_state(w),
        "size": [w.width(), w.height()],
        "layoutSha1": hashlib.sha1(layout_state).hexdigest(),
    }


def close_designer_and_check():
    """Close the designer with Cartouche on: QGIS must save the layout it had in stock."""
    d = _DESIGNER.get("iface")
    if d is None:
        return
    d.window().close()
    saved = QgsSettings().value("LayoutDesigner/state", None, section=QgsSettings.Section.App)
    stock = _DESIGNER.get("layouts", [None])[0]
    RESULT["checks"]["designerSavedEqualsStock"] = saved is not None and stock is not None and bytes(saved) == stock
    RESULT["checks"]["designerSavedMentionsCartouche"] = saved is not None and "Cartouche".encode("utf-16-be") in bytes(saved)


def QAbstractItemView_():  # noqa: N802 - lazy import helper
    from qgis.PyQt.QtWidgets import QAbstractItemView

    return QAbstractItemView


def open_dsm():
    from qgis.PyQt.QtGui import QAction

    act = iface.mainWindow().findChild(QAction, "mActionDataSourceManager")
    if act is not None:
        act.trigger()


def close_dsm():
    w = _dsm()
    RESULT.setdefault("dsmWhileOpen", []).append(dsm_state())
    if w is not None:
        w.close()


def capture(stage):
    win = iface.mainWindow()
    QApplication.processEvents()
    s2 = _stage2(win)
    toolbars = {}
    for tb in win.findChildren(QToolBar):
        if tb.parent() is not win:
            continue
        toolbars[tb.objectName() or tb.windowTitle()] = {
            "visible": tb.isVisible(),
            "area": int(win.toolBarArea(tb).value),
            "breakBefore": win.toolBarBreak(tb),
        }
    docks = {
        d.objectName(): {"visible": d.isVisible(), "floating": d.isFloating(), "area": int(win.dockWidgetArea(d).value)}
        for d in win.findChildren(QDockWidget)
        if d.parent() is win
    }
    handle = win.windowHandle()
    # QGIS drops the plugin's modules from sys.modules on unload: keep our own handle
    macos = _MOD.setdefault("macos", sys.modules.get("cartouche_ui.macos"))
    sheet = win.styleSheet()
    state = bytes(win.saveState())
    STAGES[stage] = {
        "toolbars": toolbars,
        "docks": docks,
        "locator": _locator_chain(win),
        "statusItems": _status_items(),
        "flags": hex(int(win.windowFlags().value)),
        "safeAreaTop": handle.safeAreaMargins().top() if handle else None,
        "respectsSafeArea": win.testAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea),
        "titleHidden": macos.title_hidden(win) if macos else None,
        "sheetSha1": hashlib.sha1(sheet.encode()).hexdigest(),
        "sheetHasCartouche": MARK in sheet,
        "qappSheetLen": len(QApplication.instance().styleSheet()),
        "style": QApplication.style().name(),
        "stateMentionsCartouche": "CartoucheRibbonBar".encode("utf-16-be") in state,
        "geometry": [win.width(), win.height()],
        "cartoucheIcons": s2["cartoucheIconCount"],
        "cartoucheIconSample": s2["cartoucheIconSample"],
        "dockPalettes": s2["dockPalettes"],
        "delegateClasses": s2["delegateClasses"],
        "dsm": dsm_state(),
        "designer": designer_state(),
    }
    try:
        win.grab().save(os.path.join(OUT_DIR, f"{LABEL}-{stage}.png"), "PNG")
    except Exception:  # noqa: BLE001
        RESULT["errors"].append(traceback.format_exc())


def compare(a, b, keys=("toolbars", "docks", "locator", "statusItems", "flags", "safeAreaTop", "respectsSafeArea", "titleHidden", "sheetSha1", "qappSheetLen", "style", "cartoucheIcons", "dockPalettes", "delegateClasses", "dsm", "designer")):
    diffs = {}
    for k in keys:
        if STAGES[a].get(k) != STAGES[b].get(k):
            if isinstance(STAGES[a].get(k), dict):
                ka, kb = STAGES[a][k], STAGES[b].get(k) or {}
                diffs[k] = {n: [ka.get(n), kb.get(n)] for n in sorted(set(ka) | set(kb)) if ka.get(n) != kb.get(n)}
            else:
                diffs[k] = [STAGES[a].get(k), STAGES[b].get(k)]
    return diffs


def plugin():
    import qgis.utils

    return qgis.utils.plugins.get("cartouche_ui")


def run(steps):
    if not steps:
        finish()
        return
    delay, fn = steps[0]

    def step():
        try:
            fn()
        except Exception:  # noqa: BLE001
            RESULT["errors"].append(traceback.format_exc())
        run(steps[1:])

    QTimer.singleShot(delay, step)


def load_data():
    path = os.path.join(QgsApplication.pkgDataPath(), "resources", "data", "world_map.gpkg")
    layer = QgsVectorLayer(path + "|layername=countries", "Countries", "ogr")
    if layer.isValid():
        QgsProject.instance().addMapLayer(layer)


def unload():
    import qgis.utils

    # what QgisApp::saveWindowState does at quit: save the layout while Cartouche
    # is still active, *then* unload plugins
    QgsSettings().setValue("UI/state", iface.mainWindow().saveState())
    RESULT["unloadReturned"] = qgis.utils.unloadPlugin("cartouche_ui")


def reload():
    import qgis.utils

    qgis.utils.loadPlugin("cartouche_ui")
    RESULT["startReturned"] = qgis.utils.startPlugin("cartouche_ui")


def _saved_shown(raw, name):
    """Toolbar 'shown' flag in a QMainWindow.saveState blob (see cartouche_ui/state.py)."""
    import struct

    enc = name.encode("utf-16-be")
    key = struct.pack(">I", len(enc)) + enc
    i = raw.find(key)
    if i < 0 or raw.find(key, i + 1) >= 0 or i + len(key) >= len(raw):
        return None
    return bool(raw[i + len(key)] & 1)


def check_saved_state():
    saved = QgsSettings().value("UI/state")
    raw = bytes(saved) if saved is not None else b""
    mismatches, compared = {}, []
    for name, info in STAGES["stock"]["toolbars"].items():
        if name.startswith("Cartouche") or not name:
            continue
        flag = _saved_shown(raw, name)
        if flag is None:
            continue
        compared.append(name)
        if flag != info["visible"]:
            mismatches[name] = {"stock": info["visible"], "saved": flag}
    RESULT["checks"]["savedToolbarsCompared"] = len(compared)
    RESULT["checks"]["savedStateMentionsCartouche"] = "CartoucheRibbonBar".encode("utf-16-be") in raw
    RESULT["savedVisibleInStock"] = sorted(n for n in compared if STAGES["stock"]["toolbars"][n]["visible"])
    # the saved layout must restore every toolbar the way stock QGIS had it
    RESULT["checks"]["savedToolbarsVsStock"] = mismatches
    RESULT["checks"]["savedStateEqualsLive"] = raw == bytes(iface.mainWindow().saveState())


def finish():
    c = RESULT["checks"]
    try:
        c["off_vs_stock"] = compare("stock", "off")
        c["reon_vs_on"] = compare("on", "reon")
        c["unloaded_vs_stock"] = compare("stock", "unloaded")
        c["reloaded_vs_on"] = compare("on", "reloaded")
        c["on_differs_from_stock"] = bool(compare("stock", "on"))
        c["pass"] = (
            not c["off_vs_stock"]
            and not c["reon_vs_on"]
            and not c["unloaded_vs_stock"]
            and not c["reloaded_vs_on"]
            and c["on_differs_from_stock"]
            and c.get("savedToolbarsVsStock") == {}
            and c.get("savedStateMentionsCartouche") is False
            and c.get("designerSavedEqualsStock") is True
            and c.get("designerSavedMentionsCartouche") is False
            and c.get("savedToolbarsCompared", 0) >= 10
            and not RESULT["errors"]
            and not RESULT["pythonErrors"]
            and RESULT["captureLive"]
        )
    except Exception:  # noqa: BLE001
        RESULT["errors"].append(traceback.format_exc())
    diag = sys.modules.get("cartouche_ui.diag")
    RESULT["cartoucheLog"] = list(getattr(diag, "BUFFER", []))
    with open(os.path.join(OUT_DIR, f"{LABEL}.cycle.json"), "w") as fh:
        json.dump(RESULT, fh, indent=1)
    QgsProject.instance().setDirty(False)
    QTimer.singleShot(300, QgsApplication.instance().quit)


def plugin_toggle(on):
    plugin().toggle_action.setChecked(on)


# The main window is already visible when QGIS runs --code, and run_qgis.sh
# cycle starts QGIS with Cartouche switched off: so the first capture is stock.
_STEPS = [
    (1500, load_data),
    (300, open_designer),
    (500, open_dsm),
    (2000, close_dsm),
    (2500, lambda: capture("stock")),
    (100, lambda: plugin_toggle(True)),
    (500, open_dsm),
    (2500, close_dsm),  # styled while open (focus or scan), then closed: QGIS keeps it
    (2500, lambda: capture("on")),
    (100, lambda: plugin_toggle(False)),
    (1500, lambda: capture("off")),
    (100, lambda: plugin_toggle(True)),
    (500, open_dsm),
    (2500, close_dsm),
    (2000, lambda: capture("reon")),
    (100, unload),
    (1500, lambda: capture("unloaded")),
    (100, check_saved_state),
    (100, reload),
    (500, open_dsm),
    (2500, close_dsm),
    (2500, lambda: capture("reloaded")),
    (100, close_designer_and_check),
    (500, lambda: None),
]
# qgis.utils runs --code files in a throwaway globals dict: pin them
sys._cartouche_cycle_globals = globals()
run(_STEPS)
