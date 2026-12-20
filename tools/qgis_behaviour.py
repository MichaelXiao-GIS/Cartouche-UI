"""Behaviour test: run inside QGIS with --code (see tools/run_qgis.sh behave).

Exercises, in the real QGIS window, the cases the adversarial review raised:

  shortcuts      every shortcut of an action on a toolbar Cartouche hid still has a
                 visible owner, so Qt fires it (plus one real key press)
  split buttons  Select / Measure / Vertex Tool start from QGIS's own choice; a
                 pick in the ribbon reaches QGIS (which remembers it); "Show Vertex
                 Editor" never becomes the default; the digitizing-technique button
                 follows QGIS when QGIS changes the technique
  lazy menus     Open Layout is enabled although QGIS fills it only when it opens
  map only       View > Toggle Map Only gives the window its title bar back
  plugin bars    a toolbar a plugin adds at runtime is absorbed; when the plugin
                 adds a widget to it, it is shown again; when the plugin removes
                 it, nothing of it is left (no stale buttons, no ghost toolbar);
                 a widget on QGIS's Vector toolbar keeps that toolbar on screen
  user choice    a toolbar the user turns back on stays on across a rebuild

QGIS state touched by the test is put back before it quits. Writes
<out_dir>/<label>.behave.json and quits QGIS.
"""

import json
import os
import sys
import traceback

from qgis.core import Qgis, QgsApplication, QgsProject, QgsSettings
from qgis.PyQt.QtCore import Qt, QTimer
from qgis.PyQt.QtGui import QAction
from qgis.PyQt.QtWidgets import QApplication, QLineEdit, QToolBar, QWidget
from qgis.utils import iface

ARGS = sys.argv[1:]
OUT_DIR = ARGS[0] if ARGS else os.path.expanduser("~/Desktop")
LABEL = ARGS[1] if len(ARGS) > 1 else "behave"
os.makedirs(OUT_DIR, exist_ok=True)
CHECKS = {}
RESULT = {"label": LABEL, "checks": CHECKS, "info": {}, "errors": [], "pythonErrors": []}
CTX = {}
EXPANDED = Qt.WindowType.ExpandedClientAreaHint


def _on_message(message, tag, level):
    lvl = int(level.value) if hasattr(level, "value") else int(level)
    if tag.lower().startswith("python") or (tag == "Cartouche UI" and lvl >= int(Qgis.MessageLevel.Warning.value)):
        RESULT["pythonErrors"].append({"tag": tag, "level": lvl, "message": str(message)[:3000]})


try:
    QgsApplication.messageLog().messageReceived[str, str, Qgis.MessageLevel].connect(_on_message)
except (KeyError, TypeError):
    QgsApplication.messageLog().messageReceived.connect(_on_message)
QgsApplication.messageLog().logMessage("capture self-test", "Python capture-probe", Qgis.MessageLevel.Info)
RESULT["captureLive"] = any(e["tag"] == "Python capture-probe" for e in RESULT["pythonErrors"])
RESULT["pythonErrors"] = [e for e in RESULT["pythonErrors"] if e["tag"] != "Python capture-probe"]


def check(name, ok, **detail):
    CHECKS[name] = {"ok": bool(ok), **detail}


def plugin():
    import qgis.utils

    return qgis.utils.plugins.get("cartouche_ui")


def win():
    return iface.mainWindow()


def ribbon_buttons():
    p = plugin()
    out = []
    for page in p.chrome.pages.values():
        for g in page.groups:
            out.extend(g.buttons)
    return out


def by_source(name):
    for b in ribbon_buttons():
        if b.property("cartoucheSource") == name:
            return b
    return None


def name_of(act):
    return act.objectName() if act is not None else None


def toggle(on):
    plugin().toggle_action.setChecked(on)


# ---- steps ---------------------------------------------------------------
def s_start():
    p = plugin()
    RESULT["info"]["active"] = bool(p and p.active)
    if not (p and p.active):
        raise RuntimeError("Cartouche is not active: nothing to test")
    # a11y of the title row
    quick = [b for b in p.chrome.title_row.findChildren(QWidget) if b.objectName() == "CartoucheQuickButton"]
    check("quick_access_named", quick and all(b.accessibleName() for b in quick), names=[b.accessibleName() for b in quick])


def s_shortcuts():
    p = plugin()
    from cartouche_ui import ribbon_spec

    missing, total = [], 0
    for name in ribbon_spec.REPLACED_TOOLBARS:
        tb = win().findChild(QToolBar, name)
        if tb is None or not tb.isHidden():
            continue
        for act in p._toolbar_actions(tb):
            if act.shortcut().isEmpty():
                continue
            total += 1
            owners = [o for o in act.associatedObjects() if isinstance(o, QWidget) and o.isVisible()]
            if not owners:
                missing.append(f"{act.objectName()} {act.shortcut().toString()}")
    check("shortcuts_have_visible_owner", total > 0 and not missing, total=total, missing=missing)

    # one real key press, if QGIS is the active app (it is when launched by the harness)
    act = p.chrome.resolver.action("mActionIdentify")
    canvas = iface.mapCanvas()
    RESULT["info"]["activeWindow"] = QApplication.activeWindow() is win()
    if act is not None and not act.shortcut().isEmpty() and QApplication.activeWindow() is win():
        from qgis.PyQt.QtTest import QTest

        iface.actionPan().trigger()
        seq = act.shortcut()[0]
        canvas.setFocus()
        QTest.keyClick(canvas, seq.key(), seq.keyboardModifiers())
        tool = canvas.mapTool()
        check("identify_shortcut_fires", tool is not None and tool.action() is act, key=act.shortcut().toString(), tool=type(tool).__name__ if tool else None)
        iface.actionPan().trigger()


def _pick(btn, src, prefer):
    for act in list(src.actions()) + (list(src.menu().actions()) if src.menu() else []):
        if act.objectName() in prefer and act is not src.defaultAction():
            return act
    return None


def s_split_buttons():
    for source, setting, prefer in (
        ("ActionSelect", "UI/selectTool", ("mActionSelectPolygon", "mActionSelectFreehand", "mActionSelectRadius")),
        ("ActionMeasure", "UI/measureTool", ("mActionMeasureArea", "mActionMeasureAngle")),
    ):
        btn = by_source(source)
        src = plugin().chrome.resolver.toolbutton(source)
        if btn is None or src is None:
            check(f"{source}_present", False)
            continue
        start = src.defaultAction()
        check(f"{source}_starts_from_qgis", btn.defaultAction() is start, ribbon=name_of(btn.defaultAction()), qgis=name_of(start))
        other = _pick(btn, src, prefer)
        before = QgsSettings().value(setting)
        btn.triggered.emit(other)  # what a pick in the ribbon's drop-down emits
        after = QgsSettings().value(setting)
        check(
            f"{source}_pick_reaches_qgis",
            src.defaultAction() is other and btn.defaultAction() is other and after != before,
            picked=name_of(other), qgis=name_of(src.defaultAction()), setting=[before, after],
        )
        btn.triggered.emit(start)  # put QGIS's choice back
        if before is None:
            QgsSettings().remove(setting)
        RESULT["info"][f"{source}_restored"] = src.defaultAction() is start and QgsSettings().value(setting) == before

    btn = by_source("ActionVertexTool")
    src = plugin().chrome.resolver.toolbutton("ActionVertexTool")
    if btn is not None and src is not None:
        check("vertex_starts_from_qgis", btn.defaultAction() is src.defaultAction(), ribbon=name_of(btn.defaultAction()), qgis=name_of(src.defaultAction()))
        editor = next((a for a in src.actions() if a.property("no_default_action")), None)
        before = btn.defaultAction()
        if editor is not None:
            btn.triggered.emit(editor)
        check("vertex_editor_never_default", editor is not None and btn.defaultAction() is before and src.defaultAction() is before, editor=name_of(editor))


def s_digitize_change():
    btn = by_source("mDigitizeModeToolButton")
    src = plugin().chrome.resolver.toolbutton("mDigitizeModeToolButton")
    if btn is None or src is None or src.menu() is None:
        check("digitize_present", False, btn=btn is not None, src=src is not None)
        return
    CTX["dig_start"] = src.defaultAction()
    others = [a for a in src.menu().actions() if not a.isSeparator() and a is not src.defaultAction() and a.isCheckable()]
    RESULT["info"]["digitize_menu"] = [a.objectName() or a.text() for a in src.menu().actions() if not a.isSeparator()]
    if not others:
        check("digitize_follows_qgis", False, reason="no other technique")
        return
    CTX["dig_other"] = others[0]
    src.menu().triggered.emit(others[0])  # how QGIS's technique manager hears a pick


def s_digitize_check():
    btn = by_source("mDigitizeModeToolButton")
    src = plugin().chrome.resolver.toolbutton("mDigitizeModeToolButton")
    other = CTX.get("dig_other")
    if other is None or btn is None:
        return
    check(
        "digitize_follows_qgis",
        src.defaultAction() is other and btn.defaultAction() is other,
        qgis=name_of(src.defaultAction()) or src.defaultAction().text(),
        ribbon=name_of(btn.defaultAction()) or btn.defaultAction().text(),
    )
    src.menu().triggered.emit(CTX["dig_start"])


def s_lazy_menu():
    from cartouche_ui.ribbon import MenuButton

    found = [b for b in ribbon_buttons() if isinstance(b, MenuButton) and b._menu.objectName() == "mLayoutsMenu"]
    check("open_layout_enabled", found and all(b.isEnabled() for b in found), count=len(found))


def s_map_only_on():
    CTX["flags_before"] = int(win().windowFlags().value) if hasattr(win().windowFlags(), "value") else int(win().windowFlags())
    plugin().chrome.resolver.action("mActionToggleMapOnly").trigger()


def s_map_only_check():
    flags = win().windowFlags()
    check(
        "map_only_restores_title_bar",
        not plugin().bar.isVisible() and not (flags & EXPANDED),
        ribbon_visible=plugin().bar.isVisible(),
        expanded=bool(flags & EXPANDED),
    )
    plugin().chrome.resolver.action("mActionToggleMapOnly").trigger()


def s_map_only_back():
    from cartouche_ui import ribbon_spec

    flags = win().windowFlags()
    shown_again = [n for n in ribbon_spec.REPLACED_TOOLBARS if (tb := win().findChild(QToolBar, n)) is not None and tb.isVisible()]
    from cartouche_ui import os_support

    # the unified title bar comes back on macOS; Windows keeps its own title bar throughout
    title_ok = bool(flags & EXPANDED) if os_support.is_mac() else not (flags & EXPANDED)
    check(
        "map_only_back",
        plugin().bar.isVisible() and title_ok and not shown_again,
        ribbon_visible=plugin().bar.isVisible(),
        expanded=bool(flags & EXPANDED),
        replaced_toolbars_visible=shown_again,
    )


def s_plugin_bar_add():
    tb = iface.addToolBar("ZZ Test Plugin")
    tb.setObjectName("zzTestPluginToolbar")
    act = QAction("ZZ test action", tb)
    act.setObjectName("zzTestAction")
    tb.addAction(act)
    CTX["tb"], CTX["act"] = tb, act
    tb2 = iface.addToolBar("ZZ Test Plugin 2")
    tb2.setObjectName("zzTestPluginToolbar2")
    act2 = QAction("ZZ test action 2", tb2)
    act2.setObjectName("zzTestAction2")
    tb2.addAction(act2)
    CTX["tb2"], CTX["act2"] = tb2, act2


def _mirrored(act):
    """A ribbon button for act that the user can reach (on its page, not hidden)."""
    for page in plugin().chrome.pages.values():
        for g in page.groups:
            for b in g.buttons:
                if hasattr(b, "defaultAction") and b.defaultAction() is act and b.isVisibleTo(page):
                    return True
    return False


def s_plugin_bar_absorbed():
    tb, tb2 = CTX["tb"], CTX["tb2"]
    check("runtime_toolbar_absorbed", tb.isHidden() and plugin().chrome.has_mirror(tb) and _mirrored(CTX["act"]), hidden=tb.isHidden())
    # the plugin now adds a widget the ribbon cannot show
    CTX["edit"] = QLineEdit()
    CTX["edit"].setPlaceholderText("zz search")
    tb.addWidget(CTX["edit"])
    # a widget on a QGIS plugin-host toolbar
    CTX["vec_edit"] = QLineEdit()
    CTX["vec_action"] = iface.addVectorToolBarWidget(CTX["vec_edit"])
    # the second plugin removes its toolbar but keeps the object
    win().removeToolBar(tb2)


def s_plugin_bar_widget():
    tb = CTX["tb"]
    vec = win().findChild(QToolBar, "mVectorToolBar")
    check("widget_toolbar_shown_again", tb.isVisible() and CTX["edit"].isVisible(), visible=tb.isVisible())
    check("vector_toolbar_widget_visible", vec is not None and CTX["vec_edit"].isVisible(), vector_visible=vec.isVisible() if vec else None)
    check("removed_toolbar_buttons_gone", not _mirrored(CTX["act2"]))
    toggle(False)  # teardown must not bring the removed toolbar back as a ghost


def s_plugin_bar_off():
    tb2 = CTX["tb2"]
    check("removed_toolbar_no_ghost", not tb2.isVisible(), visible=tb2.isVisible(), area=int(win().toolBarArea(tb2).value))
    toggle(True)


def s_plugin_bar_delete():
    tb = CTX["tb"]
    win().removeToolBar(tb)
    tb.deleteLater()
    CTX["tb2"].deleteLater()
    iface.vectorToolBar().removeAction(CTX["vec_action"])


def s_plugin_bar_deleted():
    check("deleted_toolbar_buttons_gone", not _mirrored(CTX["act"]) if not _dead(CTX["act"]) else True)


def _dead(obj):
    from qgis.PyQt import sip

    return obj is None or sip.isdeleted(obj)


def s_user_toolbar_show():
    tb = win().findChild(QToolBar, "mFileToolBar")
    CTX["file"] = tb
    check("file_toolbar_hidden_by_cartouche", tb.isHidden())
    tb.toggleViewAction().trigger()  # the user: View > Toolbars > Project Toolbar


def s_user_toolbar_rebuild():
    from cartouche_ui import settings

    CTX["shown_setting"] = sorted(settings.get_set("shown_toolbars"))
    toggle(False)
    toggle(True)


def s_user_toolbar_check():
    tb = CTX["file"]
    check("user_shown_toolbar_stays", tb.isVisible() and "mFileToolBar" in CTX["shown_setting"], visible=tb.isVisible(), setting=CTX["shown_setting"])
    # put things back: the user hides it again, Cartouche forgets the choice
    tb.toggleViewAction().trigger()
    from cartouche_ui import settings

    settings.set_set("shown_toolbars", set())
    plugin()._user_toolbars.discard("mFileToolBar")
    toggle(False)


def s_cleanup():
    tb = CTX["file"]
    if tb.isHidden():
        tb.show()  # stock QGIS shows it
    toggle(True)


def finish():
    try:
        RESULT["info"]["final_active"] = bool(plugin().active)
        RESULT["pass"] = (
            all(c["ok"] for c in CHECKS.values())
            and not RESULT["errors"]
            and not RESULT["pythonErrors"]
            and RESULT["captureLive"]
            and len(CHECKS) >= 15
        )
    except Exception:  # noqa: BLE001
        RESULT["errors"].append(traceback.format_exc())
        RESULT["pass"] = False
    with open(os.path.join(OUT_DIR, f"{LABEL}.behave.json"), "w") as fh:
        json.dump(RESULT, fh, indent=1, default=str)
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
    (4000, s_start),
    (200, s_shortcuts),
    (300, s_split_buttons),
    (200, s_digitize_change),
    (400, s_digitize_check),
    (200, s_lazy_menu),
    (200, s_map_only_on),
    (1200, s_map_only_check),
    (1500, s_map_only_back),
    (300, s_plugin_bar_add),
    (1200, s_plugin_bar_absorbed),
    (1200, s_plugin_bar_widget),
    (1500, s_plugin_bar_off),
    (1500, s_plugin_bar_delete),
    (1200, s_plugin_bar_deleted),
    (300, s_user_toolbar_show),
    (500, s_user_toolbar_rebuild),
    (1500, s_user_toolbar_check),
    (1200, s_cleanup),
    (2000, lambda: None),
]
sys._cartouche_behave_globals = globals()
run(_STEPS)
