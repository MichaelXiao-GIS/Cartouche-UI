"""Edge cases of the designer ribbon: run inside QGIS with --code (tools/run_qgis.sh edge <label>).

Starts from no saved designer layout and runs, in order:
  p1  open a layout, switch a panel tab, collapse and expand the ribbon, close:
      the saved designer layout must equal a stock run's (the same script with
      QGIS_ARGS=--noplugins does the same tab switch)
  p2  two designers: turn the Navigation toolbar back on in A, resize B, close B
      then A: QGIS must save Navigation shown both times
  p3  Cartouche switched on while a short (420 px) designer is open: the ribbon
      starts collapsed, the window keeps its height, the automatic collapse is not
      saved as a preference; expanding then switching off gives the height back
  p4  atlas page box: a page name typed and left (editingFinished) moves the
      atlas; rejected text is replaced by QGIS's current page
Writes <out_dir>/<label>.edge.json. Puts back the Cartouche settings it changes.
"""

import json
import os
import sys
import traceback

from qgis.core import Qgis, QgsApplication, QgsLayoutItemMap, QgsPrintLayout, QgsProject, QgsSettings, QgsVectorLayer
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QApplication, QComboBox, QDockWidget, QToolBar, QWidget
from qgis.utils import iface

ARGS = sys.argv[1:]
OUT_DIR = ARGS[0] if ARGS else os.path.expanduser("~/Desktop")
LABEL = ARGS[1] if len(ARGS) > 1 else "edge"
R = {"label": LABEL, "errors": [], "pythonErrors": []}
CTX = {}
KEYS = ("LayoutDesigner/state", "LayoutDesigner/geometry")
SAVED_PREFS = {}


def _on_message(message, tag, level):
    lvl = int(level.value) if hasattr(level, "value") else int(level)
    if tag.lower().startswith("python") or (tag == "Cartouche UI" and lvl >= int(Qgis.MessageLevel.Warning.value)):
        R["pythonErrors"].append({"tag": tag, "message": str(message)[:3000]})


QgsApplication.messageLog().messageReceived[str, str, Qgis.MessageLevel].connect(_on_message)


def plugin():
    import qgis.utils

    return qgis.utils.plugins.get("cartouche_ui")


def cartouche_on():
    p = plugin()
    return p is not None and p.active


def pump(n=8):
    for _ in range(n):
        QApplication.processEvents()


def saved(key="LayoutDesigner/state"):
    v = QgsSettings().value(key, None, section=QgsSettings.Section.App)
    return bytes(v) if v is not None else None


def state_mod():
    import importlib.util

    spec = importlib.util.spec_from_file_location("cartouche_state", os.path.join(os.path.dirname(OUT_DIR), "plugin", "cartouche_ui", "state.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def shown_in_saved(name):
    st = state_mod()
    blob = saved()
    start, parsed = st._find_toolbars(blob) if blob else (None, None)
    if parsed is None:
        return None
    for _area, items in parsed[1]:
        for n, begin, _end in items:
            if n == name:
                return bool(blob[begin + 4 + len(n.encode("utf-16-be"))] & 1)
    return None


def chrome_of(win):
    bar = win.findChild(QToolBar, "CartoucheDesignerRibbon")
    return bar.findChild(QWidget, "CartoucheChrome") if bar is not None else None


def setup():
    for k in KEYS:
        QgsSettings().remove(k, section=QgsSettings.Section.App)
    s = QgsSettings()
    for k in ("designer_ribbon_collapsed", "designer_last_tab", "designer_shown_toolbars"):
        SAVED_PREFS[k] = s.value(f"cartouche_ui/{k}")
    s.setValue("cartouche_ui/designer_ribbon_collapsed", False)
    s.setValue("cartouche_ui/designer_last_tab", "home")
    s.setValue("cartouche_ui/designer_shown_toolbars", "")
    path = os.path.join(QgsApplication.pkgDataPath(), "resources", "data", "world_map.gpkg")
    lyr = QgsVectorLayer(path + "|layername=countries", "Countries", "ogr")
    QgsProject.instance().addMapLayer(lyr)
    CTX["layer"] = lyr
    for name in ("A", "B"):
        layout = QgsPrintLayout(QgsProject.instance())
        layout.initializeDefaults()
        layout.setName(f"Edge {name}")
        m = QgsLayoutItemMap(layout)
        layout.addLayoutItem(m)
        QgsProject.instance().layoutManager().addLayout(layout)
        CTX[name] = layout


def open_designer(name, w=1500, h=950):
    d = iface.openLayoutDesigner(CTX[name])
    d.window().resize(w, h)
    CTX[f"d{name}"] = d
    return d


# ---- p1 --------------------------------------------------------------------------
def p1_open():
    open_designer("A")


def p1_act():
    win = CTX["dA"].window()
    guide = win.findChild(QDockWidget, "GuideDock")
    if guide is not None:
        guide.raise_()  # a panel tab switch, as a user click would
    pump()
    ch = chrome_of(win)
    if ch is not None:
        ch.collapse_button.click()
        pump()
        ch.collapse_button.click()
        pump()
    R["p1"] = {"cartouche": cartouche_on(), "ribbon": ch is not None}


def p1_close():
    CTX["dA"].window().close()
    pump()
    R["p1"]["savedState"] = saved().hex()


# ---- p2 --------------------------------------------------------------------------
def p2_open():
    open_designer("A")
    open_designer("B")


def p2_act():
    wa, wb = CTX["dA"].window(), CTX["dB"].window()
    out = {"cartouche": cartouche_on()}
    na = wa.findChild(QToolBar, "mNavigationToolbar")
    out["A_nav_hidden_before"] = na.isHidden()
    if cartouche_on() and na.isHidden():
        na.toggleViewAction().trigger()  # View > Toolbars > Navigation in A
    pump()
    out["A_nav_hidden_after_toggle"] = na.isHidden()
    wb.resize(1400, 900)  # a layout change in B
    pump()
    R["p2"] = out


def p2_close_b():
    CTX["dB"].window().close()
    pump()
    R["p2"]["B_saved_nav_shown"] = shown_in_saved("mNavigationToolbar")


def p2_close_a():
    CTX["dA"].window().close()
    pump()
    R["p2"]["A_saved_nav_shown"] = shown_in_saved("mNavigationToolbar")
    QgsSettings().setValue("cartouche_ui/designer_shown_toolbars", "")


# ---- p3 --------------------------------------------------------------------------
def p3_off_open():
    p = plugin()
    if p is None:
        R["p3"] = {"skipped": "no Cartouche"}
        return
    p.toggle_action.setChecked(False)
    pump()
    open_designer("A", 1200, 420)
    pump()
    R["p3"] = {"heightOpen": CTX["dA"].window().height()}


def p3_on():
    if "skipped" in R.get("p3", {}):
        return
    plugin().toggle_action.setChecked(True)
    pump()


def p3_check():
    if "skipped" in R.get("p3", {}):
        return
    win = CTX["dA"].window()
    ch = chrome_of(win)
    r = R["p3"]
    r["ribbon"] = ch is not None
    r["collapsedOnAttach"] = ch.is_collapsed() if ch is not None else None
    r["heightAfterOn"] = win.height()
    if ch is not None:
        ch.tab_buttons["insert"].click()  # the user opens a tab: the ribbon expands
        pump()
        r["expandedByUser"] = not ch.is_collapsed()
        r["heightExpanded"] = win.height()
        r["windowMinHeight"] = win.minimumSizeHint().height()


def p3_off():
    if "skipped" in R.get("p3", {}):
        return
    plugin().toggle_action.setChecked(False)
    pump()
    win = CTX["dA"].window()
    R["p3"]["heightAfterOff"] = win.height()
    R["p3"]["savedCollapsedPref"] = str(QgsSettings().value("cartouche_ui/designer_ribbon_collapsed"))
    plugin().toggle_action.setChecked(True)
    pump()
    win.close()
    pump()


# ---- p4 --------------------------------------------------------------------------
def p4_open():
    layout = CTX["B"]
    atlas = layout.atlas()
    atlas.setCoverageLayer(CTX["layer"])
    atlas.setPageNameExpression('"NAME"')
    atlas.setEnabled(True)
    open_designer("B")


def p4_act():
    win = CTX["dB"].window()
    ch = chrome_of(win)
    out = {"cartouche": cartouche_on(), "standIn": bool(ch is not None and ch.atlas_standin is not None)}
    R["p4"] = out
    if not out["standIn"]:
        return
    atlas = CTX["B"].atlas()
    preview = [a for a in win.findChildren(__import__("qgis.PyQt.QtGui", fromlist=["QAction"]).QAction) if a.objectName() == "mActionAtlasPreview"][0]
    preview.trigger()
    pump()
    si = ch.atlas_standin
    tb = win.findChild(QToolBar, "mAtlasToolbar")
    qcombo = next(tb.widgetForAction(a) for a in tb.actions() if isinstance(tb.widgetForAction(a), QComboBox))
    target = None
    for i in range(qcombo.count()):
        if "France" in qcombo.itemText(i):
            target = i
    out["franceItem"] = qcombo.itemText(target) if target is not None else None
    si.lineEdit().setText("France")
    si.lineEdit().editingFinished.emit()  # what a focus-out delivers
    pump()
    out["afterName"] = [atlas.currentFeatureNumber(), si.currentText(), qcombo.currentText()]
    si.lineEdit().setText("xyz")
    si.lineEdit().editingFinished.emit()
    pump()
    out["afterInvalid"] = [atlas.currentFeatureNumber(), si.currentText(), qcombo.currentText()]
    preview.trigger()
    pump()


def p4_close():
    CTX["dB"].window().close()
    pump()


def finish():
    s = QgsSettings()
    for k, v in SAVED_PREFS.items():
        if v is None:
            s.remove(f"cartouche_ui/{k}")
        else:
            s.setValue(f"cartouche_ui/{k}", v)
    d = sys.modules.get("cartouche_ui.diag")
    R["cartoucheLog"] = [m for m in getattr(d, "BUFFER", []) if "[designer]" in str(m)]
    with open(os.path.join(OUT_DIR, f"{LABEL}.edge.json"), "w") as fh:
        json.dump(R, fh, indent=1)
    QgsProject.instance().setDirty(False)
    QTimer.singleShot(300, QgsApplication.instance().quit)


def run(steps):
    if not steps:
        finish()
        return
    delay, fn = steps[0]

    def step():
        try:
            fn()
        except Exception:  # noqa: BLE001
            R["errors"].append(f"{getattr(fn, '__name__', fn)}: {traceback.format_exc()}")
        run(steps[1:])

    QTimer.singleShot(delay, step)


sys._cartouche_edge_globals = globals()
run([
    (3000, setup),
    (200, p1_open), (2000, p1_act), (1200, p1_close),
    (500, p2_open), (2000, p2_act), (1200, p2_close_b), (500, p2_close_a),
    (500, p3_off_open), (1500, p3_on), (1500, p3_check), (500, p3_off),
    (500, p4_open), (2000, p4_act), (500, p4_close),
    (500, lambda: None),
])
