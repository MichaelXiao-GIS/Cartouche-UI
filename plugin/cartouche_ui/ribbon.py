"""The Cartouche ribbon: title row, tab row and ribbon pages.

Every button is a QToolButton bound with setDefaultAction() to an existing QGIS
QAction (or opens an existing QGIS QMenu), so enabled/checked/visible state,
tooltips and shortcuts stay in sync with QGIS automatically and clicking a
ribbon button is exactly the same as clicking the original toolbar button.
"""

import re

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QEvent, QObject, QSize, Qt, QTimer, pyqtSignal, pyqtSlot
from qgis.PyQt.QtGui import QAction, QIcon
from qgis.PyQt.QtWidgets import (
    QApplication,
    QMainWindow,
    QButtonGroup,
    QDockWidget,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from . import customization, diag, macos, os_support, ribbon_spec
from .tokens import METRICS, current_metrics

_AMP = re.compile(r"&(?!&)")

# px below a ribbon page for its slim horizontal scroll bar (qss: 6 px), so that in a
# narrow window the bar never covers the group captions
SCROLL_BAND = 7


def clean_label(text: str) -> str:
    """'Open &Attribute Table…' -> 'Open Attribute Table'."""
    text = _AMP.sub("", text or "").replace("&&", "&")
    return text.replace("…", "").replace("...", "").strip()


def wrap_two_lines(text: str) -> str:
    """Split a label over two lines at the space closest to the middle."""
    if len(text) <= 9 or " " not in text:
        return text
    mid = len(text) / 2
    best = min((i for i, ch in enumerate(text) if ch == " "), key=lambda i: abs(i - mid))
    return text[:best] + "\n" + text[best + 1 :]


def alive(obj) -> bool:
    return obj is not None and not sip.isdeleted(obj)


class Resolver:
    """Finds existing QGIS UI objects by name. Missing objects resolve to None."""

    def __init__(self, iface, hidden=frozenset()):
        self.iface = iface
        self.win = iface.mainWindow()
        self.hidden = hidden  # names hidden by QGIS Interface Customization

    def action(self, name: str):
        if name in self.hidden:
            return None
        act = self.win.findChild(QAction, name)
        if act is None:
            # a few QGIS menus are addressed through their menuAction()
            menu = self.win.findChild(QMenu, name)
            act = menu.menuAction() if menu is not None else None
        return act

    def dock(self, name: str):
        if name in self.hidden:
            return None
        dock = self.win.findChild(QDockWidget, name)
        return dock.toggleViewAction() if dock is not None else None

    def menu(self, ref: str):
        if ref.startswith("iface:"):
            getter = getattr(self.iface, ref[len("iface:") :], None)
            try:
                return getter() if callable(getter) else None
            except Exception:  # noqa: BLE001 - accessor missing in this QGIS build
                return None
        if ref in self.hidden:
            return None
        menu = self.win.findChild(QMenu, ref)
        if menu is not None:
            return menu
        act = self.win.findChild(QAction, ref)
        return act.menu() if act is not None else None

    def toolbar(self, name: str):
        return self.win.findChild(QToolBar, name)

    def toolbutton(self, name: str):
        """The QToolButton QGIS put in one of its toolbars under QWidgetAction 'name'."""
        if name in self.hidden:
            return None
        wa = self.win.findChild(QWidgetAction, name)
        if wa is None:
            return None
        for tb in self.win.findChildren(QToolBar):
            w = tb.widgetForAction(wa)
            if isinstance(w, QToolButton):
                return w
        w = wa.defaultWidget()
        return w if isinstance(w, QToolButton) else None


LARGE_MIN_WIDTH = 48


def _floor_hint(button: QToolButton, hint: QSize) -> QSize:
    if button.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonTextUnderIcon:
        return QSize(max(hint.width(), LARGE_MIN_WIDTH), hint.height())
    return hint


class _SourceFollower:
    """For ribbon buttons that stand in for one of QGIS's own split tool buttons
    (Select, Measure, Vertex Tool, digitizing technique, ...).

    QGIS keeps choosing that button's default action (from saved settings, and
    when tools or digitizing techniques change), so the ribbon button mirrors
    QGIS's button instead of keeping its own idea. A choice made in the ribbon is
    reported to QGIS's button exactly as a click on the stock toolbar would be,
    so QGIS remembers it the same way.
    """

    _source = None

    def _bind_source(self, src, actions):
        self._source = src
        for a in actions:
            if alive(a) and not a.isSeparator():
                a.changed.connect(self._source_changed)

    def _source_changed(self):
        if alive(self):
            QTimer.singleShot(0, self._sync_from_source)

    def _sync_from_source(self):
        src = self._source
        if not alive(self) or src is None or not alive(src):
            return
        act = src.defaultAction()
        if alive(act) and act is not self.defaultAction() and not act.property("no_default_action"):
            self.setDefaultAction(act)
            self._decorate()

    def _report_choice(self, action):
        src = self._source
        if src is not None and alive(src) and alive(action) and not action.property("no_default_action"):
            src.triggered.emit(action)  # QgisApp::toolButtonActionTriggered: saves + sets default


class RibbonButton(_SourceFollower, QToolButton):
    """A ribbon button bound to a QGIS QAction, optionally with a Cartouche icon."""

    def sizeHint(self):  # noqa: N802 - Qt override
        return _floor_hint(self, super().sizeHint())

    def minimumSizeHint(self):  # noqa: N802 - Qt override
        return self.sizeHint()

    def __init__(self, action: QAction, size: str, icon: QIcon = None, label: str = None, parent=None, menu: QMenu = None, follow: bool = False, icons: dict = None):
        super().__init__(parent)
        self._size = size
        self._icon = icon if icon is not None and not icon.isNull() else None
        self._icons = icons or {}  # objectName -> Cartouche icon, used when following a menu
        self._label = label
        self._follow = follow
        self.setObjectName("CartoucheLargeButton" if size == "large" else "CartoucheSmallButton")
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if size == "large":
            self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            self.setIconSize(QSize(METRICS.large_icon, METRICS.large_icon))
            self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        else:
            self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            self.setIconSize(QSize(METRICS.small_icon, METRICS.small_icon))
            self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        self.setDefaultAction(action)
        if not action.isVisible():
            self.hide()  # like a QToolBar, never show a hidden QGIS action
        if menu is not None:
            # a menu that belongs to QGIS (e.g. the attribute-table or vertex-tool
            # drop-downs): shared, never copied, so QGIS keeps it up to date
            self.setMenu(menu)
            self.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
            if follow:
                self.triggered.connect(self._follow_menu)
        elif action.menu() is not None:
            # e.g. "Current Edits": the action carries its own menu
            self.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self._decorate()

    def follow_source(self, src):
        """Mirror QGIS's own split button src (see _SourceFollower)."""
        menu = src.menu()
        self._bind_source(src, list(src.actions()) + (list(menu.actions()) if menu is not None else []))

    def _follow_menu(self, action):
        menu = self.menu()
        if not (alive(action) and alive(menu) and action in menu.actions()):
            return
        if action.property("no_default_action"):
            return
        self._report_choice(action)
        if action is not self.defaultAction():
            self.setDefaultAction(action)
            self._decorate()

    def actionEvent(self, event):  # noqa: N802 - Qt override
        super().actionEvent(event)
        if event.type() == QEvent.Type.ActionChanged:
            act = self.defaultAction()
            if alive(act) and event.action() is act:
                self.setVisible(act.isVisible())
            self._decorate()

    def _decorate(self):
        act = self.defaultAction()
        if not alive(act):
            return
        icon = self._icons.get(act.objectName()) if self._follow else None
        if icon is not None and not icon.isNull():
            self.setIcon(icon)
        elif self._icon is not None:
            self.setIcon(self._icon)
        text = self._label or clean_label(act.iconText() or act.text())
        self.setText(wrap_two_lines(text) if self._size == "large" else text)


class MenuButton(QToolButton):
    """A large/small ribbon button that opens an existing QGIS QMenu."""

    def sizeHint(self):  # noqa: N802 - Qt override
        return _floor_hint(self, super().sizeHint())

    def minimumSizeHint(self):  # noqa: N802 - Qt override
        return self.sizeHint()

    def __init__(self, menu: QMenu, label: str, icon: QIcon, size: str, parent=None, lazy: bool = False):
        super().__init__(parent)
        self._menu = menu
        self._lazy = lazy  # QGIS fills this menu only when it opens (aboutToShow)
        menu.installEventFilter(self)  # follow actions QGIS or plugins add later
        self.setObjectName("CartoucheLargeButton" if size == "large" else "CartoucheSmallButton")
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setMenu(menu)
        if icon is None or icon.isNull():
            icon = menu.icon()
        self.setIcon(icon)
        if size == "large":
            self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            self.setIconSize(QSize(METRICS.large_icon, METRICS.large_icon))
            self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
            self.setText(wrap_two_lines(label))
        else:
            self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            self.setIconSize(QSize(METRICS.small_icon, METRICS.small_icon))
            self.setText(label)
        self.setToolTip(label)

    def refresh(self):
        if not alive(self._menu):
            self.setEnabled(False)
            return
        if self._lazy:
            self.setEnabled(True)
            return
        self.setEnabled(any(a.isVisible() and not a.isSeparator() for a in self._menu.actions()))

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        if obj is self._menu and event.type() in (QEvent.Type.ActionAdded, QEvent.Type.ActionRemoved, QEvent.Type.ActionChanged):
            QTimer.singleShot(0, self._refresh_if_alive)
        return False

    def _refresh_if_alive(self):
        if alive(self):
            self.refresh()


class ToolsButton(_SourceFollower, QToolButton):
    """Split button for a family of map tools: runs the last used one."""

    def sizeHint(self):  # noqa: N802 - Qt override
        return _floor_hint(self, super().sizeHint())

    def minimumSizeHint(self):  # noqa: N802 - Qt override
        return self.sizeHint()

    def __init__(self, actions, label: str, icons, size: str, parent=None, source=None):
        super().__init__(parent)
        self._icons = icons  # objectName -> QIcon (may be null)
        self._label = label
        self._size = size
        self.setObjectName("CartoucheLargeButton" if size == "large" else "CartoucheSmallButton")
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        menu = QMenu(self)
        for act in actions:
            menu.addAction(act)
        self.setMenu(menu)
        if size == "large":
            self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            self.setIconSize(QSize(METRICS.large_icon, METRICS.large_icon))
            self.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        else:
            self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            self.setIconSize(QSize(METRICS.small_icon, METRICS.small_icon))
        self.triggered.connect(self._remember)
        first = actions[0]
        if source is not None:
            # start from QGIS's own choice (UI/selectTool, UI/defaultVertexTool, ...)
            current = source.defaultAction()
            if alive(current) and current in actions and not current.property("no_default_action"):
                first = current
        self.setDefaultAction(first)
        if source is not None:
            self._bind_source(source, actions)
        self._decorate()

    def _remember(self, action):
        if not alive(action) or action.property("no_default_action"):
            return  # e.g. "Show Vertex Editor": runs, but never becomes the button's tool
        self._report_choice(action)
        if action is not self.defaultAction():
            self.setDefaultAction(action)
            self._decorate()

    def actionEvent(self, event):  # noqa: N802 - Qt override
        super().actionEvent(event)
        if event.type() == QEvent.Type.ActionChanged:
            self._decorate()

    def _decorate(self):
        act = self.defaultAction()
        if not alive(act):
            return
        icon = self._icons.get(act)
        if icon is None:  # keyed by objectName (main window) or by the action itself (designer)
            icon = self._icons.get(act.objectName())
        if icon is not None and not icon.isNull():
            self.setIcon(icon)
        self.setText(wrap_two_lines(self._label) if self._size == "large" else self._label)


class RibbonGroup(QWidget):
    """A captioned group: large buttons side by side, small ones in columns of three."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("CartoucheGroup")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(4, 4, 4, 1)
        outer.setSpacing(0)
        self._body = QHBoxLayout()
        self._body.setContentsMargins(0, 0, 0, 0)
        self._body.setSpacing(2)
        outer.addLayout(self._body, 1)
        self.caption = QLabel(title)
        self.caption.setObjectName("CartoucheGroupCaption")
        self.caption.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom)
        # a padded label would add half an "x" of indent under the text (and again to its
        # height), which made every page 4 px taller than the ribbon
        self.caption.setIndent(0)
        outer.addWidget(self.caption)
        self._column = None
        self._column_count = 0
        self.buttons = []
        self._sizes = []
        self.compact = False

    def add(self, button: QWidget, size: str):
        self.buttons.append(button)
        self._sizes.append(size)
        if size == "small" and isinstance(button, QToolButton) and not button.toolTip():
            button.setToolTip(button.text())
        if self.compact and size == "small" and isinstance(button, QToolButton):
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        if size == "large":
            self._column = None
            self._body.addWidget(button)
            return
        if self._column is None or self._column_count == 3:
            col = QWidget(self)
            self._column = QVBoxLayout(col)
            self._column.setContentsMargins(0, 0, 0, 0)
            self._column.setSpacing(0)
            self._column.addStretch(0)
            self._column_count = 0
            self._body.addWidget(col)
        self._column.insertWidget(self._column_count, button)
        self._column_count += 1

    def can_compact(self) -> bool:
        return "small" in self._sizes

    def set_compact(self, compact: bool):
        """Compact mode shows small buttons as icons only, like a narrow Office ribbon."""
        if compact == self.compact:
            return
        self.compact = compact
        style = Qt.ToolButtonStyle.ToolButtonIconOnly if compact else Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        for b, size in zip(self.buttons, self._sizes):
            if size == "small" and alive(b) and isinstance(b, QToolButton):
                b.setToolButtonStyle(style)
        self.refresh_geometry()

    def refresh_geometry(self):
        """Drop cached size hints now (Qt would only do it on the next event loop pass)."""
        for i in range(self._body.count()):
            w = self._body.itemAt(i).widget()
            if w is not None and w.layout() is not None:
                w.layout().invalidate()
                w.updateGeometry()
        self._body.invalidate()
        self.layout().invalidate()
        self.updateGeometry()

    def has_visible_buttons(self) -> bool:
        return any(not b.isHidden() for b in self.buttons)


class MirrorGroup(RibbonGroup):
    """Live copy of a toolbar's plain actions (used for plugin toolbars)."""

    def __init__(self, toolbar: QToolBar, title: str, parent=None, exclude=None, keep=None):
        super().__init__(title, parent)
        self._toolbar = toolbar
        self._exclude = exclude or set()
        self._keep = keep  # callback: keep these actions' shortcuts alive
        self._filter = _ActionWatcher(self.rebuild)
        toolbar.installEventFilter(self._filter)
        # a plugin that unloads may delete its toolbar: drop the copies then
        toolbar.destroyed.connect(self._filter.trigger)
        self.rebuild()

    def source_gone(self) -> bool:
        """The toolbar was deleted, or taken out of the window with removeToolBar()."""
        tb = self._toolbar
        if not alive(tb):
            return True
        win = tb.parentWidget()
        return not isinstance(win, QMainWindow) or win.toolBarArea(tb) == Qt.ToolBarArea.NoToolBarArea

    def set_exclude(self, exclude):
        self._exclude = set(exclude or ())
        self.rebuild()

    def mirrorable(self) -> bool:
        if not alive(self._toolbar):
            return False
        acts = [a for a in self._toolbar.actions() if not a.isSeparator() and a not in self._exclude]
        return bool(acts) and not any(isinstance(a, QWidgetAction) for a in acts)

    def rebuild(self):
        if not alive(self):
            return  # a queued rebuild after Cartouche was torn down
        for b in self.buttons:
            b.setParent(None)
            b.deleteLater()
        self.buttons = []
        self._sizes = []
        self._column = None
        while self._body.count():
            item = self._body.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        if self.source_gone():
            self.hide()
            return
        acts = []
        for act in self._toolbar.actions():
            if act.isSeparator() or isinstance(act, QWidgetAction) or act in self._exclude:
                continue
            self.add(RibbonButton(act, "small", parent=self), "small")
            acts.append(act)
        if self._keep is not None and acts:
            self._keep(acts)
        self.setVisible(self.has_visible_buttons())

    def detach(self):
        if alive(self._toolbar):
            self._toolbar.removeEventFilter(self._filter)


class _ActionWatcher(QObject):
    def __init__(self, callback):
        super().__init__()
        self._callback = callback
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(0)
        self._timer.timeout.connect(callback)

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        if event.type() in (QEvent.Type.ActionAdded, QEvent.Type.ActionRemoved):
            self._timer.start()  # coalesce bursts of add/remove
        return False

    def trigger(self, *_):
        if alive(self._timer):
            self._timer.start()


def _discard(widget):
    if alive(widget):
        widget.hide()
        widget.setParent(None)
        widget.deleteLater()


def _vline(parent):
    line = QFrame(parent)
    line.setObjectName("CartoucheGroupSeparator")
    line.setFrameShape(QFrame.Shape.VLine)
    line.setFixedWidth(1)
    return line


class RibbonPage(QScrollArea):
    """One tab's groups. In a window too narrow for them the page scrolls sideways; it
    never scrolls up or down (see _hold_height)."""

    fitted = pyqtSignal()

    def __init__(self, tab_id: str, parent=None):
        # before super().__init__/setWidget: QScrollArea calls eventFilter from there
        self.groups = []
        self._seps = []
        self._fitting = False
        self.content_h = 0  # the height the content keeps (the chrome sets it); 0: the page's
        self.need_h = 0  # the height the content asked for when last shown
        self.tight_w = 0  # the width it needs with every group compact
        self._overflowed = False  # the page was too narrow even for that, when last fitted
        super().__init__(parent)
        self.tab_id = tab_id
        self.setObjectName("CartouchePage")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("CartouchePageInner")
        self._layout = QHBoxLayout(inner)
        self._layout.setContentsMargins(6, 0, 6, 0)
        self._layout.setSpacing(4)
        self._layout.addStretch(1)
        self.setWidget(inner)
        self.horizontalScrollBar().rangeChanged.connect(self._range_changed)

    def add_group(self, group: RibbonGroup):
        sep = _vline(self.widget())
        self._layout.insertWidget(self._layout.count() - 1, sep)
        self._layout.insertWidget(self._layout.count() - 1, group)
        self.groups.append(group)
        self._seps.append(sep)
        group.installEventFilter(self)  # groups show/hide themselves (mirrors)
        self._sync_separators()

    def _sync_separators(self):
        """One divider between consecutive visible groups, none at the edges."""
        seen = False
        for sep, g in zip(self._seps, self.groups):
            shown = alive(g) and not g.isHidden()
            if alive(sep):
                sep.setVisible(shown and seen)
            seen = seen or shown

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        if event.type() in (QEvent.Type.ShowToParent, QEvent.Type.HideToParent) and obj in getattr(self, "groups", ()):
            QTimer.singleShot(0, self._resync)
        # QScrollArea filters its content widget too (scroll bars on resize)
        return super().eventFilter(obj, event)

    def _resync(self):
        if alive(self):
            self._sync_separators()
            self.fit()

    def refresh(self):
        for g in self.groups:
            if isinstance(g, MirrorGroup) and g.source_gone():
                g.rebuild()
            for b in g.buttons:
                if isinstance(b, MenuButton):
                    b.refresh()
            g.setVisible(g.has_visible_buttons())
        self.fit()

    def fit(self):
        """Compact groups from the right until the page fits; scroll beyond that."""
        inner = self.widget()
        if inner is None or self._fitting:
            return
        self._fitting = True
        try:
            avail = self.viewport().width()
            if avail <= 0:
                return
            groups = [g for g in self.groups if alive(g)]
            def needed():
                inner.layout().invalidate()
                return inner.layout().sizeHint().width()

            for g in groups:
                g.set_compact(g.can_compact())
            self.tight_w = needed()
            self._overflowed = self.tight_w > avail
            if not self._overflowed:
                for g in groups:
                    g.set_compact(False)
                for g in reversed(groups):
                    if needed() <= avail:
                        break
                    if not g.isHidden() and g.can_compact():
                        g.set_compact(True)
        finally:
            self._fitting = False
        self.fitted.emit()

    @pyqtSlot(int, int)
    def _range_changed(self, _low, high):
        """The scroll bar came or went without a new width: buttons were added, removed,
        shown or hidden (a plugin's toolbar, say). Fit the page to what it holds now."""
        if (high > 0) != self._overflowed and not self._fitting and self.isVisible():
            QTimer.singleShot(0, self._resync)

    def set_content_height(self, height: int):
        if height != self.content_h:
            self.content_h = height
            self._hold_height()

    def _hold_height(self):
        """Hold the content to the page's height, so there is nothing to scroll to above
        or below it. (Qt gives the content at least the height it asks for, and turning
        the vertical bar off only hides the bar: a trackpad still moved the ribbon.)"""
        inner, h = self.widget(), self.viewport().height()
        if self.content_h:
            h = min(h, self.content_h)
        if inner is not None and h > 0:
            inner.setMaximumHeight(h)

    def resizeEvent(self, event):  # noqa: N802 - Qt override
        # before Qt sizes the content and its scroll range: otherwise the scroll bar
        # would show for a moment whenever a group is about to turn compact
        self._hold_height()
        if event.oldSize().width() != event.size().width():
            self.fit()
        super().resizeEvent(event)

    def showEvent(self, event):  # noqa: N802 - Qt override
        super().showEvent(event)
        self.fit()

    def wheelEvent(self, event):  # noqa: N802 - Qt override
        """A page only ever scrolls sideways, and a mouse wheel turns vertically (Qt
        would hand that to the hidden vertical bar): move the horizontal bar with it.
        Trackpads, which send horizontal deltas themselves, are left to Qt. Windows only
        for now (where mouse wheels are the rule)."""
        d = event.angleDelta()
        bar = self.horizontalScrollBar()
        if os_support.is_windows() and d.x() == 0 and d.y() != 0 and bar.maximum() > 0:
            bar.setValue(bar.value() - d.y() // 2)
            event.accept()
            return
        super().wheelEvent(event)


class TitleRow(QWidget):
    """The unified title row: window-button inset, app mark, quick access, search."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("CartoucheTitleRow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 10, 0)
        self._layout.setSpacing(2)
        self.inset = QWidget(self)
        self.inset.setFixedWidth(METRICS.traffic_light_inset)
        self._layout.addWidget(self.inset)
        self._layout.addSpacing(10)
        self.quick = QHBoxLayout()
        self.quick.setSpacing(0)
        self._layout.addLayout(self.quick)
        self._layout.addStretch(1)
        self.search_slot = QHBoxLayout()
        self.search_slot.setSpacing(0)
        self._layout.addLayout(self.search_slot)
        # the window title, centred on the window like AppKit's own; drawn only
        # when Cartouche has hidden AppKit's title text (macos.set_title_hidden)
        self.title = QLabel(self)
        self.title.setObjectName("CartoucheWindowTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.title.hide()
        self._title_text = ""
        self._title_on = False
        self._press_pos = None
        # the row stands in for the title bar (drag, double-click) only on macOS; on
        # Windows it sits in the tab row under the native title bar (Chrome)
        self.drag_enabled = os_support.is_mac()
        self.embedded = False

    def set_height(self, height: int):
        self.setFixedHeight(height)
        self._place_title()

    def show_title(self, on: bool):
        self._title_on = on
        self._place_title()

    def set_title(self, text: str):
        self._title_text = text or ""
        self.title.setToolTip(self._title_text)
        self._place_title()

    def _place_title(self):
        if not self._title_on or not self._title_text:
            self.title.hide()
            return
        # free band between the quick-access buttons and the search field
        left = self.quick.geometry().right() if self.quick.count() else self.inset.geometry().right()
        right = self.search_slot.geometry().left() if self.search_slot.count() else self.width()
        cx = self.width() // 2
        half = min(cx - left, right - cx) - 16
        if half < 40:
            self.title.hide()
            return
        fm = self.title.fontMetrics()
        text = fm.elidedText(self._title_text, Qt.TextElideMode.ElideMiddle, 2 * half)
        self.title.setText(text)
        self.title.setGeometry(cx - half, 0, 2 * half, self.height())
        self.title.show()

    def resizeEvent(self, event):  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._place_title()
        if self.embedded:
            self._fit_quick()

    def embed(self, height: int):
        """Windows: the row becomes the right part of the tab row (no inset, no title).
        It never makes the window wider: it takes the room the tabs leave, and its
        quick-access buttons give way when that room is too small; the actions keep
        their shortcuts on the row (keep_shortcuts), which stays shown."""
        self.embedded = True
        self.drag_enabled = False
        self.inset.setFixedWidth(0)
        self._layout.setContentsMargins(0, 0, 4, 0)
        self.setFixedHeight(height)
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)

    def _fit_quick(self):
        buttons = [self.quick.itemAt(i).widget() for i in range(self.quick.count())]
        buttons = [b for b in buttons if b is not None]
        if not buttons:
            return
        need = 10 + sum(b.sizeHint().width() for b in buttons)
        for i in range(self.search_slot.count()):
            w = self.search_slot.itemAt(i).widget()
            if w is not None:
                need += w.minimumSizeHint().width()
        room = self.width() >= need
        for b in buttons:
            if b.isVisibleTo(self) != room:
                b.setVisible(room)

    def event(self, event):  # noqa: A003 - Qt override
        result = super().event(event)
        if event.type() in (QEvent.Type.LayoutRequest, QEvent.Type.StyleChange, QEvent.Type.FontChange):
            QTimer.singleShot(0, self._place_title)
        return result

    def set_inset(self, width: int):
        self.inset.setFixedWidth(width)

    # dragging the window by the empty parts of the row, like a real title bar.
    # The system move starts only once the pointer has really moved: starting it
    # on press would hand the mouse to AppKit's drag loop and swallow double-clicks.
    def _trace(self, what, event):
        if diag.TRACE_EVENTS:
            diag.note(f"titlerow {what} pos={event.position().toPoint()} buttons={int(event.buttons().value) if hasattr(event.buttons(), 'value') else event.buttons()}")

    def mousePressEvent(self, event):  # noqa: N802 - Qt override
        self._trace("press", event)
        if event.button() == Qt.MouseButton.LeftButton and self.drag_enabled:
            self._press_pos = event.globalPosition().toPoint()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):  # noqa: N802 - Qt override
        self._trace("move", event)
        start = self._press_pos
        if start is not None and event.buttons() & Qt.MouseButton.LeftButton:
            if (event.globalPosition().toPoint() - start).manhattanLength() >= QApplication.startDragDistance():
                self._press_pos = None
                handle = self.window().windowHandle()
                if handle is not None:
                    ok = handle.startSystemMove()
                    if diag.TRACE_EVENTS:
                        diag.note(f"titlerow startSystemMove -> {ok}")
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802 - Qt override
        self._trace("release", event)
        self._press_pos = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):  # noqa: N802 - Qt override
        self._trace("doubleclick", event)
        if event.button() == Qt.MouseButton.LeftButton and self.drag_enabled:
            # same choice as System Settings > Desktop & Dock for real title bars
            win = self.window()
            if win.windowState() & (Qt.WindowState.WindowFullScreen | Qt.WindowState.WindowMinimized):
                event.accept()  # AppKit ignores title-bar double-clicks in full screen too
                return
            action = macos.title_double_click_action()
            if diag.TRACE_EVENTS:
                diag.note(f"titlerow action={action} maximized={win.isMaximized()} state={win.windowState()}")
            if action == "Minimize":
                win.showMinimized()
            elif action in ("Maximize", "Fill", "Zoom"):
                win.showNormal() if win.isMaximized() else win.showMaximized()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)


class QuickButton(QToolButton):
    """Icon-only quick-access button in the title row (New, Open, Save, Undo, Redo)."""

    def __init__(self, action: QAction, icon: QIcon, parent=None):
        super().__init__(parent)
        self._icon = icon if icon is not None and not icon.isNull() else None
        self.setObjectName("CartoucheQuickButton")
        self.setAutoRaise(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setDefaultAction(action)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.setIconSize(QSize(16, 16))
        self.setAccessibleName(clean_label(action.text()))
        if self._icon is not None:
            self.setIcon(self._icon)

    def actionEvent(self, event):  # noqa: N802 - Qt override
        super().actionEvent(event)
        # QToolButton re-copies the action's icon on every change: keep Cartouche's
        if event.type() == QEvent.Type.ActionChanged and self._icon is not None:
            self.setIcon(self._icon)


class Chrome(QWidget):
    """Title row + tab row + ribbon pages. Hosted in a QToolBar at the top."""

    collapsedChanged = pyqtSignal(bool)
    keep_band = False  # room for the horizontal scroll bar at every width

    def __init__(self, iface, icons, parent=None):
        super().__init__(parent)
        self.setObjectName("CartoucheChrome")
        self.iface = iface
        self.icons = icons
        self.resolver = Resolver(iface, customization.hidden_names(iface.mainWindow()))
        self.pages = {}
        self.mirrors = []
        self._collapsed = False

        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.title_row = TitleRow(self)
        v.addWidget(self.title_row)

        self.tab_row = QWidget(self)
        self.tab_row.setObjectName("CartoucheTabRow")
        self.tab_row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.metrics = current_metrics()  # follows QGIS's font size option
        self.tab_row.setFixedHeight(self.metrics.tab_row_h)
        tabs = QHBoxLayout(self.tab_row)
        tabs.setContentsMargins(8, 0, 8, 0)
        tabs.setSpacing(2)
        self.project_button = QToolButton(self.tab_row)
        self.project_button.setObjectName("CartoucheProjectButton")
        self.project_button.setText("Project")
        self.project_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.project_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        project_menu = self.resolver.menu(ribbon_spec.PROJECT_MENU) or iface.projectMenu()
        if project_menu is not None:
            self.project_button.setMenu(project_menu)
        tabs.addWidget(self.project_button)
        tabs.addSpacing(6)
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self._tab_layout = tabs
        self.tab_buttons = {}

        self.stack = QStackedWidget(self)
        self.stack.setObjectName("CartoucheRibbon")
        self.stack.setFixedHeight(self.metrics.ribbon_h)
        v.addWidget(self.tab_row)
        v.addWidget(self.stack)
        self.bottom_rule = QFrame(self)
        self.bottom_rule.setObjectName("CartoucheRibbonRule")
        self.bottom_rule.setFixedHeight(1)
        v.addWidget(self.bottom_rule)

        self._build_quick_access()
        self._build_tabs()
        if os_support.is_windows():
            # no title row under Windows' own title bar: its quick access (and the
            # Locator, if moved there) take the room the tabs leave in the tab row
            v.removeWidget(self.title_row)
            self.title_row.setParent(self.tab_row)
            self.title_row.embed(self.metrics.tab_row_h)
            tabs.addWidget(self.title_row, 1)
            self.title_row.show()  # setParent hides a widget until it is shown again
        else:
            tabs.addStretch(1)
        self.collapse_button = QToolButton(self.tab_row)
        self.collapse_button.setObjectName("CartoucheCollapseButton")
        self.collapse_button.setAutoRaise(True)
        self.collapse_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.collapse_button.setToolTip("Collapse the ribbon (double-click a tab to toggle)")
        self.collapse_button.clicked.connect(lambda: self.set_collapsed(not self._collapsed))
        tabs.addWidget(self.collapse_button)
        self._update_collapse_icon()
        self.stack.currentChanged.connect(self._on_page_changed)
        first = next(iter(self.tab_buttons.values()), None)
        if first is not None:
            first.setChecked(True)

    # ---- building -------------------------------------------------------
    # Hooks a ribbon for another QGIS window (the layout designer) overrides.
    def _tabs(self):
        return ribbon_spec.TABS

    def _label(self, name):
        return ribbon_spec.LABELS.get(name)

    def _icon_key(self, name):
        return name

    def _is_lazy(self, ref):
        return ref in ribbon_spec.LAZY_MENUS

    def _build_extra(self, kind, item, group, page) -> bool:
        """Kinds the base ribbon does not know. True when the item was handled."""
        return False

    def _icon_for(self, key: str):
        return self.icons.icon(key) if key else QIcon()

    def _build_quick_access(self):
        for name in ribbon_spec.QUICK_ACCESS:
            act = self.resolver.action(name)
            if act is None:
                continue
            btn = QuickButton(act, self._icon_for(name), self.title_row)
            self.title_row.quick.addWidget(btn)

    def _build_tabs(self):
        self._spec_mirrors = []
        self._build_tab_pages()
        covered = self.builtin_actions()
        for mirror in self._spec_mirrors:
            mirror.set_exclude(covered)

    def _build_tab_pages(self):
        # once the event loop is idle: the pages' size hints have settled by then
        self._height_timer = QTimer(self)
        self._height_timer.setSingleShot(True)
        self._height_timer.setInterval(0)
        self._height_timer.timeout.connect(self._fit_height)
        for tab in self._tabs():
            page = RibbonPage(tab["id"], self.stack)
            for gspec in tab["groups"]:
                group = self._build_group(gspec, page)
                if group is not None:
                    page.add_group(group)
            if not page.groups:
                page.deleteLater()
                continue
            self.stack.addWidget(page)
            self.pages[tab["id"]] = page
            page.set_content_height(self.metrics.ribbon_h)
            page.fitted.connect(self._height_timer.start)
            btn = QToolButton(self.tab_row)
            btn.setObjectName("CartoucheTab")
            btn.setText(tab["title"])
            btn.setCheckable(True)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.setAutoRaise(True)
            btn.toggled.connect(lambda on, p=page: on and self._show_page(p))
            btn.installEventFilter(self)
            self.tab_group.addButton(btn)
            self._tab_layout.addWidget(btn)
            self.tab_buttons[tab["id"]] = btn

    def _build_group(self, gspec, page):
        group = RibbonGroup(gspec["title"], page)
        for item in gspec["items"]:
            kind = item[0]
            try:
                if kind == "action":
                    name, size = item[1], (item[2] if len(item) > 2 else "small")
                    act = self.resolver.action(name)
                    if act is None:
                        continue
                    label = self._label(name)
                    group.add(RibbonButton(act, size, self._icon_for(self._icon_key(name)), label, group), size)
                elif kind == "dock":
                    name, size = item[1], (item[2] if len(item) > 2 else "small")
                    act = self.resolver.dock(name)
                    if act is None:
                        continue
                    label = self._label(name)
                    group.add(RibbonButton(act, size, self._icon_for(self._icon_key(name)), label, group), size)
                elif kind == "menu":
                    ref, label, icon_key = item[1], item[2], item[3]
                    size = item[4] if len(item) > 4 else "small"
                    menu = self.resolver.menu(ref)
                    if menu is None:
                        continue
                    lazy = self._is_lazy(ref)
                    group.add(MenuButton(menu, label, self._icon_for(icon_key), size, group, lazy=lazy), size)
                elif kind == "tools":
                    names, label = item[1], item[2]
                    size = item[4] if len(item) > 4 else "small"
                    acts = [a for a in (self.resolver.action(n) for n in names) if a is not None]
                    if not acts:
                        continue
                    icons = {a.objectName(): self._icon_for(self._icon_key(a.objectName())) for a in acts}
                    group.add(ToolsButton(acts, label, icons, size, group), size)
                elif kind == "toolbutton":
                    # ("toolbutton", QWidgetAction objectName, size, label, follow)
                    name = item[1]
                    size = item[2] if len(item) > 2 else "small"
                    label = item[3] if len(item) > 3 else None
                    follow = item[4] if len(item) > 4 else False
                    src = self.resolver.toolbutton(name)
                    if src is None or not alive(src.defaultAction()):
                        continue
                    act = src.defaultAction()
                    menu = src.menu()
                    acts = [a for a in src.actions() if alive(a) and not a.isSeparator()]
                    if menu is None and len(acts) > 1:
                        # QGIS filled the button with addAction() (no QMenu of its own):
                        # offer the same actions through a Cartouche split button
                        icons = {a.objectName(): self._icon_for(self._icon_key(a.objectName())) for a in acts}
                        btn = ToolsButton(acts, label or clean_label(act.text()), icons, size, group, source=src)
                        btn.setProperty("cartoucheSource", name)
                        group.add(btn, size)
                        continue
                    icons = {a.objectName(): self._icon_for(self._icon_key(a.objectName())) for a in (menu.actions() if menu else [])}
                    key = self._icon_key(name) if self.icons.has(self._icon_key(name)) else self._icon_key(act.objectName())
                    btn = RibbonButton(act, size, self._icon_for(key), label or self._label(act.objectName()), group, menu=menu, follow=follow, icons=icons)
                    if follow:
                        btn.follow_source(src)
                    btn.setProperty("cartoucheSource", name)
                    group.add(btn, size)
                elif kind == "mirror":
                    toolbar = self.resolver.toolbar(item[1])
                    if toolbar is None:
                        continue
                    _discard(group)
                    mirror = MirrorGroup(toolbar, gspec["title"], page, keep=self.keep_shortcuts)
                    self.mirrors.append(mirror)
                    self._spec_mirrors.append(mirror)
                    return mirror
                elif self._build_extra(kind, item, group, page):
                    continue
            except Exception:  # noqa: BLE001 - one bad item must never break the ribbon
                continue
        if group.buttons:
            return group
        _discard(group)  # an empty group must not linger as a stray child of the page
        return None

    def quick_actions(self):
        return [b.defaultAction() for b in self.title_row.findChildren(QToolButton, "CartoucheQuickButton") if alive(b.defaultAction())]

    def builtin_actions(self):
        """Every QGIS action the ribbon offers outside the toolbar mirrors."""
        acts = set(self.quick_actions())
        for page in self.pages.values():
            for g in page.groups:
                if isinstance(g, MirrorGroup):
                    continue
                for b in g.buttons:
                    act = b.defaultAction() if isinstance(b, QToolButton) else None
                    if alive(act):
                        acts.add(act)
                    menu = b.menu() if isinstance(b, QToolButton) else None
                    if menu is not None and alive(menu):
                        acts.update(a for a in menu.actions() if not a.isSeparator())
        return acts

    def add_toolbar_mirror(self, toolbar: QToolBar, tab_id: str = "plugins", exclude=None, force: bool = False) -> bool:
        """Mirror an extra (plugin) toolbar into a ribbon tab. Returns True if mirrored."""
        page = self.pages.get(tab_id)
        if page is None:
            return False
        title = clean_label(toolbar.windowTitle()).replace(" Toolbar", "") or "Plugin"
        mirror = MirrorGroup(toolbar, title, page, exclude, keep=self.keep_shortcuts)
        if not force and not mirror.mirrorable():
            mirror.detach()
            mirror.deleteLater()
            return False
        page.add_group(mirror)
        self.mirrors.append(mirror)
        return True

    def has_mirror(self, toolbar: QToolBar) -> bool:
        return any(alive(m) and m._toolbar is toolbar for m in self.mirrors)

    def keep_shortcuts(self, actions):
        """Keep keyboard shortcuts of QGIS actions working.

        Qt only fires an action's shortcut while the action sits on a visible
        widget. Cartouche hides the toolbars that held many actions, and a ribbon
        button on a tab that is not showing is not visible either, so the actions
        are also attached to the title row, which is always on screen. Nothing is
        drawn for them there.
        """
        row = self.title_row
        if not alive(row):
            return
        present = set(row.actions())
        for act in actions:
            if alive(act) and not act.isSeparator() and not isinstance(act, QWidgetAction) and act not in present:
                row.addAction(act)
                present.add(act)

    # ---- behaviour ------------------------------------------------------
    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        if event.type() == QEvent.Type.MouseButtonDblClick and obj in self.tab_buttons.values():
            self.set_collapsed(not self._collapsed)
            return True
        return False

    @pyqtSlot()
    def _fit_height(self):
        """Follow the page just fitted (the ribbon's height never depends on which tab is
        in front, only on the window's width and on the pages seen so far)."""
        page = self.stack.currentWidget()
        if not isinstance(page, RibbonPage) or not page.isVisible():
            return  # collapsed: the next page shown reports again
        page.need_h = page.widget().minimumSizeHint().height()
        self._apply_height()

    def _apply_height(self):
        """The ribbon's height: what the metrics say, more only if a font needs it, plus
        a band for the horizontal scroll bar while a page is too wide for the window."""
        pages = [p for p in self.pages.values() if alive(p)]
        content = max([self.metrics.ribbon_h] + [p.need_h for p in pages])
        band = self.keep_band or any(p.tight_w > self.stack.width() for p in pages)
        for p in pages:
            p.set_content_height(content)
        height = content + (SCROLL_BAND if band else 0)
        if height != self.stack.maximumHeight():
            self.stack.setFixedHeight(height)

    def _show_page(self, page):
        self.stack.setCurrentWidget(page)
        if self._collapsed:
            self.set_collapsed(False)

    def _on_page_changed(self, _index):
        page = self.stack.currentWidget()
        if isinstance(page, RibbonPage):
            page.refresh()

    def select_tab(self, tab_id: str):
        btn = self.tab_buttons.get(tab_id)
        if btn is not None:
            btn.setChecked(True)

    def set_collapsed(self, collapsed: bool):
        self._collapsed = collapsed
        self.stack.setVisible(not collapsed)
        self._update_collapse_icon()
        self.collapsedChanged.emit(collapsed)

    def is_collapsed(self) -> bool:
        return self._collapsed

    def _update_collapse_icon(self):
        label = "Show Ribbon" if self._collapsed else "Hide Ribbon"
        self.collapse_button.setAccessibleName(label)
        self.collapse_button.setToolTip(f"{label} (double-click a tab to toggle)")
        key = "ui-expand-ribbon" if self._collapsed else "ui-collapse-ribbon"
        icon = self._icon_for(key)
        if icon.isNull():
            icon = self._icon_for("ui-chevron-down" if self._collapsed else "ui-chevron-up")
        self.collapse_button.setIcon(icon)
        if icon.isNull():
            self.collapse_button.setText("▾" if self._collapsed else "▴")

    def refresh(self):
        page = self.stack.currentWidget()
        if isinstance(page, RibbonPage):
            page.refresh()

    def teardown(self):
        for mirror in self.mirrors:
            mirror.detach()
        # QGIS menus shown by our buttons belong to QGIS: detach, never delete
        for page in self.pages.values():
            for g in page.groups:
                for b in g.buttons:
                    if isinstance(b, (MenuButton,)):
                        b.setMenu(None)
        self.project_button.setMenu(None)
