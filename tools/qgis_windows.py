"""Window tour: run inside QGIS with --code (see tools/run_qgis.sh windows).

Opens the windows Stage 2 restyles and captures each one (widget grab, so the
screen is never captured): the main window with the Processing Toolbox shown,
vector Layer Properties (Symbology page), Options, a Processing algorithm
dialog, and the Layer menu popped up. Modal dialogs are captured and closed by
a timer that runs inside their own event loop. Writes
<out_dir>/<label>-<window>.png and <label>.windows.json, then quits QGIS.
"""

import json
import os
import sys
import traceback

from qgis.core import Qgis, QgsApplication, QgsProject, QgsVectorLayer
from qgis.PyQt.QtCore import QPoint, QTimer
from qgis.PyQt.QtGui import QAction as QAction_
from qgis.PyQt.QtWidgets import QApplication, QDockWidget, QMenu
from qgis.utils import iface

ARGS = sys.argv[1:]
OUT_DIR = ARGS[0] if ARGS else os.path.expanduser("~/Desktop")
LABEL = ARGS[1] if len(ARGS) > 1 else "windows"
RESULT = {"label": LABEL, "shots": {}, "errors": [], "pythonErrors": [], "windows": {}}


def _on_message(message, tag, level):
    lvl = int(level.value) if hasattr(level, "value") else int(level)
    if tag.lower().startswith("python") or (tag == "Cartouche UI" and lvl >= int(Qgis.MessageLevel.Warning.value)):
        RESULT["pythonErrors"].append({"tag": tag, "message": str(message)[:3000]})


QgsApplication.messageLog().messageReceived[str, str, Qgis.MessageLevel].connect(_on_message)


UNMAPPED = {}


def coverage(name, root):
    """QGIS theme icons still showing in root (buttons, actions, item views) that
    Cartouche has no drawing for."""
    try:
        from qgis.PyQt.QtCore import Qt
        from qgis.PyQt.QtGui import QAction
        from qgis.PyQt.QtWidgets import QAbstractButton, QAbstractItemView

        from cartouche_ui.iconswap import load_map, qgis_name

        mapping = _MAP.setdefault("map", load_map())

        def note(icon, where):
            n = qgis_name(icon)
            if n and n not in mapping:
                UNMAPPED.setdefault(n, set()).add(f"{name}:{where}")

        objs = list(root.findChildren(QAbstractButton)) + list(root.findChildren(QAction))
        for o in objs:
            note(o.icon(), type(o).__name__)
        for v in root.findChildren(QAbstractItemView):
            m = v.model()
            if m is None:
                continue
            stack = [m.index(r, 0) for r in range(min(m.rowCount(), 300))]
            seen = 0
            while stack and seen < 800:
                idx = stack.pop()
                seen += 1
                icon = idx.data(Qt.ItemDataRole.DecorationRole)
                if hasattr(icon, "cacheKey"):
                    note(icon, v.metaObject().className())
                if hasattr(v, "isExpanded") and v.isExpanded(idx):
                    stack.extend(m.index(r, 0, idx) for r in range(min(m.rowCount(idx), 100)))
    except Exception:  # noqa: BLE001
        RESULT["errors"].append(f"coverage {name}: {traceback.format_exc()}")


_MAP = {}


def shot(name, widget):
    if widget is None:
        RESULT["errors"].append(f"{name}: no widget")
        return
    coverage(name, widget)
    path = os.path.join(OUT_DIR, f"{LABEL}-{name}.png")
    widget.grab().save(path)
    RESULT["shots"][name] = path
    sheet = widget.styleSheet() or ""
    RESULT["windows"][name] = {"class": widget.metaObject().className(), "cartoucheBlock": "cartouche-ui:window:begin" in sheet, "size": [widget.width(), widget.height()]}
    try:
        RESULT["windows"][name]["sidebar"] = sidebar(name, widget)
        RESULT["windows"][name]["titlebar"] = titlebar(widget)
    except Exception:  # noqa: BLE001
        RESULT["errors"].append(f"{name} sidebar/titlebar: {traceback.format_exc()}")


def sidebar(name, widget):
    """Geometry of a QGIS options sidebar (Data Source Manager, Layer Properties,
    Options): where the current item and its highlight sit."""
    from qgis.PyQt.QtWidgets import QListWidget, QTreeView

    view = widget.findChild(QListWidget, "mOptionsListWidget")
    if view is None or not view.isVisible():
        view = widget.findChild(QTreeView, "mOptionsTreeView")
    if view is None or not view.isVisible():
        return None
    sb = view.verticalScrollBar()
    idx = view.currentIndex()
    rect = view.visualRect(idx) if idx.isValid() else None
    info = {
        "class": view.metaObject().className(),
        "width": view.width(),
        "minimumWidth": view.minimumWidth(),
        "viewportWidth": view.viewport().width(),
        "scrollBar": {"visible": sb.isVisible(), "width": sb.width() if sb.isVisible() else 0},
        "iconSize": [view.iconSize().width(), view.iconSize().height()],
        "current": [rect.x(), rect.y(), rect.width(), rect.height()] if rect is not None else None,
        "delegate": view.itemDelegate().metaObject().className() if view.itemDelegate() else None,
        "frameWidth": view.frameWidth(),
        "wordWrap": view.wordWrap() if hasattr(view, "wordWrap") else None,
    }
    frame = view.parentWidget()
    (frame if frame is not None else view).grab().save(os.path.join(OUT_DIR, f"{LABEL}-{name}-sidebar.png"))
    return info


def titlebar(widget):
    """Whether the window's title bar is see-through and which colour it shows."""
    from qgis.PyQt.QtCore import Qt

    info = {"noTitleBarBackground": bool(widget.windowFlags() & Qt.WindowType.NoTitleBarBackgroundHint)}
    try:
        from cartouche_ui import macos

        getter = getattr(macos, "window_background", None)
        info["nsBackground"] = getter(widget) if getter else None
    except Exception:  # noqa: BLE001
        info["nsBackground"] = None
    return info


def layer():
    return next(iter(QgsProject.instance().mapLayers().values()), None)


def load_data():
    path = os.path.join(QgsApplication.pkgDataPath(), "resources", "data", "world_map.gpkg")
    lyr = QgsVectorLayer(path + "|layername=countries", "Countries", "ogr")
    if lyr.isValid():
        QgsProject.instance().addMapLayer(lyr)


def toolbox():
    for d in iface.mainWindow().findChildren(QDockWidget):
        if "rocessing" in d.objectName() or "Processing" in d.windowTitle():
            d.show()
            d.raise_()
            RESULT["toolbox"] = d.objectName()
            return
    RESULT["errors"].append("no Processing Toolbox dock")


def capture_main():
    shot("main", iface.mainWindow())


def modal(name, opener, pages=()):
    """Open a modal dialog; capture it (and some pages) from inside its event loop."""

    def grab_and_close():
        try:
            dlg = QApplication.activeModalWidget()
            shot(name, dlg)
            from qgis.PyQt.QtWidgets import QDialogButtonBox

            from cartouche_ui.iconswap import qgis_name, source_paths

            info = []
            for bb in dlg.findChildren(QDialogButtonBox) if dlg is not None else []:
                for b in bb.buttons():
                    info.append({"text": b.text(), "iconNull": b.icon().isNull(), "qgis": qgis_name(b.icon()), "paths": source_paths(b.icon())[:2], "iconSize": [b.iconSize().width(), b.iconSize().height()]})
            RESULT.setdefault("buttons", {})[name] = info
            for i, page in enumerate(pages):
                try:
                    page(dlg)
                    QApplication.processEvents()
                    shot(f"{name}-{i + 1}", dlg)
                except Exception:  # noqa: BLE001
                    RESULT["errors"].append(f"{name} page {i}: {traceback.format_exc()}")
            if dlg is not None:
                dlg.reject()
        except Exception:  # noqa: BLE001
            RESULT["errors"].append(f"{name}: {traceback.format_exc()}")

    QTimer.singleShot(2500, grab_and_close)
    opener()


def layer_properties():
    modal("layerprops", lambda: iface.showLayerProperties(layer(), "mOptsPage_Symbology"), pages=(_select_page("mOptsPage_AttributesForm"), _select_page("mOptsPage_DataDependencies"), _select_page("mOptsPage_SourceFields"), _select_page("mOptsPage_Source")))


def _select_page(object_name):
    def go(dlg):
        stack = dlg.findChild(__import__("qgis.PyQt.QtWidgets", fromlist=["QStackedWidget"]).QStackedWidget, "mOptionsStackedWidget")
        page = dlg.findChild(__import__("qgis.PyQt.QtWidgets", fromlist=["QWidget"]).QWidget, object_name)
        if stack is not None and page is not None:
            idx = stack.indexOf(page)
            lst = dlg.findChild(__import__("qgis.PyQt.QtWidgets", fromlist=["QListWidget"]).QListWidget, "mOptionsListWidget")
            if lst is not None and idx >= 0:
                lst.setCurrentRow(idx)

    return go


def options():
    modal("options", lambda: iface.showOptionsDialog(iface.mainWindow()))


_ALG = {}


def processing_dialog():
    import processing

    dlg = processing.createAlgorithmDialog("native:distancematrix")
    _ALG["dlg"] = dlg
    dlg.show()
    dlg.raise_()
    dlg.activateWindow()


def capture_processing():
    dlg = _ALG.get("dlg")
    win = dlg.window() if dlg is not None else None
    shot("processing", win)
    # where do the buttons get their styling from? (debug aid)
    from qgis.PyQt.QtWidgets import QPushButton

    info = []
    for b in (win.findChildren(QPushButton) if win is not None else [])[:3]:
        chain, w = [], b
        while w is not None:
            sh = w.styleSheet() or ""
            chain.append({"cls": w.metaObject().className(), "name": w.objectName(), "sheet": len(sh), "cartouche": "cartouche-ui:window:begin" in sh, "tail": sh[-160:] if sh else ""})
            w = w.parentWidget()
        info.append({"button": b.text(), "style": b.style().metaObject().className(), "chain": chain})
    RESULT["processingButtons"] = info


def close_processing():
    dlg = _ALG.pop("dlg", None)
    if dlg is not None:
        dlg.window().close()


def attribute_table():
    _ALG["table"] = iface.showAttributeTable(layer())


def capture_table():
    t = _ALG.pop("table", None)
    if t is not None:
        win = t.window()
        shot("table", win)
        win.close()


def data_source_manager():
    act = iface.mainWindow().findChild(QAction_, "mActionDataSourceManager")
    if act is not None:
        act.trigger()


def capture_dsm():
    for w in QApplication.topLevelWidgets():
        if w.isVisible() and w.metaObject().className() == "QgsDataSourceManagerDialog":
            shot("dsm", w)
            w.close()
            return
    RESULT["errors"].append("no data source manager window")


def expression_builder():
    from qgis.gui import QgsExpressionBuilderDialog

    d = QgsExpressionBuilderDialog(layer(), "", iface.mainWindow())
    _ALG["expr"] = d
    d.show()


def capture_expression():
    d = _ALG.pop("expr", None)
    if d is not None:
        shot("expression", d)
        d.close()


def layer_menu():
    m = iface.mainWindow().findChild(QMenu, "mLayerMenu")
    _ALG["menu"] = m
    if m is not None:
        m.popup(iface.mainWindow().mapToGlobal(QPoint(200, 200)))


def capture_menu():
    m = _ALG.pop("menu", None)
    if m is not None:
        shot("menu", m)
        m.hide()


def finish():
    RESULT["unmapped"] = {k: sorted(v) for k, v in sorted(UNMAPPED.items())}
    diag = sys.modules.get("cartouche_ui.diag")
    RESULT["cartoucheLog"] = list(getattr(diag, "BUFFER", []))[-20:]
    with open(os.path.join(OUT_DIR, f"{LABEL}.windows.json"), "w") as fh:
        json.dump(RESULT, fh, indent=1)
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
            RESULT["errors"].append(f"{getattr(fn, '__name__', fn)}: {traceback.format_exc()}")
        run(steps[1:])

    QTimer.singleShot(delay, step)


_STEPS = [
    (1500, load_data),
    (3500, toolbox),
    (1500, capture_main),
    (300, layer_properties),
    (800, options),
    (800, processing_dialog),
    (2500, capture_processing),
    (300, close_processing),
    (500, attribute_table),
    (2500, capture_table),
    (500, data_source_manager),
    (2500, capture_dsm),
    (500, expression_builder),
    (2500, capture_expression),
    (500, layer_menu),
    (800, capture_menu),
    (500, lambda: None),
]
sys._cartouche_windows_globals = globals()
run(_STEPS)
