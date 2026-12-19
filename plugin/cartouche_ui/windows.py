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
   and combo boxes keep QGIS's own palette. No stylesheet rule touches them
   either, so QGIS's palette cues (Processing's yellow invalid value, red
   invalid expressions) keep working (Stage 2 review, designer review D5).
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
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QEvent, QObject, QTimer
from qgis.PyQt.QtGui import QColor, QGuiApplication, QPalette
from qgis.PyQt.QtWidgets import QAbstractButton, QAbstractItemView, QApplication, QDialog, QProxyStyle, QWidget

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
    def start(self, p, css: str, swapper, designer_css: str = ""):
        self._p, self._css, self._swapper = p, css, swapper
        self._designer_css = designer_css
        self._palette = token_palette(p, p.window)
        self._fusion = base_style_is_fusion()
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
        if is_designer(w):
            if not self._designer_css:
                return
            css = self._designer_css
        elif isinstance(w, QDialog):
            css = self._css
        else:
            return
        cls = w.metaObject().className()
        if cls.startswith("Cartouche") or cls in ("QFileDialog", "QColorDialog", "QFontDialog"):
            return
        if is_foreign_sheet(w.styleSheet()):
            return  # styles itself (another plugin): leave it alone
        if is_designer(w) and self.before_designer is not None:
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
        self._icons(w, key)
        # Processing fills its dialog after the window first shows
        QTimer.singleShot(400, lambda k=key: self._late_pass(k))

    def _set_css(self, w, css):
        """Put the current window block on w, replacing an older one (a rebuild
        after a light/dark switch must not keep the previous appearance's rules)."""
        base = strip_block(w.styleSheet() or "")
        w.setStyleSheet(f"{base}\n{BEGIN}\n{css}\n{END}" if base.strip() else f"{BEGIN}\n{css}\n{END}")

    def _late_pass(self, key):
        try:  # runs from a timer: never raise into Qt
            st = self._states.get(key)
            if self._active and st is not None and alive(st.window):
                self._icons(st.window, key)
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
            if not keep_sheet:
                sheet = w.styleSheet() or ""
                if BEGIN in sheet:
                    w.setStyleSheet(strip_block(sheet))
            w.setPalette(st.palette)
            if self._fusion:
                sync_inactive(w)
        except RuntimeError:
            pass


class _WindowFilter(QObject):
    """Event filter on ONE restyled window (never application-wide)."""

    def __init__(self, styler, w, key):
        super().__init__()
        self._styler = styler
        self._key = key
        w.destroyed.connect(self._gone)

    def _gone(self, *_):
        self._styler.forget(self._key)

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        try:
            t = event.type()
            if t == QEvent.Type.StyleChange:
                QTimer.singleShot(0, lambda k=self._key: self._styler.restyle_if_needed(k))
            elif t == QEvent.Type.Show:
                QTimer.singleShot(0, lambda k=self._key: self._styler._late_pass(k))
        except Exception:  # noqa: BLE001 - an event filter must never raise
            pass
        return False
