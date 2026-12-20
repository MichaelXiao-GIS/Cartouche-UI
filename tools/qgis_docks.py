"""Docked panels probe: run inside QGIS with --code (see tools/run_qgis.sh docks).

Starts with Cartouche switched off (stock), docks Layer Styling on the right at
340 px above the Processing Toolbox (the split layout of a 948-px screen), and for
four polygon layers (single symbol, categorized, graduated, rule-based renderers)
records the styling page's minimum width, the viewport width and the horizontal
and vertical scroll ranges. Then switches Cartouche on, measures again, captures
the panel, docks a Processing algorithm form and checks that QGIS's yellow
invalid-value cue still shows there, switches Cartouche off and measures once more
(off must equal stock), and on again. Writes <out>/<label>.docks.json and
<label>-docks-*.png, then quits QGIS.
"""

import json
import os
import random
import sys
import traceback

from qgis.core import (
    Qgis,
    QgsApplication,
    QgsCategorizedSymbolRenderer,
    QgsClassificationEqualInterval,
    QgsFeature,
    QgsGeometry,
    QgsGradientColorRamp,
    QgsGraduatedSymbolRenderer,
    QgsPointXY,
    QgsProject,
    QgsRendererCategory,
    QgsRuleBasedRenderer,
    QgsSingleSymbolRenderer,
    QgsSymbol,
    QgsVectorLayer,
)
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtGui import QColor, QImage
from qgis.PyQt.QtWidgets import QApplication, QBoxLayout, QComboBox, QDockWidget, QListWidget, QScrollArea, QWidget
from qgis.utils import iface

ARGS = sys.argv[1:]
OUT_DIR = ARGS[0] if ARGS else os.path.expanduser("~/Desktop")
LABEL = ARGS[1] if len(ARGS) > 1 else "docks"
WIDTH = int(ARGS[2]) if len(ARGS) > 2 else 340
RESULT = {"label": LABEL, "errors": [], "pythonErrors": [], "phases": {}, "checks": {}, "width": WIDTH}
MW = iface.mainWindow()
KEEP = {}
KINDS = ("single", "categorized", "graduated", "rule")
DOCK_BEGIN = "/* cartouche-ui:dock:begin */"


def _on_message(message, tag, level):
    lvl = int(level.value) if hasattr(level, "value") else int(level)
    if tag.lower().startswith("python") or (tag == "Cartouche UI" and lvl >= int(Qgis.MessageLevel.Warning.value)):
        RESULT["pythonErrors"].append({"tag": tag, "message": str(message)[:3000]})


QgsApplication.messageLog().messageReceived[str, str, Qgis.MessageLevel].connect(_on_message)


def plugin():
    import qgis.utils

    return qgis.utils.plugins.get("cartouche_ui")


def plugin_toggle(on):
    plugin().toggle_action.setChecked(on)


def make_layers():
    random.seed(3)
    names = ["Afghanistan", "Albania", "Algeria", "Andorra", "Angola", "Argentina", "Armenia", "Australia",
             "Austria", "Azerbaijan", "Bahamas", "Bahrain", "Bangladesh", "Barbados", "Belarus", "Belgium"]
    for kind in KINDS:
        vl = QgsVectorLayer("Polygon?crs=EPSG:4326&field=pop:double&field=name:string(30)", f"Countries {kind}", "memory")
        feats = []
        for i, n in enumerate(names):
            f = QgsFeature(vl.fields())
            x, y = i % 4, i // 4
            f.setGeometry(QgsGeometry.fromPolygonXY([[QgsPointXY(x, y), QgsPointXY(x + 1, y), QgsPointXY(x + 1, y + 1), QgsPointXY(x, y + 1)]]))
            f.setAttributes([round(random.uniform(1000, 1.4e9), 2), n])
            feats.append(f)
        vl.dataProvider().addFeatures(feats)
        vl.updateExtents()
        sym = QgsSymbol.defaultSymbol(vl.geometryType())
        if kind == "single":
            r = QgsSingleSymbolRenderer(sym)
        elif kind == "categorized":
            cats = []
            for f in vl.getFeatures():
                s = QgsSymbol.defaultSymbol(vl.geometryType())
                s.setColor(QColor.fromHsv(random.randint(0, 359), 160, 220))
                cats.append(QgsRendererCategory(f["name"], s, f["name"]))
            r = QgsCategorizedSymbolRenderer("name", cats)
        elif kind == "graduated":
            r = QgsGraduatedSymbolRenderer("pop")
            r.setSourceSymbol(sym)
            r.setSourceColorRamp(QgsGradientColorRamp(QColor(255, 245, 240), QColor(103, 0, 13)))
            r.setClassificationMethod(QgsClassificationEqualInterval())
            r.updateClasses(vl, 5)
        else:
            r = QgsRuleBasedRenderer(sym)
            rule = r.rootRule().children()[0]
            rule.setLabel("Large countries with a long label")
            rule.setFilterExpression('"pop" > 100000000')
        vl.setRenderer(r)
        QgsProject.instance().addMapLayer(vl)
        KEEP[kind] = vl


def styling_dock():
    return MW.findChild(QDockWidget, "LayerStyling")


def open_dock():
    d = styling_dock()
    tb = MW.findChild(QDockWidget, "ProcessingToolboxDockWidget")
    for other in MW.findChildren(QDockWidget):
        if other not in (d, tb) and other.isVisible() and MW.dockWidgetArea(other) == Qt.DockWidgetArea.RightDockWidgetArea:
            other.hide()
    for w in (d, tb):
        if w is not None and w.isFloating():
            w.setFloating(False)
    MW.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, d)
    d.show()
    d.raise_()
    if tb is not None:
        tb.show()
        MW.splitDockWidget(d, tb, Qt.Orientation.Vertical)
        MW.resizeDocks([d, tb], [MW.height() // 2, MW.height() // 2], Qt.Orientation.Vertical)
    MW.resizeDocks([d], [WIDTH], Qt.Orientation.Horizontal)
    lw = d.widget().findChild(QListWidget, "mOptionsListWidget")
    if lw is not None:
        lw.setCurrentRow(0)


def show_layer(kind):
    iface.setActiveLayer(KEEP[kind])


def page_info():
    d = styling_dock()
    MW.resizeDocks([d], [WIDTH], Qt.Orientation.Horizontal)
    QApplication.processEvents()
    stack = d.widget().findChild(QWidget, "mWidgetStack")
    sa = stack.findChild(QScrollArea, "scrollArea") if stack is not None else None
    info = {"dockW": d.width(), "dockH": d.height(), "dockSheet": DOCK_BEGIN in (d.styleSheet() or "")}
    if sa is not None and sa.widget() is not None:
        hb, vb = sa.horizontalScrollBar(), sa.verticalScrollBar()
        info.update({
            "viewportW": sa.viewport().width(),
            "pageMinW": sa.widget().minimumSizeHint().width(),
            "pageMinH": sa.widget().minimumSizeHint().height(),
            "hRange": hb.maximum() if hb.isVisible() else 0,
            "vRange": vb.maximum() if vb.isVisible() else 0,
        })
    info["stackedRows"] = sum(1 for lay in d.findChildren(QBoxLayout) if lay.direction() == QBoxLayout.Direction.TopToBottom
                              and lay.objectName() in ("horizontalLayout_3",))
    info["comboMins"] = sorted({c.minimumWidth() for c in d.findChildren(QComboBox) if c.minimumWidth() > 0})
    return info


def measure_all(phase):
    steps = []
    for kind in KINDS:
        steps.append((300, lambda k=kind: show_layer(k)))
        steps.append((1200, lambda k=kind, ph=phase: RESULT["phases"].setdefault(ph, {}).__setitem__(k, page_info())))
    return steps


def capture(name):
    d = styling_dock()
    d.grab().save(os.path.join(OUT_DIR, f"{LABEL}-docks-{name}.png"))


def _yellow(w):
    img = w.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)
    n = 0
    for y in range(0, img.height()):
        for x in range(0, img.width()):
            c = img.pixelColor(x, y)
            if c.red() > 230 and c.green() > 230 and c.blue() < 80:
                n += 1
    return n


def processing_open():
    from processing.gui.algorithm_widget import AlgorithmWidget

    alg = QgsApplication.processingRegistry().createAlgorithmById("native:renametablefield")
    w = AlgorithmWidget(alg, False, MW, initialState=Qgis.DockableWidgetInitialState.ForceDocked)
    KEEP["alg"] = w


def processing_check(tag):
    w = KEEP["alg"]
    dock = next((d for d in MW.findChildren(QDockWidget) if d.widget() is w), None)
    target = w.parametersWidget().wrapper("NEW_NAME").wrappedWidget()
    target.setText("")
    w.runAlgorithm()  # empty name: QGIS flags the field (palette Base yellow)
    QApplication.processEvents()
    sheet = dock.styleSheet() if dock is not None else ""
    RESULT["checks"][f"processing_{tag}"] = {
        "docked": dock is not None,
        "dockSheet": DOCK_BEGIN in sheet,
        "fieldRules": "QLineEdit:no-frame" in sheet,
        "yellowPx": _yellow(target),
    }
    if dock is not None:
        dock.grab().save(os.path.join(OUT_DIR, f"{LABEL}-docks-processing-{tag}.png"))


def processing_close():
    w = KEEP.pop("alg", None)
    dock = next((d for d in MW.findChildren(QDockWidget) if w is not None and d.widget() is w), None)
    if dock is not None:
        dock.close()
        dock.deleteLater()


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
        modal = QApplication.activeModalWidget()
        if modal is not None and "modalAfter" not in RESULT:
            RESULT["modalAfter"] = getattr(fn, "__name__", "?") + f" (step {len(_STEPS) - len(steps)})"
            RESULT["modalText"] = modal.text() if hasattr(modal, "text") else modal.metaObject().className()
        run(steps[1:])

    QTimer.singleShot(delay, step)


def finish():
    ph = RESULT["phases"]
    c = RESULT["checks"]
    try:
        keys = ("pageMinW", "hRange", "viewportW", "comboMins")
        c["off_vs_stock"] = {k: {x: (ph["stock"][k].get(x), ph["off"][k].get(x)) for x in keys if ph["stock"][k].get(x) != ph["off"][k].get(x)}
                             for k in KINDS if any(ph["stock"][k].get(x) != ph["off"][k].get(x) for x in keys)}
        c["on_hRange"] = {k: ph["on"][k].get("hRange") for k in KINDS}
        c["reon_vs_on"] = {k: (ph["on"][k].get("hRange"), ph["reon"][k].get("hRange")) for k in KINDS
                           if ph["on"][k].get("hRange") != ph["reon"][k].get("hRange")}
        p_on = c.get("processing_on", {})
        c["pass"] = (not c["off_vs_stock"] and not c["reon_vs_on"] and all(v == 0 for v in c["on_hRange"].values())
                     and all(ph["on"][k].get("dockSheet") for k in KINDS) and not any(ph["off"][k].get("dockSheet") for k in KINDS)
                     and p_on.get("docked") and p_on.get("dockSheet") and not p_on.get("fieldRules") and p_on.get("yellowPx", 0) > 500
                     and not RESULT["errors"] and not RESULT["pythonErrors"])
    except Exception:  # noqa: BLE001
        RESULT["errors"].append(traceback.format_exc())
    with open(os.path.join(OUT_DIR, f"{LABEL}.docks.json"), "w") as fh:
        json.dump(RESULT, fh, indent=1)
    d = styling_dock()
    if d is not None:
        d.hide()  # no more live updates of the layer styles

    def quit_now():
        # the probe's memory layers would make QGIS ask about losing scratch layers
        QgsProject.instance().removeAllMapLayers()
        QgsProject.instance().setDirty(False)
        QgsApplication.instance().quit()

    def still_here():
        # quit() did not end the event loop: record what holds it (a modal window?)
        modal = QApplication.activeModalWidget()
        if modal is not None and hasattr(modal, "text"):
            RESULT.setdefault("quitModal", modal.text())
        tops = [f"{w.metaObject().className()}:{w.objectName()}:{w.windowTitle()}" for w in QApplication.topLevelWidgets() if w.isVisible()]
        with open(os.path.join(OUT_DIR, f"{LABEL}.quit-debug.txt"), "w") as fh:
            fh.write(f"modal={modal.metaObject().className() if modal else None} {modal.windowTitle() if modal else ''}\n")
            fh.write("\n".join(tops))
            fh.write("\ntext=" + str(RESULT.get("quitModal")) + "\nfirst seen after step: " + str(RESULT.get("modalAfter")))
        QgsProject.instance().setDirty(False)
        QgsApplication.exit(0)

    QTimer.singleShot(300, quit_now)
    QTimer.singleShot(8000, still_here)


_STEPS = [(1500, make_layers), (300, open_dock), (800, lambda: None)]
_STEPS += measure_all("stock")
_STEPS += [(100, lambda: plugin_toggle(True)), (1500, open_dock)]
_STEPS += measure_all("on")
_STEPS += [(300, lambda: show_layer("graduated")), (1200, lambda: capture("on-graduated")),
           (300, lambda: show_layer("categorized")), (1200, lambda: capture("on-categorized")),
           (300, processing_open), (1500, lambda: processing_check("on")), (300, processing_close)]
_STEPS += [(100, lambda: plugin_toggle(False)), (1500, open_dock)]
_STEPS += measure_all("off")
_STEPS += [(300, processing_open), (1500, lambda: processing_check("off")), (300, processing_close)]
_STEPS += [(100, lambda: plugin_toggle(True)), (1500, open_dock)]
_STEPS += measure_all("reon")
_STEPS += [(500, lambda: None)]
sys._cartouche_docks_globals = globals()
run(_STEPS)
