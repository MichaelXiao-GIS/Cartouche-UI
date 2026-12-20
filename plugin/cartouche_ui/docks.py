"""Cartouche's rules for the main window's dock widgets (panels), and the levers that
let panels of controls fit a narrow dock (research/18-docks.md).

Two parts, both per dock and undone exactly at switch-off:

1. DockStyler puts qss_ui.dock() into each known QGIS dock's OWN stylesheet, between
   the markers below. A dock's own sheet is closer than the main window's, so the
   variant can be chosen per dock: a docked Processing form gets no field rules
   (Processing flags an invalid value through the field's palette, which a stylesheet
   border hides), panels that are mostly one list keep it flat, panels of controls
   get rounded boxes. Only docks Cartouche knows are styled (by objectName, or by the
   class of the widget QgsDockableWidgetHelper puts in its docks); other plugins'
   docks stay as they are. QGIS sets no stylesheet on its docks.

2. _DockFit, for panels of controls (Layer Styling, Temporal Controller, ...), makes
   their pages need less width, with presentation-only, reversible changes:
   * current page only: pages of a QStackedWidget (and of tab widgets) that are not
     shown get an Ignored size policy, so a hidden page no longer sets the width
     (QGIS does the same in QgsOptionsDialogBase and QgsStackedWidget);
   * wide drop-down lists may shrink to about eight characters when space is short
     (a minimum width; their preferred width is unchanged, so they take their
     natural width again in a wider dock);
   * a row of push buttons that still does not fit stacks vertically, and goes back
     to a row when the dock is wide enough again.
   Each change is recorded with the value it replaced and put back only if it is still
   Cartouche's value (QGIS may have changed it since).
"""

from qgis.PyQt.QtCore import QEvent, QObject, QTimer, pyqtSlot
from qgis.PyQt.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QApplication,
    QBoxLayout,
    QComboBox,
    QDockWidget,
    QLayout,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QWidget,
)

from .windows import _ComboWatch, _KeepLineEditLook, _ptr, alive, has_processing_form

BEGIN = "/* cartouche-ui:dock:begin */"
END = "/* cartouche-ui:dock:end */"

# QGIS 4.4's docks by objectName (live inventory, research/18-docks.md section 1)
FORM_DOCKS = {
    "LayerStyling",
    "Temporal Controller",
    "GPSInformation",
    "AdvancedDigitizingTools",
    "Snapping and Digitizing Options",
    "TransformMeshVerticesDockWidget",
}
PANEL_DOCKS = {
    "Layers",
    "LayerOrder",
    "Browser",
    "Browser2",
    "ProcessingToolboxDockWidget",
    "StatisticalSummaryDockWidget",
    "BookmarksDockWidget",
    "VertexEditor",
    "QgsGeometryValidationDockBase",
    "undo/redo dock",
    "DevTools",
    "MessageLog",
    "Overview",
    "theTileScaleDock",
    "ResultsViewer",
    "IdentifyResultsDock",
    "PythonConsole",
    "GeorefDockWidget",
}
# QgsDockableWidgetHelper makes a new dock with no objectName on every toggle: known
# by the class of the widget it hosts
HELPER_CONTENT = ("QgsAttributeTableDialog", "QgsMapCanvasDockWidget", "QgsElevationProfileWidget", "Qgs3DMapCanvasWidget")
PROCESSING_FORM = "QgsProcessingAlgorithmWidgetBase"
GROUP_WINDOW = "QDockWidgetGroupWindow"


def strip_block(sheet: str) -> str:
    if BEGIN not in sheet or END not in sheet:
        return sheet
    head, rest = sheet.split(BEGIN, 1)
    tail = rest.split(END, 1)[1]
    return (head.rstrip("\n") + tail.lstrip("\n")) if (head.strip() or tail.strip()) else ""


def relayout(d):
    """Drop every cached layout size in d, after Cartouche's rules or levers went: a
    hidden page or panel stack keeps the minimum it cached while they were active, and
    nothing else would recompute it in this session (review NF-1). Changes no state."""
    try:
        for lay in d.findChildren(QLayout):
            lay.invalidate()
        for w in [d] + d.findChildren(QWidget):
            w.updateGeometry()
    except RuntimeError:
        pass


def dock_kind(dock):
    """'form', 'panel', 'processing' or None (a dock Cartouche does not know)."""
    w = dock.widget()
    if w is not None and w.inherits(PROCESSING_FORM):
        return "processing"
    name = dock.objectName()
    if name in FORM_DOCKS:
        return "form"
    if name in PANEL_DOCKS:
        return "panel"
    if w is not None and any(w.inherits(c) for c in HELPER_CONTENT):
        return "panel"
    return None


class _DockState:
    def __init__(self, dock, kind, css):
        self.dock = dock
        self.kind = kind
        self.css = css
        self.filter = None
        self.combo_watch = None
        self.combos = []
        self.combo_ids = set()
        self.fit = None


class DockStyler(QObject):
    def __init__(self, main_window):
        super().__init__()
        self._mw = main_window
        self._css = {}  # kind -> rules
        self._states = {}  # dock C++ address -> _DockState
        self._groups = {}  # group window address -> (window, filter)
        self._active = False
        self._busy = False
        self.fit_enabled = True

    # ---- lifecycle -------------------------------------------------------------
    def start(self, css_by_kind):
        self._css = dict(css_by_kind)
        self._active = True
        mw = self._mw
        for child in mw.children():
            if isinstance(child, QWidget) and child.metaObject().className() == GROUP_WINDOW:
                self.watch_group(child)
        for d in mw.findChildren(QDockWidget):
            self.consider(d)

    def stop(self):
        if not self._active:
            return
        self._active = False
        for key in list(self._states):
            self._unstyle(key)
        self._states.clear()
        for gw, f in self._groups.values():
            if alive(gw):
                gw.removeEventFilter(f)
            f.deleteLater()
        self._groups.clear()
        # safety net: no dock may keep Cartouche's block after switch-off
        try:
            for d in self._mw.findChildren(QDockWidget):
                if alive(d) and BEGIN in (d.styleSheet() or ""):
                    with _KeepLineEditLook(d):
                        d.setStyleSheet(strip_block(d.styleSheet()))
                    relayout(d)
        except RuntimeError:
            pass

    # ---- discovery ---------------------------------------------------------------
    def _is_main_dock(self, d) -> bool:
        """Matches the anchors of panels(): 'QgisApp > QDockWidget' and 'QgisApp >
        QDockWidgetGroupWindow > QDockWidget' (findChildren would also return docks
        of a main window parented inside QGIS's, e.g. a docked georeferencer's)."""
        parent = d.parentWidget()
        if parent is self._mw:
            return True
        return parent is not None and parent.metaObject().className() == GROUP_WINDOW and parent.parentWidget() is self._mw

    def watch_group(self, gw):
        """A floating tab group: docks QGIS creates in it are polished there, so the
        main window never hears of them."""
        if not self._active or not alive(gw):
            return
        key = _ptr(gw)
        if key in self._groups:
            return
        f = _GroupFilter(self, key)
        gw.installEventFilter(f)
        self._groups[key] = (gw, f)
        gw.destroyed.connect(f.gone)  # a real slot: the connection goes with f (review RT-2)
        for d in gw.findChildren(QDockWidget):
            self.consider(d)

    def consider(self, d):
        try:
            if not self._active or not alive(d) or not isinstance(d, QDockWidget):
                return
            key = _ptr(d)
            if key in self._states or not self._is_main_dock(d):
                return
            if strip_block(d.styleSheet() or "").strip():
                return  # the dock styles itself (another plugin): leave it alone
            kind = dock_kind(d)
            if kind is None and d.objectName() == "" and has_processing_form(d):
                kind = "processing"
            css = self._css.get(kind) if kind else None
            if not css:
                return
            self._style(d, key, kind, css)
        except RuntimeError:
            pass

    # ---- styling ---------------------------------------------------------------------
    def _style(self, d, key, kind, css):
        st = _DockState(d, kind, css)
        self._states[key] = st
        self._set_css(d, css)
        f = _DockFilter(self, d, key)
        d.installEventFilter(f)
        st.filter = f
        self._watch_combos(st)
        if kind == "form" and self.fit_enabled:
            st.fit = _DockFit(d)
            st.fit.schedule()

    def _set_css(self, d, css):
        base = strip_block(d.styleSheet() or "")
        self._busy = True
        try:
            with _KeepLineEditLook(d):
                d.setStyleSheet(f"{base}\n{BEGIN}\n{css}\n{END}" if base.strip() else f"{BEGIN}\n{css}\n{END}")
        finally:
            self._busy = False

    def _watch_combos(self, st):
        if st.combo_watch is None:
            st.combo_watch = _ComboWatch()
        if any(not alive(c) for c in st.combos):
            st.combos = [c for c in st.combos if alive(c)]
            st.combo_ids = {id(c) for c in st.combos}
            st.combo_watch.keep({_ptr(c) for c in st.combos})
        for c in st.dock.findChildren(QComboBox):
            if id(c) not in st.combo_ids:
                st.combo_watch.note(c)
                c.installEventFilter(st.combo_watch)
                st.combo_ids.add(id(c))
                st.combos.append(c)

    def on_shown(self, key):
        """The dock was shown or its pages may have changed: watch new combo boxes and
        let the fit levers look again."""
        try:
            st = self._states.get(key)
            if not self._active or st is None or not alive(st.dock):
                return
            self._watch_combos(st)
            if st.fit is not None:
                st.fit.schedule()
        except Exception:  # noqa: BLE001 - a timer slot must never raise
            pass

    def restyle_if_needed(self, key):
        """The dock's sheet changed: put Cartouche's block back if it went; step back if
        the dock now styles itself."""
        try:
            st = self._states.get(key)
            if self._busy or not self._active or st is None or not alive(st.dock):
                return
            sheet = st.dock.styleSheet() or ""
            if BEGIN in sheet:
                return
            if strip_block(sheet).strip():
                self._unstyle(key, keep_sheet=True)
                return
            self._set_css(st.dock, st.css)
        except Exception:  # noqa: BLE001
            pass

    def forget(self, key):
        st = self._states.pop(key, None)
        if st is not None and st.fit is not None:
            st.fit.drop()

    def _unstyle(self, key, keep_sheet=False):
        st = self._states.pop(key, None)
        if st is None:
            return
        d = st.dock
        try:
            if st.fit is not None:
                st.fit.undo()
            if not alive(d):
                return
            if st.filter is not None:
                d.removeEventFilter(st.filter)
                st.filter.deleteLater()
            for c in st.combos:
                if alive(c) and st.combo_watch is not None:
                    c.removeEventFilter(st.combo_watch)
            st.combos, st.combo_ids = [], set()
            if st.combo_watch is not None:
                st.combo_watch.deleteLater()
                st.combo_watch = None
            if not keep_sheet:
                sheet = d.styleSheet() or ""
                if BEGIN in sheet:
                    self._busy = True
                    try:
                        with _KeepLineEditLook(d):
                            d.setStyleSheet(strip_block(sheet))
                    finally:
                        self._busy = False
            relayout(d)
        except RuntimeError:
            pass


class _GroupFilter(QObject):
    def __init__(self, styler, key):
        super().__init__()
        self._styler = styler
        self._key = key

    @pyqtSlot()
    def gone(self):
        self._styler._groups.pop(self._key, None)

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        try:
            if event.type() == QEvent.Type.ChildPolished:
                child = event.child()
                if isinstance(child, QDockWidget):
                    self._styler.consider(child)
        except Exception:  # noqa: BLE001 - an event filter must never raise
            pass
        return False


class _DockFilter(QObject):
    """Event filter on ONE styled dock (never application-wide)."""

    def __init__(self, styler, d, key):
        super().__init__()
        self._styler = styler
        self._key = key
        d.destroyed.connect(self._gone)

    @pyqtSlot()
    def _gone(self):
        self._styler.forget(self._key)

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        try:
            t = event.type()
            if t == QEvent.Type.StyleChange:
                QTimer.singleShot(0, lambda k=self._key: self._styler.restyle_if_needed(k))
            elif t == QEvent.Type.Show:
                QTimer.singleShot(0, lambda k=self._key: self._styler.on_shown(k))
        except Exception:  # noqa: BLE001 - an event filter must never raise
            pass
        return False


# ---------- fitting narrow docks ----------------------------------------------------------
_IGNORED = QSizePolicy.Policy.Ignored
_ROW_HYSTERESIS = 12  # px: a stacked row goes back to a row only with this much to spare


def _in_view(w) -> bool:
    p = w.parentWidget()
    while p is not None:
        if isinstance(p, QAbstractItemView):
            return True
        p = p.parentWidget()
    return False


def _nudge(w):
    """A change inside a hidden page does not reach the layouts above it
    (QWidgetPrivate::updateGeometry_helper skips hidden widgets), and a panel stack that
    sizes itself to its panel (QgsPanelWidgetStack with applySizeConstraintsToStack, the
    Temporal Controller) is never asked again: tell every shown ancestor up to the dock
    (review NF-2)."""
    p = w
    while p is not None and p.isHidden():
        p = p.parentWidget()
    while p is not None:
        p.updateGeometry()
        if isinstance(p, QDockWidget):
            break
        p = p.parentWidget()


def _flush_layouts():
    """Let pending layout requests run now (they chain through nested widgets)."""
    for _ in range(4):
        QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)


def _is_button_row(lay) -> bool:
    if not isinstance(lay, QBoxLayout) or lay.direction() not in (QBoxLayout.Direction.LeftToRight, QBoxLayout.Direction.RightToLeft):
        return False
    buttons = 0
    text_buttons = 0
    for i in range(lay.count()):
        item = lay.itemAt(i)
        w = item.widget()
        if w is not None:
            if not isinstance(w, QAbstractButton):
                return False
            buttons += 1
            if isinstance(w, QPushButton) and w.text().strip():
                text_buttons += 1
        elif item.layout() is not None:
            return False
    return buttons >= 3 and text_buttons >= 2


class _DockFit(QObject):
    """The narrow-dock levers for one dock (see the module docstring)."""

    def __init__(self, dock):
        super().__init__()
        self._dock = dock
        self._pages = {}  # page address -> (page, QGIS's QSizePolicy)
        self._stacks = {}  # stack address -> (stack, slot)
        self._combos = {}  # combo address -> (combo, minimum width set)
        self._rows = {}  # layout address -> [layout, direction, spacers, stacked]
        self._order = []  # stacked rows, most recent last
        self._areas = {}  # viewport address -> (scroll area, viewport)
        self._failed = {}  # viewport address -> width at which a row did not fit back
        self._seen = {}  # address -> object already looked at (combos, layouts): skipped by later scans
        self._pending = False
        self._fit_pending = False
        self._fitting = False
        self._dead = False

    # ---- scheduling -----------------------------------------------------------------
    def schedule(self):
        if not self._pending and not self._dead:
            self._pending = True
            QTimer.singleShot(0, self._run)

    def _run(self):
        self._pending = False
        try:
            if self._dead or not alive(self._dock):
                return
            self._scan()
            self._fit_all()
        except Exception:  # noqa: BLE001 - a timer slot must never raise
            pass

    def schedule_fit(self):
        """A resize: only the button rows need a look (a full scan costs ~40 ms on a big
        Layer Styling page, too much per drag step; review NF-3)."""
        if not self._fit_pending and not self._pending and not self._dead:
            self._fit_pending = True
            QTimer.singleShot(0, self._run_fit)

    def _run_fit(self):
        self._fit_pending = False
        try:
            if not self._dead and alive(self._dock):
                self._fit_all()
        except Exception:  # noqa: BLE001 - a timer slot must never raise
            pass

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        try:
            t = event.type()
            if t in (QEvent.Type.ChildAdded, QEvent.Type.ChildRemoved):
                self.schedule()  # a page came or went (a new renderer, another layer)
            elif t == QEvent.Type.Resize and not self._fitting:
                self.schedule_fit()  # a viewport: the dock was resized
        except Exception:  # noqa: BLE001 - an event filter must never raise
            pass
        return False

    # ---- scanning ---------------------------------------------------------------------------
    def _scan(self):
        root = self._dock.widget()
        if root is None:
            return
        self._prune()
        for st in root.findChildren(QStackedWidget):
            key = _ptr(st)
            if key in self._stacks or st.inherits("QgsStackedWidget") or st.layout() is None:
                continue  # QgsStackedWidget sizes itself (its own size mode)
            slot = lambda _i, s=st: self._current_changed(s)  # noqa: E731
            # the layout's signal: QGIS switches some stacks with their signals blocked
            # (whileBlocking), and the layout still reports it (review NF-4)
            st.layout().currentChanged.connect(slot)
            st.installEventFilter(self)
            self._stacks[key] = (st, slot)
            self._sync(st)
        for c in root.findChildren(QComboBox):
            key = _ptr(c)
            if key in self._combos or key in self._seen:
                continue
            self._seen[key] = c
            if c.minimumWidth() > 0 or _in_view(c):
                continue
            fm = c.fontMetrics()
            px = fm.averageCharWidth() * 8 + 30  # about eight characters plus the arrow
            if c.minimumSizeHint().width() > px + 8:
                c.setMinimumWidth(px)
                self._combos[key] = (c, px)
                _nudge(c)
        for sa in root.findChildren(QScrollArea):
            vp = sa.viewport()
            key = _ptr(vp)
            if key not in self._areas and sa.widgetResizable() and not _in_view(sa):
                vp.installEventFilter(self)
                self._areas[key] = (sa, vp)
        for lay in root.findChildren(QBoxLayout):
            key = _ptr(lay)
            if key in self._rows or key in self._seen:
                continue
            self._seen[key] = lay
            if _is_button_row(lay):
                self._rows[key] = [lay, lay.direction(), [], False]

    def _prune(self):
        self._pages = {k: v for k, v in self._pages.items() if alive(v[0])}
        self._stacks = {k: v for k, v in self._stacks.items() if alive(v[0])}
        self._combos = {k: v for k, v in self._combos.items() if alive(v[0])}
        self._areas = {k: v for k, v in self._areas.items() if alive(v[0]) and alive(v[1])}
        self._rows = {k: v for k, v in self._rows.items() if alive(v[0])}
        self._order = [k for k in self._order if k in self._rows]
        self._seen = {k: o for k, o in self._seen.items() if alive(o)}  # an address may be reused

    # ---- current page only -----------------------------------------------------------------
    def _current_changed(self, st):
        try:
            if not self._dead and alive(st):
                self._sync(st)
                self.schedule()
        except Exception:  # noqa: BLE001 - a signal slot must never raise
            pass

    def _sync(self, st):
        cur = st.currentWidget()
        for i in range(st.count()):
            page = st.widget(i)
            if page is None:
                continue
            if page is cur:
                self._restore_page(page)
            else:
                self._ignore_page(page)
        _nudge(st)

    def _ignore_page(self, page):
        key = _ptr(page)
        pol = page.sizePolicy()
        if key not in self._pages:
            if pol.horizontalPolicy() == _IGNORED and pol.verticalPolicy() == _IGNORED:
                return  # QGIS's own: not Cartouche's to change or put back
            self._pages[key] = (page, QSizePolicy(pol))
        ignored = QSizePolicy(pol)
        ignored.setHorizontalPolicy(_IGNORED)
        ignored.setVerticalPolicy(_IGNORED)
        if pol != ignored:
            page.setSizePolicy(ignored)

    def _restore_page(self, page):
        saved = self._pages.pop(_ptr(page), None)
        if saved is None:
            return
        pol = page.sizePolicy()
        if pol.horizontalPolicy() == _IGNORED and pol.verticalPolicy() == _IGNORED:
            page.setSizePolicy(saved[1])

    # ---- button rows that stack when the dock is narrow ------------------------------------
    def _fit_all(self):
        if not self._rows:
            return
        self._fitting = True
        try:
            for sa, vp in list(self._areas.values()):
                if alive(sa) and sa.isVisible() and sa.widget() is not None:
                    self._fit(sa, vp)
        finally:
            self._fitting = False

    def _rows_in(self, content):
        out = []
        for key, row in self._rows.items():
            pw = row[0].parentWidget()
            if pw is not None and alive(pw) and (pw is content or content.isAncestorOf(pw)) and pw.isVisible():
                out.append(key)
        return out

    def _deficit(self, sa, vp):
        _flush_layouts()
        return sa.widget().minimumSizeHint().width() - vp.width()

    def _fit(self, sa, vp):
        rows = self._rows_in(sa.widget())
        if not rows:
            return
        vkey = _ptr(vp)
        deficit = self._deficit(sa, vp)
        if deficit > 0:
            candidates = [k for k in rows if not self._rows[k][3]]
            candidates.sort(key=lambda k: self._rows[k][0].minimumSize().width(), reverse=True)
            for k in candidates:
                self._stack_row(k)
                deficit = self._deficit(sa, vp)
                if deficit <= 0:
                    break
            self._failed[vkey] = vp.width()
            return
        if deficit > -_ROW_HYSTERESIS:
            return
        stacked = [k for k in self._order if k in rows]
        if not stacked or vp.width() <= self._failed.get(vkey, -1) + _ROW_HYSTERESIS:
            return
        k = stacked[-1]
        self._unstack_row(k)
        if self._deficit(sa, vp) > 0:
            self._stack_row(k)  # it does not fit yet: try again when wider still
            self._failed[vkey] = vp.width()
        else:
            self._failed.pop(vkey, None)

    def _stack_row(self, key):
        row = self._rows[key]
        lay = row[0]
        if row[3] or lay.direction() != row[1]:
            return
        spacers = []
        for i in range(lay.count()):
            sp = lay.itemAt(i).spacerItem()
            if sp is not None:
                hint = sp.sizeHint()
                pol = sp.sizePolicy()
                spacers.append((sp, hint.width(), hint.height(), pol.horizontalPolicy(), pol.verticalPolicy()))
                sp.changeSize(0, 0, pol.horizontalPolicy(), QSizePolicy.Policy.Fixed)
        lay.setDirection(QBoxLayout.Direction.TopToBottom)
        row[2], row[3] = spacers, True
        self._order.append(key)
        _nudge(lay.parentWidget())

    def _unstack_row(self, key):
        row = self._rows.get(key)
        if row is None or not row[3]:
            return
        lay = row[0]
        if alive(lay) and lay.direction() == QBoxLayout.Direction.TopToBottom:
            lay.setDirection(row[1])
            for sp, w, h, hp, vpol in row[2]:
                hint = sp.sizeHint()
                if hint.width() == 0 and hint.height() == 0:
                    sp.changeSize(w, h, hp, vpol)
            lay.invalidate()
            _nudge(lay.parentWidget())
        row[2], row[3] = [], False
        if key in self._order:
            self._order.remove(key)

    # ---- undo ---------------------------------------------------------------------------
    def drop(self):
        """The dock is gone: nothing to put back."""
        self._dead = True

    def undo(self):
        self._dead = True
        for key in list(self._order):
            try:
                self._unstack_row(key)
            except RuntimeError:
                pass
        for st, slot in self._stacks.values():
            try:
                if alive(st):
                    if st.layout() is not None:
                        st.layout().currentChanged.disconnect(slot)
                    st.removeEventFilter(self)
            except (TypeError, RuntimeError):
                pass
        for sa, vp in self._areas.values():
            try:
                if alive(vp):
                    vp.removeEventFilter(self)
            except RuntimeError:
                pass
        for page, _pol in list(self._pages.values()):
            try:
                if alive(page):
                    self._restore_page(page)
                    _nudge(page)
            except RuntimeError:
                pass
        for c, px in self._combos.values():
            try:
                if alive(c) and c.minimumWidth() == px:
                    c.setMinimumWidth(0)
                    _nudge(c)
            except RuntimeError:
                pass
        self._pages, self._stacks, self._combos, self._areas, self._rows, self._order, self._seen = {}, {}, {}, {}, {}, [], {}
        self.deleteLater()
