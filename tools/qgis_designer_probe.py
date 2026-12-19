"""Probe the Print Layout designer: run inside QGIS with --code (see tools/run_qgis.sh designer).

Builds a small layout (map, title, legend, scale bar, north arrow) on the bundled
world map, opens it in the layout designer, then records how QGIS builds that
window (class, parent, stylesheet, toolbars, docks, item views and their
delegates, the QGIS theme icons it shows and which of them Cartouche has no
drawing for), captures it, closes it and quits QGIS.
Writes <out_dir>/<label>.designer.json and <label>-designer.png.

Extra arguments after the label:
  keep    leave the designer open
  fresh   start from no saved designer layout (app/LayoutDesigner/state removed)
  twice   close, open the layout again, record, close again
  tour    capture every ribbon tab (<label>-designer-<tab>.png) and press a few buttons
  atlas   the layout gets an atlas over the countries; the ribbon's page selector is exercised
  report  open a report (QgsReport) instead of a print layout
The saved designer layout after each close is recorded (hex), for tools/designer_state_compare.py.
"""

import json
import os
import sys
import traceback

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemMap,
    QgsLayoutItemScaleBar,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsPrintLayout,
    QgsProject,
    QgsSettings,
    QgsUnitTypes,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtGui import QAction
from qgis.PyQt.QtWidgets import QAbstractButton, QAbstractItemView, QDockWidget, QToolBar, QToolButton
from qgis.utils import iface

ARGS = sys.argv[1:]
OUT_DIR = ARGS[0] if ARGS else os.path.expanduser("~/Desktop")
LABEL = ARGS[1] if len(ARGS) > 1 else "designer"
KEEP_OPEN = "keep" in ARGS[2:]
FRESH = "fresh" in ARGS[2:]
TWICE = "twice" in ARGS[2:] or any(a.startswith("cycles=") for a in ARGS[2:])
CYCLES = next((int(a.split("=", 1)[1]) for a in ARGS[2:] if a.startswith("cycles=")), 2)
TOUR = "tour" in ARGS[2:]
ATLAS = "atlas" in ARGS[2:]
REPORT = "report" in ARGS[2:]
STATE_KEYS = ("LayoutDesigner/state", "LayoutDesigner/geometry")
HELPER_KEY = "Windows/QgsLayoutDesignerBase/geometry"  # QgsWidgetStateHelper's copy, saved on Close
R = {"label": LABEL, "errors": [], "pythonErrors": []}
CTX = {}


def _on_message(message, tag, level):
    lvl = int(level.value) if hasattr(level, "value") else int(level)
    if tag.lower().startswith("python") or (tag == "Cartouche UI" and lvl >= int(Qgis.MessageLevel.Warning.value)):
        R["pythonErrors"].append({"tag": tag, "message": str(message)[:3000]})


QgsApplication.messageLog().messageReceived[str, str, Qgis.MessageLevel].connect(_on_message)


def _saved(key):
    v = QgsSettings().value(key, None, section=QgsSettings.Section.App)
    return bytes(v).hex() if v is not None else None


def _record_state(tag):
    rec = {k: _saved(k) for k in STATE_KEYS}
    v = QgsSettings().value(HELPER_KEY, None)
    rec[HELPER_KEY] = bytes(v).hex() if v is not None else None
    R.setdefault("savedState", {})[tag] = rec


def build():
    if FRESH:
        for k in STATE_KEYS:
            QgsSettings().remove(k, QgsSettings.Section.App)
        QgsSettings().remove(HELPER_KEY)
    _record_state("beforeOpen")
    path = os.path.join(QgsApplication.pkgDataPath(), "resources", "data", "world_map.gpkg")
    lyr = QgsVectorLayer(path + "|layername=countries", "Countries", "ogr")
    QgsProject.instance().addMapLayer(lyr)
    layout = QgsPrintLayout(QgsProject.instance())
    layout.initializeDefaults()
    layout.setName("Cartouche probe layout")
    m = QgsLayoutItemMap(layout)
    m.attemptMove(QgsLayoutPoint(10, 30, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    m.attemptResize(QgsLayoutSize(200, 150, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    m.setExtent(lyr.extent())
    layout.addLayoutItem(m)
    title = QgsLayoutItemLabel(layout)
    title.setText("Cartouche probe")
    title.attemptMove(QgsLayoutPoint(10, 10, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    title.adjustSizeToText()
    layout.addLayoutItem(title)
    legend = QgsLayoutItemLegend(layout)
    legend.setLinkedMap(m)
    legend.attemptMove(QgsLayoutPoint(220, 30, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    layout.addLayoutItem(legend)
    bar = QgsLayoutItemScaleBar(layout)
    bar.setLinkedMap(m)
    bar.applyDefaultSize()
    bar.attemptMove(QgsLayoutPoint(10, 185, QgsUnitTypes.LayoutUnit.LayoutMillimeters))
    layout.addLayoutItem(bar)
    if ATLAS:
        layout.atlas().setCoverageLayer(lyr)
        layout.atlas().setEnabled(True)
        m.setAtlasDriven(True)
    if REPORT:
        from qgis.core import QgsReport

        from qgis.core import QgsReportSectionLayout

        layout = QgsReport(QgsProject.instance())
        layout.setName("Cartouche probe report")
        section = QgsReportSectionLayout(layout)
        body = QgsPrintLayout(QgsProject.instance())
        body.initializeDefaults()
        section.setBody(body)
        section.setBodyEnabled(True)
        layout.appendChild(section)
    QgsProject.instance().layoutManager().addLayout(layout)
    CTX["layout"] = layout
    CTX["designer"] = iface.openLayoutDesigner(layout)
    CTX["designer"].window().resize(1500, 950)  # a working size, for a fair capture
    # select the map so Item Properties shows a real panel
    if not REPORT:
        layout.setSelectedItem(m)


def _icon_names(icon):
    try:
        from cartouche_ui.iconswap import qgis_names

        return sorted(qgis_names(icon))
    except Exception:  # noqa: BLE001 - Cartouche may not be loaded (--noplugins)
        from qgis.PyQt.QtCore import QByteArray, QDataStream, QIODevice

        ba = QByteArray()
        out = QDataStream(ba, QIODevice.OpenModeFlag.WriteOnly)
        out << icon
        rd = QDataStream(ba, QIODevice.OpenModeFlag.ReadOnly)
        try:
            if rd.readQString() != "svg":
                return []
            n = rd.readUInt32()
            names = set()
            for _ in range(min(n, 16)):
                rd.readInt32()
                p = rd.readQString()
                if p.startswith(":/images/themes/default/"):
                    names.add(p[len(":/images/themes/default/"):].lstrip("/"))
            return sorted(names)
        except Exception:  # noqa: BLE001
            return []


def dump():
    d = CTX["designer"]
    win = d.window()
    CTX["win"] = win
    R["window"] = {
        "class": win.metaObject().className(),
        "objectName": win.objectName(),
        "parent": win.parent().metaObject().className() if win.parent() else None,
        "sheetLen": len(win.styleSheet() or ""),
        "sheetHasCartouche": "cartouche-ui" in (win.styleSheet() or ""),
        "styleClass": win.style().metaObject().className(),
        "size": [win.width(), win.height()],
    }
    R["toolbars"] = [
        {"name": t.objectName(), "title": t.windowTitle(), "visible": t.isVisible(), "area": int(win.toolBarArea(t).value), "actions": len(t.actions()), "parentIsWin": t.parent() is win}
        for t in win.findChildren(QToolBar)
    ]
    R["docks"] = [
        {"name": dk.objectName(), "title": dk.windowTitle(), "visible": dk.isVisible(), "area": int(win.dockWidgetArea(dk).value), "parentIsWin": dk.parent() is win}
        for dk in win.findChildren(QDockWidget)
    ]
    R["views"] = sorted({f"{v.metaObject().className()}#{v.objectName()}:{v.itemDelegate().metaObject().className() if v.itemDelegate() else None}" for v in win.findChildren(QAbstractItemView)})
    names = {}
    for o in list(win.findChildren(QAction)) + list(win.findChildren(QAbstractButton)):
        for n in _icon_names(o.icon()):
            names.setdefault(n, set()).add(o.objectName() or (o.text() if hasattr(o, "text") else ""))
    for v in win.findChildren(QAbstractItemView):
        m = v.model()
        if m is None:
            continue
        try:
            cols = m.columnCount()
        except TypeError:  # list models: PyQt keeps columnCount() private
            cols = 1
        for r in range(min(m.rowCount(), 200)):
            for c in range(min(cols, 6)):  # item icons can sit in any column (Items list: 3rd)
                icon = m.index(r, c).data(Qt.ItemDataRole.DecorationRole)
                if hasattr(icon, "cacheKey"):
                    for n in _icon_names(icon):
                        names.setdefault(n, set()).add(f"view:{v.metaObject().className()}")
    try:
        with open(os.path.join(os.path.dirname(OUT_DIR), "plugin", "cartouche_ui", "icon_map.json")) as fh:
            mapping = json.load(fh)
    except Exception:  # noqa: BLE001
        mapping = {}
    R["iconNames"] = {k: sorted(v)[:4] for k, v in sorted(names.items())}
    R["unmapped"] = {k: sorted(v)[:4] for k, v in sorted(names.items()) if k not in mapping}
    R["menus"] = [m.title() for m in win.menuBar().findChildren(__import__("qgis.PyQt.QtWidgets", fromlist=["QMenu"]).QMenu)][:40] if win.menuBar() else []
    win.grab().save(os.path.join(OUT_DIR, f"{LABEL}-designer.png"))


def _button_info(b):
    act = b.defaultAction() if isinstance(b, QToolButton) else None
    return {
        "text": b.text().replace("\n", " ") if hasattr(b, "text") else "",
        "cls": b.metaObject().className(),
        "visible": not b.isHidden(),
        "enabled": b.isEnabled(),
        "icon": not b.icon().isNull() if hasattr(b, "icon") else None,
        "action": (act.objectName() or act.text()) if act is not None else None,
        "menu": b.menu() is not None if isinstance(b, QToolButton) else False,
    }


def ribbon():
    win = CTX["win"]
    bar = win.findChild(QToolBar, "CartoucheDesignerRibbon")
    if bar is None:
        R["ribbon"] = None
        return
    from cartouche_ui.ribbon import RibbonPage

    chrome = bar.findChild(__import__("qgis.PyQt.QtWidgets", fromlist=["QWidget"]).QWidget, "CartoucheChrome")
    info = {
        "barVisible": bar.isVisible(),
        "barHeight": bar.height(),
        "pill": chrome.project_button.text(),
        "pillMenu": chrome.project_button.menu().objectName() if chrome.project_button.menu() else None,
        "tabs": [btn.text() for btn in chrome.tab_buttons.values()],
        "quick": [_button_info(b) for b in chrome.tab_row.findChildren(QToolButton, "CartoucheQuickButton")],
        "collapsed": chrome.is_collapsed(),
        "atlasStandIn": chrome.atlas_standin is not None,
        "kind": chrome.kind,
        "masterType": repr(CTX["designer"].masterLayout().layoutType()) if CTX["designer"].masterLayout() is not None else None,
        "pages": {},
    }
    for tab_id, page in chrome.pages.items():
        if not isinstance(page, RibbonPage):
            continue
        info["pages"][tab_id] = [
            {"title": g.findChild(__import__("qgis.PyQt.QtWidgets", fromlist=["QLabel"]).QLabel).text() if g.findChild(__import__("qgis.PyQt.QtWidgets", fromlist=["QLabel"]).QLabel) else "", "buttons": [_button_info(b) for b in g.buttons]}
            for g in page.groups
        ]
    info["toolbarsVisible"] = {t.objectName(): t.isVisible() for t in win.findChildren(QToolBar) if t.parent() is win}
    R["ribbon"] = info
    CTX["chrome"] = chrome


def tour():
    if not TOUR or "chrome" not in CTX:
        return
    chrome, win = CTX["chrome"], CTX["win"]
    from qgis.PyQt.QtWidgets import QApplication

    if chrome.is_collapsed():
        chrome.set_collapsed(False)
    for tab_id, btn in chrome.tab_buttons.items():
        btn.click()
        QApplication.processEvents()
        win.grab().save(os.path.join(OUT_DIR, f"{LABEL}-designer-{tab_id}.png"))
    # press a few ribbon buttons; QGIS's own actions must follow
    presses = {}
    chrome.tab_buttons["home"].click()
    for b in chrome.findChildren(QToolButton):
        act = b.defaultAction()
        if act is not None and act.objectName() in ("mActionPan", "mActionSelectMoveItem", "mActionZoomIn") and b.isVisible():
            view = CTX["designer"].view()
            before = view.transform().m11() if view is not None else None
            b.click()
            QApplication.processEvents()
            presses[act.objectName()] = {"checked": act.isChecked(), "zoomBefore": before, "zoomAfter": view.transform().m11() if view is not None else None}
    R["presses"] = presses
    chrome.tab_buttons["home"].click()


def atlas_test():
    """Drive the ribbon's atlas page selector and QGIS's own atlas buttons."""
    if not ATLAS or "chrome" not in CTX:
        return
    from qgis.PyQt.QtWidgets import QApplication, QComboBox

    chrome, win, layout = CTX["chrome"], CTX["win"], CTX["layout"]
    atlas = layout.atlas()
    standin = chrome.atlas_standin
    out = {"standIn": standin is not None, "count": atlas.count()}
    preview = win.findChild(QAction, "mActionAtlasPreview")
    nxt = win.findChild(QAction, "mActionAtlasNext")
    tb = win.findChild(QToolBar, "mAtlasToolbar")
    qcombo = next((tb.widgetForAction(a) for a in tb.actions() if isinstance(tb.widgetForAction(a), QComboBox)), None)
    out["enabledBeforePreview"] = standin.isEnabled() if standin else None
    preview.trigger()
    for _ in range(5):
        QApplication.processEvents()
    out["previewOn"] = preview.isChecked()
    out["enabledAfterPreview"] = standin.isEnabled() if standin else None
    out["start"] = [atlas.currentFeatureNumber(), standin.currentText() if standin else None, qcombo.currentText() if qcombo else None]
    if standin is not None:
        # pick page 5 in the ribbon (as a user would: activated)
        standin.setCurrentIndex(4)
        standin.activated.emit(4)
        for _ in range(5):
            QApplication.processEvents()
        out["afterPick5"] = [atlas.currentFeatureNumber(), standin.currentText(), qcombo.currentText() if qcombo else None]
        nxt.trigger()
        for _ in range(5):
            QApplication.processEvents()
        out["afterNext"] = [atlas.currentFeatureNumber(), standin.currentText(), qcombo.currentText() if qcombo else None]
        standin.lineEdit().setText("12")
        standin.lineEdit().returnPressed.emit()  # a real Return emits both
        standin.lineEdit().editingFinished.emit()
        for _ in range(5):
            QApplication.processEvents()
        out["afterType12"] = [atlas.currentFeatureNumber(), standin.currentText(), qcombo.currentText() if qcombo else None]
        out["modelShared"] = qcombo is not None and standin.model() is qcombo.model()
    chrome.select_tab("atlas")
    QApplication.processEvents()
    win.grab().save(os.path.join(OUT_DIR, f"{LABEL}-designer-atlas-live.png"))
    preview.trigger()  # preview off again
    R["atlas"] = out


def report_test():
    """Select report sections in the Report Organizer: QGIS re-creates Undo/Redo
    on mLayoutToolbar each time; the ribbon must rebind and keep that toolbar hidden."""
    if not REPORT:
        return
    from qgis.PyQt.QtWidgets import QApplication, QTreeView

    # runs in stock QGIS too (--noplugins), so the saved layouts compare like for like
    win, chrome = CTX["win"], CTX.get("chrome")
    dock = win.findChild(QDockWidget, "ReportDock")
    tree = dock.findChild(QTreeView) if dock is not None else None
    out = {"tree": tree is not None, "steps": []}
    if tree is not None:
        model = tree.model()
        root = model.index(0, 0)
        targets = [model.index(0, 0, root), root, model.index(0, 0, root)]
        for idx in targets:
            if not idx.isValid():
                continue
            tree.setCurrentIndex(idx)
            for _ in range(6):
                QApplication.processEvents()
            from qgis.PyQt.QtWidgets import QPushButton

            edit = win.findChild(QPushButton, "mButtonEditBody")
            if edit is not None and edit.isVisible() and edit.isEnabled():
                edit.click()  # QGIS: setCurrentLayout(section body), re-creating Undo/Redo
                for _ in range(6):
                    QApplication.processEvents()
            lt = win.findChild(QToolBar, "mLayoutToolbar")
            quick = [(b.isVisible(), b.defaultAction().text() if b.defaultAction() else None) for b in chrome.tab_row.findChildren(QToolButton, "CartoucheQuickButton")] if chrome is not None else None
            out["steps"].append({"row": idx.data(), "layoutToolbarHidden": lt.isHidden(), "quick": quick})
    R["reportTest"] = out


def close():
    if KEEP_OPEN:
        return
    win = CTX.get("win")
    if win is not None:
        R["windowSizeAtClose"] = [win.width(), win.height()]
        win.close()


def after_close():
    _record_state("afterClose1")


def reopen():
    if not TWICE or KEEP_OPEN:
        return
    CTX["designer"] = iface.openLayoutDesigner(CTX["layout"])
    CTX["win"] = CTX["designer"].window()


def second():
    if not TWICE or KEEP_OPEN:
        return
    win = CTX["win"]
    R["second"] = {
        "toolbarsVisible": {t.objectName(): t.isVisible() for t in win.findChildren(QToolBar) if t.parent() is win},
        "size": [win.width(), win.height()],
    }
    win.close()


def after_second():
    if TWICE and not KEEP_OPEN:
        _record_state(f"afterClose{CTX.setdefault('n', 2)}")


def more_cycles():
    """Open and close again until CYCLES closes are recorded."""
    n = CTX.setdefault("n", 2)
    if not TWICE or KEEP_OPEN or n >= CYCLES:
        return
    CTX["n"] = n + 1
    reopen()
    QTimer.singleShot(2500, lambda: (second(), QTimer.singleShot(500, after_second)))


def finish():
    with open(os.path.join(OUT_DIR, f"{LABEL}.designer.json"), "w") as fh:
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


sys._cartouche_designer_globals = globals()
run([(3000, build), (3500, dump), (200, ribbon), (300, tour), (300, atlas_test), (300, report_test), (500, close), (500, after_close), (300, reopen), (2500, second), (500, after_second)] + [(3500, more_cycles)] * 8 + [(500, lambda: None)])
