"""Cartouche UI plugin: applies and removes the modern presentation layer (macOS, Windows).

Design rules (see docs/ARCHITECTURE.md):

1. Presentation only. No QGIS action, menu, panel or setting is replaced or
   re-implemented; the ribbon points at QGIS's own objects.
2. Everything Cartouche changes is recorded in an undo journal and put back in
   reverse order on unload, on "Use Cartouche UI" being switched off, and when an
   apply step fails half way.
3. Fail safe. Any error while applying rolls Cartouche back for the session and
   leaves stock QGIS running. Holding Option (Windows: Shift or Alt) at startup
   skips Cartouche once.
4. No trace after removal. QGIS saves the window layout before it unloads
   plugins at quit, so Cartouche re-saves a clean layout (its toolbars restored,
   its ribbon removed) from unload(); removing the plugin folder therefore never
   leaves QGIS with hidden toolbars.
"""

import os
import traceback

from qgis.core import Qgis, QgsApplication, QgsMessageLog, QgsSettings
from qgis.gui import QgsFloatingWidget, QgsLocatorWidget
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QByteArray, QEvent, QObject, Qt, QTimer
from qgis.PyQt.QtGui import QAction, QGuiApplication
from qgis.PyQt.QtWidgets import QAbstractButton, QAbstractItemView, QDialog, QDockWidget, QHBoxLayout, QToolBar, QToolButton, QWidget, QWidgetAction

from . import diag, glyphs, macos, os_support, qss, qss_ui, ribbon_spec, settings, state, tokens, winbar
from .icons import IconProvider
from .iconswap import IconSwapper
from .docks import GROUP_WINDOW, DockStyler
from .windows import WindowStyler, _KeepLineEditLook, base_style_is_fusion, window_key
from .designer_layout import DesignerLayoutKeeper
from .designer_ribbon import DesignerRibbons
from .ribbon import Chrome, RibbonButton, RibbonGroup, _ActionWatcher, alive

TAG = "Cartouche UI"
QSS_BEGIN = "/* cartouche-ui:begin */"
QSS_END = "/* cartouche-ui:end */"


def _titlebar_hints():
    """Qt 6.9's ExpandedClientAreaHint | NoTitleBarBackgroundHint (macOS only). Read when
    needed, not at import: on an older Qt the module must still load (review F02)."""
    ex = getattr(Qt.WindowType, "ExpandedClientAreaHint", None)
    nb = getattr(Qt.WindowType, "NoTitleBarBackgroundHint", None)
    return ex | nb if ex is not None and nb is not None else None

# QGIS's own special-purpose toolbars: left exactly as the user has them.
KEEP_TOOLBARS = {
    "mSnappingToolBar",
    "mGpsToolBar",
    "mMeshToolBar",
    "mAnnotationsToolBar",
    "mShapeDigitizeToolBar",
    "mProcessingToolbar",
    "mBookmarkToolbar",
}
# QGIS toolbars that exist only to host plugin buttons.
PLUGIN_HOST_TOOLBARS = {"mVectorToolBar", "mDatabaseToolBar", "mWebToolBar"}


# The ribbon toolbar's object name, and the one it had before the plugin was renamed
# (Contour UI): a saved layout from an earlier version is cleaned of either.
RIBBON_BAR_NAMES = {"CartoucheRibbonBar", "ContourRibbonBar"}
LEGACY_PLUGIN_ID = "contour_ui"


def _legacy_copy_loaded() -> bool:
    try:
        import qgis.utils

        return LEGACY_PLUGIN_ID in qgis.utils.plugins
    except Exception:  # noqa: BLE001
        return False


def log(message: str, level=Qgis.MessageLevel.Info):
    diag.note(f"[{int(level.value) if hasattr(level, 'value') else int(level)}] {message}")
    QgsMessageLog.logMessage(message, TAG, level)


def _refresh_theme_dependents():
    """Ask QGIS to recompute the colours it froze at startup.

    A few QGIS widgets bake palette colours into their own stylesheet when they
    are created (the status-bar message field, QgsStatusBar::applyWidgetStyle)
    and recompute them only on QgsApplication.themeChanged. When Cartouche changes
    the colour scheme, re-emit that QGIS signal once the new palette has
    propagated. The timer holds no reference to the plugin, so it is safe even
    when it fires after unload.
    """
    QTimer.singleShot(300, QgsApplication.instance().themeChanged.emit)


class _Journal:
    """Undo journal: every change pushes the callable that reverts it."""

    def __init__(self):
        self._steps = []

    def push(self, label, undo):
        self._steps.append((label, undo))

    def rollback(self):
        while self._steps:
            label, undo = self._steps.pop()
            try:
                undo()
            except Exception:  # noqa: BLE001 - keep restoring the rest
                log(f"Could not undo '{label}':\n{traceback.format_exc()}", Qgis.MessageLevel.Warning)

    def __len__(self):
        return len(self._steps)


class _WindowWatcher(QObject):
    """Event filter on the QGIS main window."""

    def __init__(self, plugin):
        super().__init__()
        self._plugin = plugin

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        t = event.type()
        if t == QEvent.Type.Show:
            self._plugin._on_main_window_shown()
        elif t == QEvent.Type.ChildAdded and event.child().isWidgetType():
            # iface.addToolBar() creates the toolbar inside QWidget's constructor, so
            # here it is still a plain QWidget: let the deferred scan sort it out
            self._plugin._schedule_toolbar_scan()
        elif t == QEvent.Type.LayoutRequest:
            # sent when a toolbar leaves the window layout (removeToolBar), which
            # Qt reports no other way: drop ribbon copies of removed toolbars
            self._plugin._schedule_mirror_check()
        elif t == QEvent.Type.ChildPolished:
            # a dialog or panel parented to the main window, on first show
            # before its first paint, with its UI built (research/12 section 0.4)
            child = event.child()
            if child is not None and child.isWidgetType():
                self._plugin._on_child_polished(child)
        elif t == QEvent.Type.StyleChange:
            self._plugin._schedule_qss_check()
        elif t == QEvent.Type.WinIdChange:
            self._plugin._schedule_rebuild()
        elif t == QEvent.Type.WindowTitleChange:
            self._plugin._on_title_changed()
        return False


class CartouchePlugin(QObject):
    def __init__(self, iface):
        super().__init__()
        self.iface = iface
        self.win = None
        self.journal = _Journal()
        self.active = False
        self.chrome = None
        self.bar = None
        self.palette = None
        self.icons = None
        self.glyphs = {}
        self.swapper = None
        self.windows = None
        self.docks = None
        self.designer_ribbons = None
        self.designer_keeper = None
        self._menu_actions = []
        self._watcher = None
        self._waiting_for_show = False
        self._font_scale = 1.0
        self._restored_visible = set()  # toolbars the last rollback showed again
        self._ribbon_joined_row = False  # the ribbon joined one of QGIS's empty top rows
        self._legacy_warned = False
        self._contrast_logged = False
        self._user_toolbars = set()  # toolbars the user toggled while Cartouche was on
        self._safe_mode = False
        self._absorbed = set()
        self._timers = {}
        self._locator_home = None

    # ------------------------------------------------------------------ QGIS API
    def initGui(self):  # noqa: N802 - QGIS plugin API
        self.win = self.iface.mainWindow()
        self._safe_mode = os_support.safe_mode_held(QGuiApplication.queryKeyboardModifiers())

        self.toggle_action = QAction("Use Cartouche UI", self.win)
        self.toggle_action.setObjectName("mActionCartoucheToggle")
        self.toggle_action.setCheckable(True)
        self.toggle_action.setChecked(settings.get("enabled"))
        self.toggle_action.toggled.connect(self._on_toggle)
        self.settings_action = QAction("Cartouche UI Settings…", self.win)
        self.settings_action.setObjectName("mActionCartoucheSettings")
        self.settings_action.triggered.connect(self._open_settings)
        for act in (self.toggle_action, self.settings_action):
            self.iface.addPluginToMenu(TAG, act)
            self._menu_actions.append(act)

        self._watcher = _WindowWatcher(self)
        self.win.installEventFilter(self._watcher)
        hints = QGuiApplication.styleHints()
        hints.colorSchemeChanged.connect(self._on_color_scheme_changed)
        try:  # Qt 6.10+: macOS Increase contrast
            hints.accessibility().contrastPreferenceChanged.connect(self._on_contrast_changed)
        except AttributeError:
            pass

        if not os_support.supported():
            # scope of this project: QGIS on macOS and Windows
            self.toggle_action.setEnabled(False)
            log("Cartouche UI is designed for QGIS on macOS and Windows; it stays inactive on this platform.")
            return
        settings.migrate_legacy()  # settings saved under the earlier name, Contour UI
        self._recover_saved_state()
        if self._safe_mode:
            key = os_support.safe_mode_key()
            log(f"{key} key held at startup: Cartouche UI skipped for this session.")
            QTimer.singleShot(2000, lambda: self._notify(f"Cartouche UI was skipped for this session ({key} key held at startup).", Qgis.MessageLevel.Info))
            return
        if settings.get("enabled"):
            self._apply_when_ready()

    def unload(self):
        self._disconnect_initialization()
        self._stop_timers()
        was_active = self.active
        self._restored_visible = set()
        self.teardown()
        try:
            QGuiApplication.styleHints().colorSchemeChanged.disconnect(self._on_color_scheme_changed)
        except (TypeError, RuntimeError):
            pass
        try:
            QGuiApplication.styleHints().accessibility().contrastPreferenceChanged.disconnect(self._on_contrast_changed)
        except (AttributeError, TypeError, RuntimeError):
            pass
        if self._watcher is not None and alive(self.win):
            self.win.removeEventFilter(self._watcher)
        for act in self._menu_actions:
            self.iface.removePluginMenu(TAG, act)
            act.deleteLater()
        self._menu_actions = []
        if was_active:
            self._clean_saved_state(self._restored_visible)

    # --------------------------------------------------------------- lifecycle
    def _apply_when_ready(self):
        if self.win.isVisible():
            # enabled at runtime: QGIS finished starting long ago
            self._defer("apply", 0, self.apply)
            return
        # Startup: initGui runs inside QgisApp's constructor, before show(), before
        # restoreState() (first showEvent) and before Interface Customization.
        # QGIS announces the end of all that with initializationCompleted.
        self._waiting_for_show = True
        self.iface.initializationCompleted.connect(self._on_initialization_completed)

    def _on_initialization_completed(self):
        diag.note("start-up: QGIS reported initializationCompleted")
        self._disconnect_initialization()
        self._waiting_for_show = False
        self._defer("apply", 0, self.apply)

    def _disconnect_initialization(self):
        try:
            self.iface.initializationCompleted.disconnect(self._on_initialization_completed)
        except (TypeError, RuntimeError):
            pass

    def _on_main_window_shown(self):
        if self._waiting_for_show:
            # safety net only: if QGIS never reports initializationCompleted
            # (unusual start-up paths), start a few seconds after the first show
            self._waiting_for_show = False
            diag.note("start-up: first show seen; fallback apply armed (5 s)")
            self._defer("apply", 5000, self.apply)

    def apply(self):
        if self.active or not alive(self.win) or not settings.get("enabled") or not os_support.supported():
            return
        if tokens.windows_contrast_theme():
            # forced colours the user chose for accessibility: never paint over them
            if not self._contrast_logged:
                self._contrast_logged = True
                log("A Windows contrast theme is on: Cartouche UI stays off while it is.")
            return
        if _legacy_copy_loaded():
            # two copies would put two ribbons on one window
            if not self._legacy_warned:
                self._legacy_warned = True
                log("An older copy of this plugin, named Contour UI, is also installed; Cartouche UI stays off until it is removed.", Qgis.MessageLevel.Warning)
                self._notify("Cartouche UI is off: an older copy named \u201cContour UI\u201d is also installed. Remove it in Plugins \u25b8 Manage and Install Plugins, then restart QGIS.", Qgis.MessageLevel.Warning)
            return
        try:
            self._apply()
            self.active = True
            log(f"Cartouche UI applied ({self.palette.name} appearance).")
        except Exception:  # noqa: BLE001 - never leave QGIS half-styled
            log(f"Cartouche UI failed to start; stock QGIS restored.\n{traceback.format_exc()}", Qgis.MessageLevel.Critical)
            self.journal.rollback()
            self.chrome = self.bar = None
            self._notify("Cartouche UI hit an error and was switched off for this session. Details are in the Log Messages panel.", Qgis.MessageLevel.Warning)

    def teardown(self):
        if not self.active and not len(self.journal):
            return
        self._remember_ribbon_state()
        self.journal.rollback()
        self.chrome = None
        self.bar = None
        self._absorbed = set()
        self.active = False

    def rebuild(self):
        if not self.active:
            return
        self.teardown()
        self.apply()

    # ------------------------------------------------------------------- apply
    def _apply(self):
        mode = settings.get("appearance")
        unpin = None
        if mode in ("light", "dark"):
            hints = QGuiApplication.styleHints()
            before = hints.colorScheme()
            hints.setColorScheme(Qt.ColorScheme.Dark if mode == "dark" else Qt.ColorScheme.Light)
            if hints.colorScheme() != before:
                _refresh_theme_dependents()

                def _unpin(hints=hints):
                    hints.unsetColorScheme()
                    _refresh_theme_dependents()

                unpin = _unpin
            else:
                unpin = hints.unsetColorScheme
        try:
            self._apply_steps(mode)
        finally:
            # pushed last so the rollback undoes it FIRST: every other restore
            # (panel and window palettes, QGIS's inactive-colour copy) then runs
            # under the real colour scheme, not the pinned one (review L2)
            if unpin is not None:
                self.journal.push("appearance", unpin)

    def _apply_steps(self, mode):
        settings.set_set("hidden_toolbars", set())  # filled again as toolbars are hidden
        self.palette = tokens.resolve(mode)
        self.icons = IconProvider(self.palette)

        self._install_ribbon()
        self._hide_replaced_toolbars()
        if settings.get("absorb_plugin_toolbars"):
            self._absorb_plugin_toolbars()
        self._install_cartouche_actions()
        self.chrome.keep_shortcuts(self._ribbon_actions())
        if os_support.is_windows():
            self._install_caption()  # the title row lives in the tab row (Chrome)
        elif settings.get("seamless_titlebar"):
            self._install_titlebar()
        else:
            self.chrome.title_row.set_inset(10)
            self.chrome.title_row.set_height(34)
        if settings.get("search_in_titlebar"):
            self._move_locator()
        self._install_stylesheet()
        styles_windows = not self._themed() and settings.get("style_windows")
        if styles_windows or settings.get("designer_ribbon"):
            self._install_designer_keeper()  # first: it must see each designer before the others
        if not self._themed():
            if settings.get("modern_icons"):
                self._install_icons()
            if styles_windows:
                self._install_windows()
                self._install_docks()
        if settings.get("designer_ribbon"):
            self._install_designer_ribbon()
        if self.designer_keeper is not None:
            # connected after the styler and the ribbon: notes each designer as settled
            self.designer_keeper.connect_late()
            # undone first: every open designer gets its exact layout back while
            # the ribbon and the styling are still there to be compared
            self.journal.push("designer layouts", self.designer_keeper.hand_back_all)

        self.chrome.select_tab(settings.get("last_tab"))
        if settings.get("ribbon_collapsed"):
            self.chrome.set_collapsed(True)

    def _install_ribbon(self):
        win = self.win
        bar = QToolBar("Cartouche Ribbon", win)
        bar.setObjectName("CartoucheRibbonBar")
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.setAllowedAreas(Qt.ToolBarArea.TopToolBarArea)
        bar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        bar.toggleViewAction().setVisible(False)
        chrome = Chrome(self.iface, self.icons, bar)
        bar.addWidget(chrome)

        # Anchor at the first toolbar of the first top row in layout order (hidden ones
        # keep their place), so the ribbon always gets a row of its own that the
        # quit-time clean-up can drop; geometry order can pick a toolbar in the middle
        # of a row (review stateparser-shared-row-break / remove-toolbars-midline).
        current = bytes(win.saveState())
        first = None
        name = state.first_toolbar_of_area(current)
        if name:
            cand = win.findChild(QToolBar, name)
            if cand is not None and cand is not bar and QObject.parent(cand) is win and win.toolBarArea(cand) == Qt.ToolBarArea.TopToolBarArea:
                first = cand
        if first is None:
            top = [tb for tb in win.findChildren(QToolBar) if QObject.parent(tb) is win and tb is not bar and win.toolBarArea(tb) == Qt.ToolBarArea.TopToolBarArea]
            top.sort(key=lambda tb: (tb.geometry().top(), tb.geometry().left()))
            first = top[0] if top else None
        # no top toolbar at all: the ribbon joins QGIS's last (empty) top row, which
        # the clean-up must then keep (review stateparser-consumes-qgis-empty-row)
        self._ribbon_joined_row = first is None and state.has_rows(current)
        if first is not None:
            win.insertToolBar(first, bar)
            win.insertToolBarBreak(first)
        else:
            win.addToolBar(Qt.ToolBarArea.TopToolBarArea, bar)
        bar.show()
        self.bar, self.chrome = bar, chrome

        def undo():
            # each sub-step is independent: one failure must not keep the
            # ribbon on screen or leave QGIS objects inside it
            for step in (self._rescue_locator, chrome.teardown):
                try:
                    step()
                except Exception:  # noqa: BLE001
                    log(f"Ribbon cleanup step failed:\n{traceback.format_exc()}", Qgis.MessageLevel.Warning)
            if first is not None and alive(first) and win.toolBarBreak(first):
                win.removeToolBarBreak(first)
            if alive(bar):
                win.removeToolBar(bar)
                bar.setParent(None)
                bar.deleteLater()

        self.journal.push("ribbon", undo)

    def _covers(self, tb, act, covered, sources) -> bool:
        """True when the ribbon already offers what toolbar entry 'act' offers."""
        if act in covered:
            return True
        if isinstance(act, QWidgetAction):
            if act.objectName() in sources:
                return True
            w = tb.widgetForAction(act)
            if isinstance(w, QToolButton):
                default = w.defaultAction()
                if default is not None and default in covered:
                    return True
                menu = w.menu()
                if menu is not None:
                    items = [a for a in menu.actions() if not a.isSeparator()]
                    if items and all(a in covered for a in items):
                        return True
        return False

    def _hide_replaced_toolbars(self):
        covered, sources = self._ribbon_actions(), self._ribbon_sources()
        user_shown = settings.get_set("shown_toolbars")
        for name in ribbon_spec.REPLACED_TOOLBARS:
            for tb in self.win.findChildren(QToolBar, name):
                if QObject.parent(tb) is not self.win:
                    continue
                if name in user_shown and not tb.isHidden():
                    continue  # the user turned it back on (View > Toolbars) while Cartouche was on
                was_hidden = tb.isHidden()
                # anything a plugin added to a built-in toolbar stays reachable
                if not was_hidden:
                    extras = [a for a in tb.actions() if not a.isSeparator() and not self._covers(tb, a, covered, sources)]
                    if any(isinstance(a, QWidgetAction) for a in extras):
                        log(f"Keeping toolbar {name}: it holds controls the ribbon cannot show ({[a.objectName() for a in extras]}).")
                        continue
                    if extras:
                        self.chrome.add_toolbar_mirror(tb, exclude=covered)
                self._hide_toolbar(tb, was_hidden, f"toolbar {name}")

    def _absorb_plugin_toolbars(self):
        if self.chrome is None or not alive(self.chrome) or not settings.get("absorb_plugin_toolbars"):
            return
        for tb in self.win.findChildren(QToolBar):
            self._maybe_absorb(tb)

    def _maybe_absorb(self, tb):
        if not alive(tb) or tb is self.bar or QObject.parent(tb) is not self.win or id(tb) in self._absorbed:
            return
        name = tb.objectName()
        if not name:
            return  # an unnamed toolbar's saved visibility cannot be put back at quit (review stateparser-unnamed)
        if name in KEEP_TOOLBARS or name in ribbon_spec.REPLACED_TOOLBARS or tb.isHidden():
            return
        if name and name in settings.get_set("shown_toolbars"):
            return  # the user turned it back on while Cartouche was on
        if self.win.toolBarArea(tb) == Qt.ToolBarArea.NoToolBarArea:
            return
        if name not in PLUGIN_HOST_TOOLBARS and name.startswith("m") and name[1:2].isupper() and name.endswith(("ToolBar", "Toolbar")):
            return  # an unknown QGIS-internal toolbar: never touch it
        if any(isinstance(a, QWidgetAction) for a in tb.actions() if not a.isSeparator()):
            return  # holds widgets (combo boxes, search fields) the ribbon cannot show
        if self.chrome.add_toolbar_mirror(tb, force=name in PLUGIN_HOST_TOOLBARS):
            self._absorbed.add(id(tb))
            self._hide_toolbar(tb, False, f"absorbed {name or tb.windowTitle()}")

    def _hide_toolbar(self, tb, was_hidden, label):
        """Hide one QGIS or plugin toolbar, journalled, and keep watching it."""
        win, name = self.win, tb.objectName()
        tb.hide()
        self.chrome.keep_shortcuts(self._toolbar_actions(tb))
        watcher = _ActionWatcher(lambda tb=tb: self._recheck_toolbar(tb))
        tb.installEventFilter(watcher)
        toggle = tb.toggleViewAction()

        def user_toggled(checked, name=name):
            # View > Toolbars while Cartouche is on: the user's choice wins, now and later
            try:  # a slot on a QGIS action: never raise into Qt
                if not name:
                    return
                self._user_toolbars.add(name)
                shown = settings.get_set("shown_toolbars")
                (shown.add if checked else shown.discard)(name)
                settings.set_set("shown_toolbars", shown)
            except Exception:  # noqa: BLE001
                pass

        toggle.triggered.connect(user_toggled)
        if not was_hidden and name:
            # noted in Cartouche's own settings, for _recover_saved_state
            hidden = settings.get_set("hidden_toolbars")
            if name not in hidden:
                hidden.add(name)
                settings.set_set("hidden_toolbars", hidden)

        def undo():
            try:
                toggle.triggered.disconnect(user_toggled)
            except (TypeError, RuntimeError):
                pass
            if alive(tb):
                tb.removeEventFilter(watcher)
            watcher.deleteLater()
            if was_hidden or name in self._user_toolbars:
                return  # leave it as it was, or as the user set it
            if name:
                self._restored_visible.add(name)
            # a plugin may have removed (removeToolBar) or deleted it meanwhile
            if alive(tb) and QObject.parent(tb) is win and win.toolBarArea(tb) != Qt.ToolBarArea.NoToolBarArea:
                tb.show()

        self.journal.push(label, undo)

    @staticmethod
    def _toolbar_actions(tb):
        """A toolbar's actions, including those inside its split tool buttons."""
        acts = []
        for a in tb.actions():
            if a.isSeparator():
                continue
            if isinstance(a, QWidgetAction):
                w = tb.widgetForAction(a)
                if isinstance(w, QToolButton):
                    acts.extend(w.actions())
                    if w.menu() is not None:
                        acts.extend(w.menu().actions())
            else:
                acts.append(a)
        return acts

    def _recheck_toolbar(self, tb):
        """Something was added to a toolbar Cartouche hid (a plugin loaded later)."""
        if not self.active or self.chrome is None or not alive(tb) or not tb.isHidden():
            return
        if QObject.parent(tb) is not self.win or self.win.toolBarArea(tb) == Qt.ToolBarArea.NoToolBarArea:
            return
        covered, sources = self._ribbon_actions(), self._ribbon_sources()
        extras = [a for a in tb.actions() if not a.isSeparator() and not self._covers(tb, a, covered, sources)]
        if any(isinstance(a, QWidgetAction) for a in extras):
            log(f"Showing toolbar {tb.objectName() or tb.windowTitle()} again: a plugin added controls the ribbon cannot show.")
            tb.show()
            return
        if extras and not self.chrome.has_mirror(tb):
            self.chrome.add_toolbar_mirror(tb, exclude=covered, force=True)
        self.chrome.keep_shortcuts(self._toolbar_actions(tb))

    def _install_cartouche_actions(self):
        page = self.chrome.pages.get("settings")
        if page is None:
            return
        group = RibbonGroup("Cartouche", page)
        group.add(RibbonButton(self.settings_action, "large", self.icons.icon("ui-settings"), "Cartouche Settings", group), "large")
        group.add(RibbonButton(self.toggle_action, "small", self.icons.icon("ui-layers"), "Use Cartouche UI", group), "small")
        page.add_group(group)

    # ---- unified title row ----------------------------------------------------
    def _install_caption(self):
        """Windows 11: the main window's title bar takes the ribbon's colour (DWM caption
        colour), and gets Windows' own back on undo. Windows 10: nothing to do."""
        # a new native window (WinIdChange) makes the watcher rebuild, which sets it again
        win = self.win
        # only where Windows' caption buttons will match (dark glyphs on a light bar or
        # the reverse); otherwise the title bar stays as Windows draws it (review RW-2)
        done = winbar.frame_matches(self.palette.dark) and winbar.set_caption(win, self.palette.chrome, self.palette.text)

        def undo():
            if done and alive(win):
                winbar.reset_caption(win)

        self.journal.push("caption", undo)

    def _install_titlebar(self):
        win, bar, chrome = self.win, self.bar, self.chrome
        hints = _titlebar_hints()
        handle = win.windowHandle()
        if hints is None:  # Qt < 6.9: keep the native title bar
            handle = None
        if handle is None:
            chrome.title_row.set_inset(10)
            chrome.title_row.set_height(34)
            return
        respected = win.testAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea)
        st = {"on": False, "title_hidden": False}

        def on():
            if st["on"] or not alive(win) or win.windowHandle() is None:
                return
            flags = win.windowFlags() | hints
            win.overrideWindowFlags(flags)
            win.windowHandle().setFlags(flags)
            win.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
            st["on"] = True
            self._sync_safe_area()
            # AppKit would draw the title text over the quick-access buttons: hide
            # that text and let the title row show the same string, centred
            st["title_hidden"] = macos.set_title_hidden(win, True)
            if st["title_hidden"] and alive(chrome):
                chrome.title_row.set_title(self._window_title())
                chrome.title_row.show_title(True)

        def off():
            if not st["on"] or not alive(win):
                return
            if st["title_hidden"]:
                macos.set_title_hidden(win, False)
                st["title_hidden"] = False
            win.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, respected)
            restored = win.windowFlags() & ~hints
            win.overrideWindowFlags(restored)
            if win.windowHandle() is not None:
                win.windowHandle().setFlags(restored)
            st["on"] = False

        def follow_ribbon(visible):
            # View > Toggle Map Only hides every toolbar, the ribbon too: give the
            # window its normal title bar back until the ribbon returns
            (on if visible else off)()

        handle.safeAreaMarginsChanged.connect(self._sync_safe_area)
        bar.visibilityChanged.connect(follow_ribbon)
        on()

        def undo():
            for sig, slot in ((bar.visibilityChanged, follow_ribbon), (handle.safeAreaMarginsChanged, self._sync_safe_area)):
                try:
                    sig.disconnect(slot)
                except (TypeError, RuntimeError):
                    pass
            off()

        self.journal.push("titlebar", undo)

    def _window_title(self) -> str:
        handle = self.win.windowHandle() if alive(self.win) else None
        # QWindow.title() is the processed string ("[*]" placeholder resolved)
        return handle.title() if handle is not None else self.win.windowTitle()

    def _on_title_changed(self):
        if self.active and self.chrome is not None and alive(self.chrome):
            self.chrome.title_row.set_title(self._window_title())

    def _sync_safe_area(self, *_):
        if self.chrome is None or not alive(self.win) or self.win.windowHandle() is None:
            return
        top = self.win.windowHandle().safeAreaMargins().top()
        row = self.chrome.title_row
        if top > 0:
            row.set_inset(tokens.METRICS.traffic_light_inset)
            row.set_height(max(top, 28))
        else:  # native full screen: the title bar slides over the content
            row.set_inset(10)
            row.set_height(32)

    # ---- Locator ------------------------------------------------------------
    def _move_locator(self):
        loc = self._find_locator(self.win)
        status = self.iface.statusBarIface()
        if loc is None or status is None or status.layout() is None:
            return
        layout = status.layout()
        index = layout.indexOf(loc)
        if index < 0 or loc.isHidden():
            return  # hidden on purpose (e.g. Interface Customization): leave it alone
        max_w = loc.maximumWidth()
        host = QWidget(self.chrome.title_row)
        host.setObjectName("CartoucheSearchHost")
        hl = QHBoxLayout(host)
        hl.setContentsMargins(0, 0, 0, 0)
        layout.removeWidget(loc)
        hl.addWidget(loc)
        loc.setMaximumWidth(360)
        loc.setResultContainerAnchors(QgsFloatingWidget.AnchorPoint.TopLeft, QgsFloatingWidget.AnchorPoint.BottomLeft)
        loc.show()
        self.chrome.title_row.search_slot.addWidget(host)
        self._locator_home = (status, index)

        def undo():
            self._locator_home = None
            if not alive(loc):
                return
            loc.setResultContainerAnchors(QgsFloatingWidget.AnchorPoint.BottomLeft, QgsFloatingWidget.AnchorPoint.TopLeft)
            loc.setMaximumWidth(max_w)
            if alive(status) and status.layout() is not None:
                hl.removeWidget(loc)
                status.layout().insertWidget(min(index, status.layout().count()), loc, 0, Qt.AlignmentFlag.AlignLeft)
                loc.show()

        self.journal.push("locator", undo)

    def _rescue_locator(self):
        """Safety net: never let the QGIS Locator be destroyed with the ribbon."""
        if self.chrome is None or not alive(self.chrome):
            return
        loc = self._find_locator(self.chrome)
        if loc is None:
            return
        status = self.iface.statusBarIface()
        if status is not None and status.layout() is not None:
            status.layout().insertWidget(0, loc, 0, Qt.AlignmentFlag.AlignLeft)
            loc.show()
        try:
            loc.setResultContainerAnchors(QgsFloatingWidget.AnchorPoint.BottomLeft, QgsFloatingWidget.AnchorPoint.TopLeft)
        except Exception:  # noqa: BLE001
            pass

    # ---- stylesheet -----------------------------------------------------------
    @staticmethod
    def _themed() -> bool:
        """A QGIS UI theme (Night Mapping, Blend of Gray, ...) owns panels, menus and dialogs."""
        return tokens.qgis_ui_theme() != "default"  # the theme QGIS applied, not a pending choice

    def _cartouche_block(self) -> str:
        self._font_scale = tokens.font_scale()
        try:
            self.glyphs = glyphs.write(self.palette)
        except OSError:
            try:  # the profile cache is not writable: a temporary folder will do
                import tempfile

                self.glyphs = glyphs.write(self.palette, base=os.path.join(tempfile.gettempdir(), "cartouche_ui-glyphs"))
            except OSError:
                log(f"Could not write interface glyphs; QGIS draws its own check boxes and arrows:\n{traceback.format_exc()}", Qgis.MessageLevel.Warning)
                self.glyphs = {}
        css = qss.build(self.palette, tokens.current_metrics(), themed=self._themed(), g=self.glyphs)
        return f"{QSS_BEGIN}\n{css}\n{QSS_END}"

    # ---- Stage 2: icons, panels, windows ------------------------------------------
    def _install_icons(self):
        """Cartouche's icons on QGIS's own actions and buttons (menus, panel toolbars,
        the menu bar), in plain item views of panels, and in context menus."""
        swapper = IconSwapper(self.icons)
        p = self.palette
        swapper.sidebar_colors = (p.accent_fill or p.accent, p.accent_soft, p.hover)
        self.swapper = swapper
        chrome = self.chrome
        actions = [a for a in self.win.findChildren(QAction) if not self._in_chrome(a, chrome)]
        swapper.swap_all(actions)
        for dock in self.win.findChildren(QDockWidget):
            self._icons_in_panel(dock)
        hooks = []
        view = self.iface.layerTreeView()
        canvas = self.iface.mapCanvas()
        for sig in (getattr(view, "contextMenuAboutToShow", None), getattr(canvas, "contextMenuAboutToShow", None)):
            if sig is None:
                continue
            slot = self._make_menu_slot(swapper)
            sig.connect(slot)
            hooks.append((sig, slot))

        win = self.win

        def undo():
            for sig, slot in hooks:
                try:
                    sig.disconnect(slot)
                except (TypeError, RuntimeError):
                    pass
            swapper.stop()
            swapper.sweep(win)  # icons QGIS copied from one object to another (review F5)
            swapper.deleteLater()
            if self.swapper is swapper:
                self.swapper = None

        self.journal.push("icons", undo)

    @staticmethod
    def _make_menu_slot(swapper):
        def slot(menu, *_):
            try:
                swapper.convert_menu(menu)
            except Exception:  # noqa: BLE001 - a context menu must always open
                pass

        return slot

    @staticmethod
    def _in_chrome(obj, chrome) -> bool:
        p = QObject.parent(obj)
        while p is not None:
            if p is chrome:
                return True
            p = QObject.parent(p)
        return False

    def _icons_in_panel(self, dock):
        swapper = self.swapper
        if swapper is None or not alive(dock):
            return
        for view in dock.findChildren(QAbstractItemView):
            swapper.decorate_view(view)
        objs = list(dock.findChildren(QAbstractButton))
        for child in dock.findChildren(QWidget):
            objs.extend(child.actions())
        swapper.swap_all(o for o in objs if not (isinstance(o, QToolButton) and o.objectName().startswith("qt_dockwidget_")))

    def _install_windows(self):
        styler = WindowStyler(self)
        self.windows = styler
        styler.before_designer = lambda w: self.designer_keeper is not None and self.designer_keeper.note_window(w)
        swapper = self.swapper
        own_swapper = None
        if swapper is None:
            # "Modern icons" off: a swapper that swaps nothing still centres the
            # icon-only sidebars the window stylesheet would otherwise cut off
            own_swapper = swapper = IconSwapper(self.icons, mapping={})
            own_swapper.sidebar_only = True
            p = self.palette
            own_swapper.sidebar_colors = (p.accent_fill or p.accent, p.accent_soft, p.hover)
        m = tokens.current_metrics()
        # Under another base style (macOS) fields, views and buttons keep QGIS's look: a
        # stylesheet border or box clears WA_MacShowFocusRect on them, which nothing puts
        # back after switch-off, and QMacStyle then draws no focus ring (reviews
        # runtime-focusrect-cleared, RT-1). Fusion never reads the flag.
        fusion = base_style_is_fusion()
        styler.start(
            self.palette,
            qss_ui.window(self.palette, m, self.glyphs, with_boxes=fusion, with_fields=fusion, with_buttons=fusion),
            swapper,
            designer_css=qss_ui.designer(self.palette, m, self.glyphs, with_fields=fusion, with_buttons=fusion),
            css_processing=qss_ui.window(self.palette, m, self.glyphs, with_boxes=fusion, with_fields=False, with_buttons=fusion),
        )

        def on_designer(designer, styler=styler):
            # QGIS emits this right after open() has called show(), before the first paint
            try:
                if designer is not None and alive(styler):
                    styler.consider(designer.window())
            except Exception:  # noqa: BLE001 - a slot on a QGIS signal must never raise
                pass

        # releasing a closing designer is DesignerLayoutKeeper's job (designer_layout.py)
        self.iface.layoutDesignerOpened.connect(on_designer)

        def undo():
            try:
                self.iface.layoutDesignerOpened.disconnect(on_designer)
            except (TypeError, RuntimeError):
                pass
            styler.stop()
            styler.deleteLater()
            if own_swapper is not None:
                own_swapper.stop()  # the styler already gave each window its delegates back
                own_swapper.deleteLater()
            if self.windows is styler:
                self.windows = None

        self.journal.push("windows", undo)

    def _install_docks(self):
        """The panels' controls: Cartouche's rules on each known dock's own sheet, and
        the levers that let panels of controls fit a narrow dock (docks.py)."""
        fusion = base_style_is_fusion()  # see _install_windows
        m = tokens.current_metrics()
        css = {kind: qss_ui.dock(self.palette, m, self.glyphs, kind, with_fields=fusion, with_boxes=fusion, with_buttons=fusion)
               for kind in qss_ui.DOCK_KINDS}
        styler = DockStyler(self.win)
        styler.fit_enabled = settings.get("fit_docks")
        self.docks = styler
        styler.start(css)

        def undo():
            styler.stop()
            styler.deleteLater()
            if self.docks is styler:
                self.docks = None

        self.journal.push("docks", undo)

    def _install_designer_keeper(self):
        keeper = DesignerLayoutKeeper(self.iface, lambda: self.designer_ribbons, lambda: self.windows)
        self.designer_keeper = keeper

        def undo():
            keeper.disconnect_signals()
            keeper.deleteLater()
            if self.designer_keeper is keeper:
                self.designer_keeper = None

        self.journal.push("designer keeper", undo)
        keeper.start()

    def _install_designer_ribbon(self):
        """A ribbon in every open and future layout designer (designer_ribbon.py).
        It takes itself away before QGIS saves a designer's layout, and from every
        open designer when this step is undone."""
        ribbons = DesignerRibbons(self.iface)
        self.designer_ribbons = ribbons
        ribbons.on_failed = lambda w: self.windows is not None and self.windows.retint(window_key(w))

        def undo():
            ribbons.stop()
            ribbons.deleteLater()
            if self.designer_ribbons is ribbons:
                self.designer_ribbons = None

        # journalled before start(): a failure half-way still takes every ribbon away
        self.journal.push("designer ribbon", undo)
        ribbons.start(self.palette, self.icons, self.glyphs)
        if os_support.is_windows() and self.windows is not None:
            # designers open before this step were coloured while no ribbon was expected
            # (the window grey): give their title bars the ribbon's colour (review PKG-4)
            try:
                for d in self.iface.openLayoutDesigners():
                    w = d.window()
                    if alive(w) and ribbons.expects_ribbon(w):
                        self.windows.retint(window_key(w))
            except Exception:  # noqa: BLE001
                pass

    def _on_child_polished(self, child):
        if not self.active:
            return
        try:
            if isinstance(child, QDialog) and child.isWindow():
                if self.windows is not None:
                    self.windows.consider(child)
            elif isinstance(child, QDockWidget):
                # docks QGIS creates later (helper docks are re-created on every
                # dock/undock toggle, plugins add their own)
                self._icons_in_panel(child)
                if self.docks is not None:
                    self.docks.consider(child)
            elif self.docks is not None and child.metaObject().className() == GROUP_WINDOW:
                self.docks.watch_group(child)  # a tab group of panels dragged out
        except RuntimeError:
            pass

    @staticmethod
    def _strip_block(sheet: str) -> str:
        start = sheet.find(QSS_BEGIN)
        if start < 0:
            return sheet
        end = sheet.find(QSS_END, start)
        end = len(sheet) if end < 0 else end + len(QSS_END)
        return (sheet[:start].rstrip() + "\n" + sheet[end:].lstrip()).strip()

    def _install_stylesheet(self):
        win = self.win
        block = self._cartouche_block()
        with _KeepLineEditLook(win):  # a restyle resets fonts QGIS set on combo line edits
            win.setStyleSheet(self._strip_block(win.styleSheet()) + "\n" + block)

        def undo():
            if alive(win):
                with _KeepLineEditLook(win):
                    win.setStyleSheet(self._strip_block(win.styleSheet()))

        self.journal.push("stylesheet", undo)

    def _schedule_qss_check(self):
        if self.active:
            self._defer("qss", 0, self._ensure_stylesheet)

    def _ensure_stylesheet(self):
        # QGIS replaces the main-window stylesheet when its own options change;
        # put Cartouche's block back on top of whatever QGIS set.
        if self.active and alive(self.win) and QSS_BEGIN not in self.win.styleSheet():
            if abs(tokens.font_scale() - self._font_scale) > 0.001:
                # the user changed QGIS's font size: rebuild so row heights follow
                self._schedule_rebuild()
                return
            block = self._cartouche_block()
            with _KeepLineEditLook(self.win):
                self.win.setStyleSheet(self.win.styleSheet() + "\n" + block)

    # ---------------------------------------------------------- reactions
    def _on_color_scheme_changed(self, *_):
        if self.active and settings.get("appearance") == "auto":
            self._schedule_rebuild()
            _refresh_theme_dependents()
        elif self.active and tokens.windows_contrast_theme():
            self._schedule_rebuild()  # a contrast theme came on (Qt < 6.10 reports it here): step aside
        else:
            self._back_after_contrast()

    def _on_contrast_changed(self, *_):
        if self.active:
            self._schedule_rebuild()
        else:
            self._back_after_contrast()

    def _back_after_contrast(self):
        """Windows: a contrast theme kept Cartouche off and has been turned off again
        (review RW-4). Never on macOS: windows_contrast_theme() is False there."""
        if (self._contrast_logged and os_support.is_windows() and not tokens.windows_contrast_theme()
                and settings.get("enabled") and not self._safe_mode and alive(self.win)):
            self._contrast_logged = False
            self._defer("apply", 150, self.apply)

    def _schedule_rebuild(self):
        if self.active:
            self._defer("rebuild", 150, self.rebuild)

    def _schedule_mirror_check(self):
        if self.active and self.chrome is not None:
            self._defer("mirrors", 300, self._check_mirrors)

    def _check_mirrors(self):
        if not self.active or self.chrome is None or not alive(self.chrome):
            return
        for page in self.chrome.pages.values():
            stale = [g for g in page.groups if hasattr(g, "source_gone") and g.source_gone() and g.buttons]
            for g in stale:
                g.rebuild()
            if stale:
                page.refresh()

    def _schedule_toolbar_scan(self):
        if self.active and settings.get("absorb_plugin_toolbars"):
            self._defer("toolbars", 400, self._absorb_plugin_toolbars)

    def _on_toggle(self, on: bool):
        settings.set("enabled", on)
        if on:
            self._safe_mode = False
            self.apply()
        else:
            self.teardown()

    def _open_settings(self):
        from .settings_dialog import SettingsDialog

        dlg = SettingsDialog(self.win)
        dlg.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        if dlg.exec():
            if settings.get("enabled"):
                if self.active:
                    self.rebuild()
                else:
                    self.apply()
            else:
                self.teardown()
            self.toggle_action.blockSignals(True)
            self.toggle_action.setChecked(settings.get("enabled"))
            self.toggle_action.blockSignals(False)

    # ------------------------------------------------------------ helpers
    def _ribbon_actions(self):
        acts = set()
        if self.chrome is None:
            return acts
        acts.update(self.chrome.quick_actions())
        for page in self.chrome.pages.values():
            for g in page.groups:
                for b in g.buttons:
                    act = b.defaultAction() if hasattr(b, "defaultAction") else None
                    if act is not None:
                        acts.add(act)
                    menu = b.menu() if hasattr(b, "menu") else None
                    if menu is not None and alive(menu):
                        acts.update(menu.actions())
        return acts

    @staticmethod
    def _find_locator(root):
        # Inside QGIS the Locator is created by the app binary and sip only sees
        # a QWidget (findChild(QgsLocatorWidget) returns None), so match on the
        # C++ class name and cast to the real wrapper type.
        if root is None or not alive(root):
            return None
        for w in root.findChildren(QWidget):
            if w.metaObject().className() == "QgsLocatorWidget":
                if not isinstance(w, QgsLocatorWidget):
                    w = sip.cast(w, QgsLocatorWidget)
                return w
        return None

    def _ribbon_sources(self):
        names = set()
        if self.chrome is None:
            return names
        for page in self.chrome.pages.values():
            for g in page.groups:
                for b in g.buttons:
                    src = b.property("cartoucheSource")
                    if src:
                        names.add(src)
        return names

    def _remember_ribbon_state(self):
        if self.chrome is None or not alive(self.chrome):
            return
        settings.set("ribbon_collapsed", self.chrome.is_collapsed())
        for tab_id, btn in self.chrome.tab_buttons.items():
            if alive(btn) and btn.isChecked():
                settings.set("last_tab", tab_id)

    def _clean_saved_state(self, names):
        """Make QGIS's saved layout free of Cartouche.

        At quit QGIS saves UI/state and only then unloads plugins, so the saved
        layout holds Cartouche's ribbon toolbar and has Cartouche's hidden toolbars
        hidden. Cartouche removes its own entry (and the row only it occupied: a
        leftover row would be restored empty and re-saved by every later session)
        and marks the toolbars it had hidden as shown. Everything else (other
        plugins' panels and toolbars) stays exactly as QGIS saved it. See state.py.
        """
        s = QgsSettings()
        blob = s.value("UI/state")
        if blob is None:
            return
        try:
            patched, removed = state.remove_toolbars(bytes(blob), RIBBON_BAR_NAMES, keep_rows=self._ribbon_joined_row)
            patched, changed = state.set_toolbars_shown(patched, names or ())
        except Exception:  # noqa: BLE001 - never risk QGIS's layout over this
            log(f"Could not update the saved window layout:\n{traceback.format_exc()}", Qgis.MessageLevel.Warning)
            return
        if removed or changed:
            s.setValue("UI/state", QByteArray(patched))
            diag.note(f"saved layout: removed {removed}; toolbars marked shown again: {changed}")
        settings.set_set("hidden_toolbars", set())

    def _recover_saved_state(self):
        """Clean a saved layout a previous session left with Cartouche in it.

        The clean-up runs in unload(), after QGIS's quit-time save. If a session
        ended without it (another plugin aborting QGIS during unload), the saved
        layout still holds the ribbon and the toolbars Cartouche hid, saved hidden;
        Cartouche would then take those for the user's own choice. QGIS restores
        UI/state only after plugins load (QgisApp's constructor), so cleaning it
        here, with the names Cartouche noted when it hid them, means QGIS restores a
        clean layout (review stateparser-missed-cleanup)."""
        try:
            s = QgsSettings()
            blob = s.value("UI/state")
            if blob is None or not any(n.encode("utf-16-be") in bytes(blob) for n in RIBBON_BAR_NAMES):
                return
            patched, removed = state.remove_toolbars(bytes(blob), RIBBON_BAR_NAMES)
            patched, changed = state.set_toolbars_shown(patched, settings.get_set("hidden_toolbars"))
            if removed or changed:
                s.setValue("UI/state", QByteArray(patched))
                log(f"Cleaned a saved window layout the last session left with Cartouche in it (toolbars shown again: {changed}).")
            settings.set_set("hidden_toolbars", set())
        except Exception:  # noqa: BLE001 - never risk start-up over this
            log(f"Could not check the saved window layout:\n{traceback.format_exc()}", Qgis.MessageLevel.Warning)

    def _defer(self, key, msec, fn):
        timer = self._timers.get(key)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(fn)
            self._timers[key] = timer
        timer.start(msec)

    def _stop_timers(self):
        for timer in self._timers.values():
            timer.stop()
        self._waiting_for_show = False

    def _notify(self, text, level):
        try:
            self.iface.messageBar().pushMessage(TAG, text, level, 8)
        except Exception:  # noqa: BLE001
            log(text, level)
