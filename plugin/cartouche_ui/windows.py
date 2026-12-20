"""Dialogs and other QGIS windows (research/12-dialogs-processing.md).

Every window Cartouche restyles gets three reversible changes, and nothing else:

1. Cartouche's window rules (qss_ui.window) appended to the window's OWN
   stylesheet between markers. Being closer than QGIS's main-window sheet, they
   win where both style the same thing (the options sidebar), and they reach
   windows with no parent (Processing algorithm dialogs, attribute tables),
   which the main-window sheet never does.
2. The token palette on the window itself, which colours the window's own
   background. Qt does not pass a palette on to the children of a window that
   has a stylesheet (and every QGIS window has one), so text fields, spin boxes
   and combo boxes keep QGIS's own palette (designer review D5). Their rounded
   look comes from border-only rules (qss_ui.controls, qss_ui.fields); a window
   that holds a Processing form gets the rules without fields, so Processing's
   yellow invalid value (a palette change) keeps working (Stage 3, research3).
3. Cartouche icons (iconswap): buttons and actions in the window, and item
   views with Qt's plain delegate (dialog sidebars).

How windows are found, without an application-wide event filter:
* dialogs parented to the main window: the main window's ChildPolished event,
  which arrives on first show, before the first paint (plugin.py);
* windows with no parent: QGuiApplication.focusWindowChanged (a signal);
* Print Layout designers: iface.layoutDesignerOpened (plugin.py), the focus
  signal and the scan;
* windows already open when Cartouche applies: a scan of the top-level widgets.

Skipped: windows with a stylesheet of their own that is not QGIS's (other
plugins that style themselves), native dialogs (not Qt widgets), and
everything while a QGIS UI theme is active.
"""


from qgis.gui import QgsGui

from . import os_support, winbar
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QEvent, QObject, Qt, QTimer, pyqtSlot
from qgis.PyQt.QtGui import QBrush, QColor, QFont, QGuiApplication, QPalette
from qgis.PyQt.QtWidgets import QAbstractButton, QAbstractItemView, QApplication, QComboBox, QDialog, QProxyStyle, QWidget

BEGIN = "/* cartouche-ui:window:begin */"
END = "/* cartouche-ui:window:end */"
ROLES_INACTIVE_COPY = (
    QPalette.ColorRole.Text,
    QPalette.ColorRole.Window,
    QPalette.ColorRole.WindowText,
    QPalette.ColorRole.Button,
    QPalette.ColorRole.ButtonText,
)


def alive(obj) -> bool:
    try:
        return obj is not None and not sip.isdeleted(obj)
    except (TypeError, RuntimeError):
        return False


def base_style_is_fusion() -> bool:
    style = QApplication.style()
    if isinstance(style, QProxyStyle) and style.baseStyle() is not None:
        style = style.baseStyle()
    name = (style.name() if hasattr(style, "name") else style.objectName()) or ""
    return "fusion" in name.lower()


def token_palette(p, surface: str) -> QPalette:
    """A full palette from tokens; surface is the window colour (window or panel)."""
    pal = QPalette(QGuiApplication.palette())
    active = {
        QPalette.ColorRole.Window: surface,
        QPalette.ColorRole.WindowText: p.text,
        QPalette.ColorRole.Base: p.field,
        QPalette.ColorRole.AlternateBase: p.row_alt,
        QPalette.ColorRole.Text: p.text,
        QPalette.ColorRole.Button: p.button,
        QPalette.ColorRole.ButtonText: p.text,
        QPalette.ColorRole.BrightText: p.on_accent_fill,
        QPalette.ColorRole.Highlight: p.accent_fill,
        QPalette.ColorRole.HighlightedText: p.on_accent_fill,
        QPalette.ColorRole.Link: p.link,
        QPalette.ColorRole.LinkVisited: p.link,
        QPalette.ColorRole.PlaceholderText: p.placeholder,
        QPalette.ColorRole.ToolTipBase: p.tooltip,
        QPalette.ColorRole.ToolTipText: p.text,
        # Fusion's bevels and frame lines
        QPalette.ColorRole.Light: p.card,
        QPalette.ColorRole.Midlight: p.button_hover,
        QPalette.ColorRole.Mid: p.field_border,
        QPalette.ColorRole.Dark: p.field_border,
        QPalette.ColorRole.Shadow: p.control_edge,
    }
    for role, colour in active.items():
        c = QColor(colour)
        pal.setColor(QPalette.ColorGroup.Active, role, c)
        pal.setColor(QPalette.ColorGroup.Inactive, role, c)  # macOS keeps colours in background windows
        pal.setColor(QPalette.ColorGroup.Disabled, role, c)
    disabled = {
        QPalette.ColorRole.WindowText: p.text3,
        QPalette.ColorRole.Text: p.text3,
        QPalette.ColorRole.ButtonText: p.text3,
        QPalette.ColorRole.Base: surface,
        QPalette.ColorRole.Button: surface,
    }
    for role, colour in disabled.items():
        pal.setColor(QPalette.ColorGroup.Disabled, role, QColor(colour))
    return pal


def sync_inactive(root: QWidget, deep: bool = False):
    """What QGIS's own style does to every widget it polishes under Fusion
    (QgsAppStyle::polish, qgsproxystyle.cpp:97-117): inactive colours = active
    colours. Re-run after a palette change so a background window doesn't keep
    the colours of the palette it was first polished with. Children of a window
    with a stylesheet never receive the window's palette, so by default only
    the window itself needs it. Idempotent; leaves every other explicit colour
    (Processing's yellow, red expressions) alone."""
    widgets = [root] + (root.findChildren(QWidget) if deep else [])
    for w in widgets:
        try:
            pal = w.palette()
            changed = False
            for role in ROLES_INACTIVE_COPY:
                if not pal.isBrushSet(QPalette.ColorGroup.Inactive, role):
                    continue
                active = pal.color(QPalette.ColorGroup.Active, role)
                if pal.color(QPalette.ColorGroup.Inactive, role) != active:
                    pal.setColor(QPalette.ColorGroup.Inactive, role, active)
                    changed = True
            if changed:
                w.setPalette(pal)
        except RuntimeError:
            continue


def is_designer(w) -> bool:
    """A Print Layout / report designer window (QgsLayoutDesignerDialog)."""
    try:
        return w.metaObject().className() == "QgsLayoutDesignerDialog"
    except RuntimeError:
        return False


def window_key(w) -> int:
    """Identity of the C++ window. A Python wrapper of a window QGIS created in
    C++ is temporary (review C1/L1), so id(wrapper) is not a stable key."""
    return int(sip.unwrapinstance(w))


def strip_block(sheet: str) -> str:
    """The sheet without Cartouche's window block."""
    if BEGIN not in sheet or END not in sheet:
        return sheet
    head, rest = sheet.split(BEGIN, 1)
    tail = rest.split(END, 1)[1]
    return (head.rstrip("\n") + tail.lstrip("\n")) if (head.strip() or tail.strip()) else ""


def is_foreign_sheet(sheet: str) -> bool:
    """A sheet that is neither empty nor QGIS's own application sheet: the window
    (another plugin's) styles itself, and Cartouche leaves it alone."""
    own = strip_block(sheet or "").strip()
    return bool(own) and own != (QgsGui.applicationStyleSheet() or "").strip()


class _WindowState:
    """What Cartouche changed on one window, to put back. Holds the window's wrapper
    strongly: that does not keep the C++ window alive, but keeps the wrapper (and
    sip's knowledge of its deletion) for as long as Cartouche needs it."""

    def __init__(self, w, css):
        self.window = w
        self.css = css  # this window's rules (dialog or layout designer)
        self.palette = QPalette(w.palette())  # keeps its resolve mask: restored exactly
        self.filter = None
        self.views = []
        self.objects = []
        self.tinted = False  # the title bar shows the window's grey (see _tint)
        self.added_hint = False  # Cartouche added NoTitleBarBackgroundHint
        self.bg_set = False  # Cartouche set the NSWindow background colour
        self.screen_hook = None  # (QWindow, slot): re-tint on another screen
        self.combo_watch = None  # _ComboWatch on the window's combo boxes
        self.combos = []
        self.combo_ids = set()


class WindowStyler(QObject):
    def __init__(self, plugin):
        super().__init__()
        self._plugin = plugin
        self._states = {}  # window_key(window) -> _WindowState
        self._foreign = set()  # windows that turned out to style themselves
        self._released = set()  # windows closing for good (release()): never styled again
        self.before_designer = None  # called with a designer window before it is styled
        self._active = False
        self._css = ""
        self._designer_css = ""
        self._palette = None
        self._p = None
        self._swapper = None
        self._fusion = True
        self._busy = False
        self._scan = None

    # ---- lifecycle -------------------------------------------------------
    def start(self, p, css: str, swapper, designer_css: str = "", css_processing: str = ""):
        """css_processing: the dialog rules without text fields, spin boxes and
        editable combos, for a window that holds a Processing form (see qss_ui.fields)."""
        self._p, self._css, self._swapper = p, css, swapper
        self._css_processing = css_processing or css
        self._designer_css = designer_css
        self._palette = token_palette(p, p.window)
        # QgsAppStyle copies active into inactive colours only on Unix-like systems
        # (macOS included), not on Windows: repeat it only where QGIS does it
        self._fusion = base_style_is_fusion() and not os_support.is_windows()
        self._active = True
        QGuiApplication.instance().focusWindowChanged.connect(self._on_focus_window)
        # windows with no parent that never take focus (opened while QGIS is in the
        # background, or by a script) are found by a light periodic scan
        self._scan = QTimer(self)
        self._scan.setInterval(1500)
        self._scan.timeout.connect(self._scan_windows)
        self._scan.start()
        self._scan_windows()

    def stop(self):
        if not self._active:
            return
        self._active = False
        if alive(self._scan):
            self._scan.stop()
        try:
            QGuiApplication.instance().focusWindowChanged.disconnect(self._on_focus_window)
        except (TypeError, RuntimeError):
            pass
        for key in list(self._states):
            self._unstyle(key)
        self._states.clear()
        self._foreign.clear()
        # safety net: no window may keep Cartouche's block after switch-off
        for w in QApplication.topLevelWidgets():
            try:
                if alive(w) and BEGIN in (w.styleSheet() or ""):
                    w.setStyleSheet(strip_block(w.styleSheet()))
            except RuntimeError:
                continue

    # ---- discovery -------------------------------------------------------
    def _scan_windows(self):
        try:
            if not self._active:
                return
            for w in QApplication.topLevelWidgets():
                if (isinstance(w, QDialog) or is_designer(w)) and w.isVisible() and window_key(w) not in self._states:
                    self.consider(w)
        except Exception:  # noqa: BLE001 - a timer slot must never raise
            pass

    def _on_focus_window(self, qwindow):
        # an application signal: never let an exception escape into Qt
        try:
            if not self._active or qwindow is None:
                return
            for w in QApplication.topLevelWidgets():
                if alive(w) and w.windowHandle() is qwindow:
                    if is_designer(w):
                        # on macOS a new designer takes focus inside show(), before QGIS
                        # emits layoutDesignerOpened: it is styled from that signal, after
                        # DesignerLayoutKeeper has noted its layout (review keeper-not-first)
                        return
                    self.consider(w)
                    return
        except Exception:  # noqa: BLE001
            pass

    def consider(self, w):
        """Style w if it is a QGIS window Cartouche should restyle."""
        if not self._active or not alive(w) or not w.isWindow():
            return
        key = window_key(w)
        if key in self._states or key in self._foreign or key in self._released:
            return
        if w is self._plugin.win:
            return
        designer = is_designer(w)
        if designer:
            if not self._designer_css:
                return
        elif not isinstance(w, QDialog):
            return
        cls = w.metaObject().className()
        if cls.startswith("Cartouche") or cls in ("QFileDialog", "QColorDialog", "QFontDialog"):
            return
        if is_foreign_sheet(w.styleSheet()):
            return  # styles itself (another plugin): leave it alone
        # only now the walk over the window's widgets (review consider-scan)
        css = self._designer_css if designer else self._dialog_css(w)
        if designer and self.before_designer is not None:
            self.before_designer(w)  # DesignerLayoutKeeper notes the stock layout first
        self._style(w, key, css)

    # ---- styling -------------------------------------------------------------
    def _style(self, w, key, css):
        st = _WindowState(w, css)
        self._states[key] = st
        self._busy = True
        try:
            self._set_css(w, css)
            w.setPalette(self._palette)
            if self._fusion:
                sync_inactive(w)
        finally:
            self._busy = False
        f = _WindowFilter(self, w, key)
        w.installEventFilter(f)
        st.filter = f
        self._watch_combos(w, st)
        self._icons(w, key)
        self._tint(w, st)
        # Processing fills its dialog after the window first shows
        QTimer.singleShot(400, lambda k=key: self._late_pass(k))

    def _set_css(self, w, css):
        """Put the current window block on w, replacing an older one (a rebuild
        after a light/dark switch must not keep the previous appearance's rules)."""
        base = strip_block(w.styleSheet() or "")
        with _KeepLineEditLook(w):
            w.setStyleSheet(f"{base}\n{BEGIN}\n{css}\n{END}" if base.strip() else f"{BEGIN}\n{css}\n{END}")

    def _dialog_css(self, w):
        return self._css_processing if has_processing_form(w) else self._css

    def _late_pass(self, key):
        try:  # runs from a timer: never raise into Qt
            st = self._states.get(key)
            if self._active and st is not None and alive(st.window):
                w = st.window
                if isinstance(w, QDialog) and not is_designer(w):
                    # QgsDockableWidgetHelper moves a Processing form into its dialog
                    # after creating it: choose the rules again once the window shows
                    css = self._dialog_css(w)
                    if css is not st.css:
                        st.css = css
                        self._busy = True
                        try:
                            self._set_css(w, css)
                        finally:
                            self._busy = False
                self._watch_combos(w, st)
                self._icons(w, key)
                self._tint(w, st)  # the native window exists once shown
        except Exception:  # noqa: BLE001
            pass

    def rewatch_combos(self, key):
        try:  # runs from a timer: never raise into Qt
            st = self._states.get(key)
            if self._active and st is not None and alive(st.window):
                self._watch_combos(st.window, st)
        except Exception:  # noqa: BLE001
            pass

    def _watch_combos(self, w, st):
        """A combo's [editable] selector is matched when it is polished, and setEditable
        does not repolish (QgsRasterBandComboBox switches with its layer): repolish a
        combo whose editability changed (_ComboWatch)."""
        if st.combo_watch is None:
            st.combo_watch = _ComboWatch()
        if any(not alive(c) for c in st.combos):
            st.combos = [c for c in st.combos if alive(c)]
            st.combo_ids = {id(c) for c in st.combos}
            st.combo_watch.keep({_ptr(c) for c in st.combos})
        for c in w.findChildren(QComboBox):
            if id(c) not in st.combo_ids:
                st.combo_watch.note(c)
                c.installEventFilter(st.combo_watch)
                st.combo_ids.add(id(c))
                st.combos.append(c)

    # ---- the title bar ------------------------------------------------------------
    # AppKit draws a dialog's title bar in its own light material, above Cartouche's
    # grey. With Qt's NoTitleBarBackgroundHint (Qt 6.9+, mapped by Qt to
    # titlebarAppearsTransparent and kept by Qt through every flag change and full
    # screen) the title bar shows the window's background colour instead, which
    # Cartouche sets to the grey below it (the ribbon colour in a layout designer).
    # The content does not move under the title bar (no ExpandedClientAreaHint):
    # dragging, title double-click, sheets and saved window sizes stay native.
    def _tint_color(self, w):
        p = self._p
        if is_designer(w):
            # the ribbon's colour where the ribbon is (or is about to be: the styler
            # runs before the ribbon attaches); QGIS's toolbars' grey where it failed
            ribbons = getattr(self._plugin, "designer_ribbons", None)
            if ribbons is not None and ribbons.expects_ribbon(w):
                return p.chrome
        return p.window

    @staticmethod
    def _set_flags_keeping_level(w, flags):
        """QWindow.setFlags recomputes the NSWindow level (qcocoawindow.mm:749) and
        would drop an exec()'d dialog from AppKit's modal level 8 to 0, under floating
        panels (review flags-modal-level-drop): put the level back."""
        from . import macos

        level = macos.window_level(w)
        w.overrideWindowFlags(flags)
        if w.windowHandle() is not None:
            w.windowHandle().setFlags(flags)
        if level is not None and macos.window_level(w) != level:
            macos.set_window_level(w, level)

    @staticmethod
    def _can_tint(w):
        if not os_support.supported() or not alive(w) or not w.isWindow() or w.windowHandle() is None:
            return False
        if os_support.is_windows() and not winbar.available():
            return False  # Windows 10: no caption colours
        if w.windowType() not in (Qt.WindowType.Dialog, Qt.WindowType.Window):
            return False  # sheets, tool windows, popups: no title bar of their own
        if w.windowFlags() & Qt.WindowType.FramelessWindowHint or w.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground):
            return False
        return True

    def _tint(self, w, st):
        if st.tinted or self._p is None or not self._can_tint(w):
            return
        if os_support.is_windows():
            # DWM caption colour: no flag change, no window level to keep; only where the
            # caption buttons Windows draws will match its lightness (review RW-2)
            if winbar.frame_matches(self._p.dark) and winbar.set_caption(w, self._tint_color(w), self._p.text):
                st.bg_set = st.tinted = True
            return
        from . import macos

        # only a window still on AppKit's default background: another plugin's own
        # colour is left alone (re-tinting a window Cartouche already coloured is fine)
        if not macos.set_window_background(w, self._tint_color(w), only_if_default=not st.bg_set):
            return
        st.bg_set = True
        hint = Qt.WindowType.NoTitleBarBackgroundHint
        flags = w.windowFlags()
        if not flags & hint:
            # overrideWindowFlags + QWindow.setFlags: never QWidget.setWindowFlags,
            # which hides the window (and ends a modal dialog's exec)
            self._set_flags_keeping_level(w, flags | hint)
            st.added_hint = True
        st.tinted = True
        self._watch_screen(w, st)

    def _watch_screen(self, w, st):
        """On another screen the window's colour space changes: build the colour again."""
        handle = w.windowHandle()
        if st.screen_hook is not None or handle is None:
            return
        key = window_key(w)

        def moved(*_):
            try:  # a QWindow signal: never raise into Qt
                QTimer.singleShot(0, lambda: self.retint(key))
            except Exception:  # noqa: BLE001
                pass

        handle.screenChanged.connect(moved)
        st.screen_hook = (handle, moved)

    def _untint(self, w, st):
        from . import macos

        if os_support.is_windows():
            if st.bg_set and alive(w):
                winbar.reset_caption(w)
            st.tinted = st.added_hint = st.bg_set = False
            return
        if st.screen_hook is not None:
            self._untint_hook_only(st)
        if st.added_hint and alive(w):
            hint = Qt.WindowType.NoTitleBarBackgroundHint
            flags = w.windowFlags()
            if flags & hint:
                self._set_flags_keeping_level(w, flags & ~hint)
        if st.bg_set and alive(w):
            macos.reset_window_background(w)
        st.tinted = st.added_hint = st.bg_set = False

    @staticmethod
    def _untint_hook_only(st):
        handle, slot = st.screen_hook
        st.screen_hook = None
        try:
            if alive(handle):
                handle.screenChanged.disconnect(slot)
        except (TypeError, RuntimeError):
            pass

    def retint(self, key):
        """WinIdChange: the native window may have been recreated with AppKit's
        defaults (Qt also sends it when a dialog is closed and keeps its NSWindow).
        Set the colour again. bg_set stays as it is: it records that Cartouche has set
        a colour on this window, so that the undo resets it, and it lets Cartouche
        overwrite its own colour (cycle 127: clearing it here lost track of the colour
        a closed Data Source Manager kept, and switch-off left it grey)."""
        try:  # runs from a timer
            st = self._states.get(key)
            if self._active and st is not None and alive(st.window):
                if st.screen_hook is not None and st.screen_hook[0] is not st.window.windowHandle():
                    self._untint_hook_only(st)  # a new QWindow: watch that one
                st.tinted = False
                self._tint(st.window, st)
        except Exception:  # noqa: BLE001
            pass

    def _icons(self, w, key):
        if self._swapper is None or not alive(w):
            return
        st = self._states.get(key)
        if st is None:
            return
        for view in w.findChildren(QAbstractItemView):
            if self._swapper.decorate_view(view):
                st.views.append(view)
        if self._swapper.sidebar_only:
            return  # "Modern icons" off: only the icon-only sidebars are painted
        # a ribbon's own buttons (objectName Cartouche...) keep the icons the ribbon chose
        objs = [b for b in w.findChildren(QAbstractButton) if not b.objectName().startswith("Cartouche")] + list(w.actions())
        for child in w.findChildren(QWidget):
            objs.extend(child.actions())
        for obj in objs:
            try:
                if self._swapper.swap(obj):
                    st.objects.append(obj)
            except RuntimeError:
                continue

    def restyle_if_needed(self, key):
        """The window's sheet changed. If QGIS put its own sheet back (its dockable
        windows do on applicationStyleSheetChanged), add Cartouche's block again; if the
        window now styles itself (another plugin), step back and leave it alone."""
        try:  # runs from a timer: never raise into Qt
            st = self._states.get(key)
            if self._busy or not self._active or st is None or not alive(st.window):
                return
            w = st.window
            sheet = w.styleSheet() or ""
            if BEGIN in sheet:
                return
            if is_foreign_sheet(sheet):
                self._unstyle(key, keep_sheet=True)
                self._foreign.add(key)
                return
            self._busy = True
            try:
                self._set_css(w, st.css)
            finally:
                self._busy = False
        except Exception:  # noqa: BLE001
            pass

    def release(self, w):
        """w is about to save its window layout and close (the layout designer, in
        layoutDesignerWillBeClosed): take Cartouche's styling off first, so QGIS saves
        the panel sizes it would save without Cartouche (dock title bars are taller
        with Cartouche's sheet), and settle the layout before QGIS reads it."""
        if not alive(w):
            return
        key = window_key(w)
        self._released.add(key)
        w.destroyed.connect(lambda *_, k=key: self._released.discard(k))
        self._unstyle(key)
        try:
            if w.layout() is not None:
                w.layout().activate()
        except RuntimeError:
            pass

    def forget(self, key):
        self._states.pop(key, None)
        self._foreign.discard(key)

    def _unstyle(self, key, keep_sheet=False):
        st = self._states.pop(key, None)
        if st is None:
            return
        w = st.window
        if not alive(w):
            return
        try:
            if st.filter is not None:
                w.removeEventFilter(st.filter)
                st.filter.deleteLater()
            for view in st.views:
                if alive(view):
                    self._swapper.undecorate_view(view)
            for obj in st.objects:
                if alive(obj):
                    self._swapper.restore(obj)
            if self._swapper is not None:
                self._swapper.sweep(w)
            self._untint(w, st)
            for c in st.combos:
                if alive(c) and st.combo_watch is not None:
                    c.removeEventFilter(st.combo_watch)
            st.combos, st.combo_ids = [], set()
            if st.combo_watch is not None:
                st.combo_watch.deleteLater()
                st.combo_watch = None
            if not keep_sheet:
                sheet = w.styleSheet() or ""
                if BEGIN in sheet:
                    with _KeepLineEditLook(w):
                        w.setStyleSheet(strip_block(sheet))
            w.setPalette(st.palette)
            if self._fusion:
                sync_inactive(w)
        except RuntimeError:
            pass


def has_processing_form(w) -> bool:
    """True if w holds QGIS's Processing algorithm form (or its batch variant)."""
    try:
        return any(c.inherits("QgsProcessingAlgorithmWidgetBase") for c in w.findChildren(QWidget))
    except RuntimeError:
        return False


def _ptr(obj) -> int:
    return int(sip.unwrapinstance(obj))


class _ComboWatch(QObject):
    """Repolishes a combo box whose editability changed since Cartouche noted it.
    setEditable adds or removes the line edit, but Qt sends ChildAdded before the new
    child is a QLineEdit and ChildRemoved after it stopped being one, so the state is
    compared, not the child's type (review cues-4). The noted states live here, not
    on the combos, so switch-off leaves nothing behind."""

    def __init__(self):
        super().__init__()
        self._seen = {}  # C++ address -> isEditable() when noted or last repolished

    def note(self, c):
        self._seen[_ptr(c)] = c.isEditable()

    def keep(self, keys):
        self._seen = {k: v for k, v in self._seen.items() if k in keys}

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        try:
            if event.type() in (QEvent.Type.ChildAdded, QEvent.Type.ChildRemoved):
                QTimer.singleShot(0, lambda c=obj: self._check(c))
        except Exception:  # noqa: BLE001 - an event filter must never raise
            pass
        return False

    def _check(self, c):
        try:
            if alive(c):
                key, editable = _ptr(c), c.isEditable()
                if self._seen.get(key, editable) != editable:
                    _repolish(c)
                self._seen[key] = editable
        except Exception:  # noqa: BLE001 - a timer slot must never raise
            pass


def _repolish(w):
    """Polish w again and let it lay itself out anew: QComboBox drops its cached size
    hint and places its line edit only on a StyleChange, as Qt's own repolish sends
    (review repolish-stale-geometry)."""
    try:
        if alive(w):
            st = w.style()
            st.unpolish(w)
            st.polish(w)
            QApplication.sendEvent(w, QEvent(QEvent.Type.StyleChange))
            w.update()
    except RuntimeError:
        pass


class _KeepLineEditLook:
    """Around a window stylesheet change: puts back the font and text colour QGIS set
    on the line edits of its editable combo boxes (the monospace of expression fields,
    the italic grey of NULL features). Every repolish of a combo resets them to the
    font Qt saved when the combo was first polished and to the combo's palette
    (QStyleSheetStyle::unsetPalette); stock QGIS rarely repolishes, Cartouche does on
    styling and switch-off (review repolish-wipes-lineedit-font)."""

    def __init__(self, w):
        self._w = w
        self._saved = []

    def __enter__(self):
        try:
            for c in self._w.findChildren(QComboBox):
                le = c.lineEdit()
                if le is not None:
                    font = QFont(le.font()) if le.testAttribute(Qt.WidgetAttribute.WA_SetFont) else None
                    role = le.foregroundRole()
                    # only a text colour QGIS gave the line edit itself (it otherwise
                    # follows the combo, also through a light/dark switch)
                    own = le.palette().brush(role) != c.palette().brush(role)
                    brush = QBrush(le.palette().brush(role)) if own else None
                    if font is not None or brush is not None:
                        self._saved.append((le, font, brush))
        except RuntimeError:
            self._saved = []
        return self

    def __exit__(self, *exc):
        for le, font, brush in self._saved:
            try:
                if not alive(le):
                    continue
                if font is not None and le.font() != font:
                    le.setFont(font)
                role = le.foregroundRole()
                if brush is not None and le.palette().brush(role) != brush:
                    pal = le.palette()
                    pal.setBrush(role, brush)
                    le.setPalette(pal)
            except RuntimeError:
                continue
        self._saved = []
        return False


class _WindowFilter(QObject):
    """Event filter on ONE restyled window (never application-wide)."""

    def __init__(self, styler, w, key):
        super().__init__()
        self._styler = styler
        self._key = key
        w.destroyed.connect(self._gone)

    @pyqtSlot()
    def _gone(self):
        self._styler.forget(self._key)

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        try:
            t = event.type()
            if t == QEvent.Type.StyleChange:
                QTimer.singleShot(0, lambda k=self._key: self._styler.restyle_if_needed(k))
            elif t == QEvent.Type.Show:
                QTimer.singleShot(0, lambda k=self._key: self._styler._late_pass(k))
            elif t == QEvent.Type.WinIdChange:
                QTimer.singleShot(0, lambda k=self._key: self._styler.retint(k))
            elif t == QEvent.Type.WindowActivate:
                # combo boxes QGIS built since (a new renderer page, a batch row);
                # on activation, not on a timer: the walk costs ~2 ms per 1000 widgets
                QTimer.singleShot(0, lambda k=self._key: self._styler.rewatch_combos(k))
        except Exception:  # noqa: BLE001 - an event filter must never raise
            pass
        return False
