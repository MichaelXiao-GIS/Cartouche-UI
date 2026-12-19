"""Give each layout designer back exactly the window layout it had before Cartouche.

QGIS saves a designer's toolbar and panel layout (app/LayoutDesigner/state, one
key shared by every designer) in closeEvent, right after it emits
layoutDesignerWillBeClosed; its widget-state helper saves the window geometry
([Windows] QgsLayoutDesignerBase/geometry) even earlier, on the Close event.
Cartouche changes that layout twice: the ribbon takes a toolbar row at the top, and
the designer's Cartouche stylesheet makes panel title bars taller. Taking both away
again makes Qt share the height out with integer rounding, a few pixels off what
QGIS had (Stage 2 designer-ribbon verification).

So this keeper notes the layout before Cartouche touches a designer ("before"), and
again right after Cartouche's changes are in ("settled"). When the designer closes
(its Close event, which comes before both of QGIS's saves; layoutDesignerWillBeClosed
as a fallback), or Cartouche is switched off, it takes the ribbon away, then the
styling, and, if nothing has changed in between, puts "before" back exactly.

"Nothing has changed" ignores what is not the user's layout: which tab of a panel
group is in front (put back as the user left it), and the ribbon's own collapse
button. If the user did change the layout (moved or resized a panel, resized the
window, turned a toolbar on), their change stands and Qt shares out the ribbon's
height as it would for any toolbar row taken away.

The keeper is connected to QGIS's designer signals before the window styler and
the ribbon (to note "before") and once more after them (to note "settled"); the
window styler asks it to note a designer it reaches by another path first.
"""

import traceback

from qgis.core import Qgis, QgsMessageLog
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QByteArray, QEvent, QObject, QSize, QTimer
from qgis.PyQt.QtWidgets import QDockWidget

from . import diag

RESIZE_GRACE_MS = 800  # macOS may still size a new window right after show()
SHORT_WINDOW = 480  # keep in step with designer_ribbon.SHORT_WINDOW


def _alive(obj) -> bool:
    return obj is not None and not sip.isdeleted(obj)


def _key(w) -> int:
    return int(sip.unwrapinstance(w))


def _layout_now(win):
    if win.layout() is not None:
        win.layout().activate()
    return bytes(win.saveState())


def _front_docks(win):
    """The dock in front of each tabbed panel group (the others are covered)."""
    front = []
    for d in win.findChildren(QDockWidget):
        try:
            if d.parentWidget() is None or d.isFloating() or not win.tabifiedDockWidgets(d):
                continue
            if not d.visibleRegion().isEmpty():
                front.append(d)
        except RuntimeError:
            continue
    return front


def _bring_to_front(docks):
    for d in docks:
        try:
            if _alive(d) and not d.isHidden():
                d.raise_()
        except RuntimeError:
            continue


class _Record:
    __slots__ = ("window", "before", "settled", "settled_size", "settled_front", "settled_collapsed", "close_watch")

    def __init__(self, window, before):
        self.window = window  # strong reference: QGIS designers are C++ objects
        self.before = before
        self.settled = None
        self.settled_size = None
        self.settled_front = []
        self.settled_collapsed = None
        self.close_watch = None


class _CloseWatch(QObject):
    """Hands the designer back on its Close event: before QGIS's widget-state helper
    saves the geometry (an event filter installed later runs earlier) and before
    closeEvent saves the panel layout."""

    def __init__(self, keeper, win):
        super().__init__()
        self._keeper = keeper
        self._win = win

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        try:
            if obj is self._win and event.type() == QEvent.Type.Close:
                self._keeper.hand_back(self._win)
        except Exception:  # noqa: BLE001 - never raise into Qt
            QgsMessageLog.logMessage(f"Designer hand-back on close failed:\n{traceback.format_exc()}", "Cartouche UI", Qgis.MessageLevel.Warning)
        return False


class DesignerLayoutKeeper(QObject):
    def __init__(self, iface, ribbons, styler):
        """ribbons, styler: callables returning the live DesignerRibbons /
        WindowStyler (or None), looked up when a designer is handed back."""
        super().__init__()
        self.iface = iface
        self._ribbons = ribbons
        self._styler = styler
        self._records = {}
        self._active = False
        self._late = False

    # ---- connections -------------------------------------------------------------
    def start(self):
        """Connect first: note "before" for every designer, open or to come."""
        self._active = True
        self.iface.layoutDesignerOpened.connect(self._opened)
        self.iface.layoutDesignerWillBeClosed.connect(self._closing)
        for d in self._open_designers():
            self._opened(d)

    def connect_late(self):
        """Connect last, once the styler and the ribbon are connected: note "settled"."""
        self._late = True
        self.iface.layoutDesignerOpened.connect(self._settle_designer)
        for d in self._open_designers():
            self._settle_designer(d)

    def disconnect_signals(self):
        self._active = False
        pairs = [(self.iface.layoutDesignerOpened, self._opened), (self.iface.layoutDesignerWillBeClosed, self._closing)]
        if self._late:
            pairs.append((self.iface.layoutDesignerOpened, self._settle_designer))
        for sig, slot in pairs:
            try:
                sig.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        for rec in list(self._records.values()):
            self._unwatch(rec)

    def _open_designers(self):
        try:
            return list(self.iface.openLayoutDesigners())
        except Exception:  # noqa: BLE001
            return []

    def hand_back_all(self):
        """Cartouche is switched off: every open designer gets its layout back."""
        for key in list(self._records):
            rec = self._records.get(key)
            if rec is not None and _alive(rec.window):
                self.hand_back(rec.window)
        self._records.clear()

    # ---- noting ------------------------------------------------------------------------
    def note_window(self, win):
        """Note "before" for a designer window now, if not noted yet (the window
        styler calls this before it styles a designer it reached on its own)."""
        if not self._active or not _alive(win):
            return
        key = _key(win)
        if key in self._records:
            return
        rec = _Record(win, _layout_now(win))
        self._records[key] = rec
        win.destroyed.connect(lambda *_, k=key: self._records.pop(k, None))
        watch = _CloseWatch(self, win)
        win.installEventFilter(watch)
        rec.close_watch = watch

    def _opened(self, designer):
        try:
            if self._active and designer is not None:
                self.note_window(designer.window())
        except Exception:  # noqa: BLE001 - never break opening a layout
            QgsMessageLog.logMessage(f"Could not note the designer layout:\n{traceback.format_exc()}", "Cartouche UI", Qgis.MessageLevel.Warning)

    def _settle_designer(self, designer):
        try:
            if self._active and designer is not None and _alive(designer.window()):
                win = designer.window()
                self._settle(_key(win))
                # macOS can still size a new window just after show(): if only that
                # happened, note "settled" again
                QTimer.singleShot(RESIZE_GRACE_MS, lambda k=_key(win): self._resettle_if_resized(k))
        except Exception:  # noqa: BLE001
            pass

    def _settle(self, key):
        rec = self._records.get(key)
        if rec is None or not _alive(rec.window):
            return
        win = rec.window
        rec.settled = _layout_now(win)
        rec.settled_size = QSize(win.width(), win.height())
        rec.settled_front = _front_docks(win)
        ribbon = self._ribbon(win)
        rec.settled_collapsed = ribbon.is_collapsed() if ribbon is not None else None

    def _resettle_if_resized(self, key):
        try:
            rec = self._records.get(key)
            if rec is not None and _alive(rec.window) and rec.settled_size is not None and rec.window.size() != rec.settled_size:
                self._settle(key)
        except Exception:  # noqa: BLE001 - runs from a timer
            pass

    def _closing(self, designer):
        # fallback: inside the designer's closeEvent, right before QGIS saves its layout
        try:
            if designer is not None and _alive(designer.window()):
                self.hand_back(designer.window())
        except Exception:  # noqa: BLE001
            QgsMessageLog.logMessage(f"Could not restore the designer layout:\n{traceback.format_exc()}", "Cartouche UI", Qgis.MessageLevel.Warning)

    def _ribbon(self, win):
        ribbons = self._ribbons()
        return ribbons.ribbon_for(win) if ribbons is not None else None

    def _unwatch(self, rec):
        watch, rec.close_watch = rec.close_watch, None
        if watch is not None:
            if _alive(rec.window):
                rec.window.removeEventFilter(watch)
            watch.deleteLater()

    # ---- the hand-back -----------------------------------------------------------
    def hand_back(self, win):
        rec = self._records.pop(_key(win), None)
        trace = [("start", win.height())]
        if rec is not None:
            self._unwatch(rec)
        ribbon = self._ribbon(win)
        front_at_close = _front_docks(win)
        unchanged = False
        if ribbon is not None:
            ribbon.save_preferences()  # before the collapse is put back below
        if rec is not None and rec.settled is not None:
            # compare with the ribbon and the panel tabs as they settled: neither is
            # a change to the user's layout
            if ribbon is not None and rec.settled_collapsed is not None and ribbon.is_collapsed() != rec.settled_collapsed:
                if rec.settled_collapsed or win.height() >= SHORT_WINDOW:  # never grow a short window
                    ribbon.set_collapsed_quietly(rec.settled_collapsed)
            _bring_to_front(rec.settled_front)
            unchanged = _layout_now(win) == rec.settled
            trace.append(("normalised", win.height()))
        styler = self._styler()
        for step in (lambda: ribbon is not None and self._ribbons().detach_window(win), lambda: styler is not None and styler.release(win)):
            try:
                step()
            except Exception:  # noqa: BLE001 - one failing step must not keep the rest
                QgsMessageLog.logMessage(f"Designer hand-back step failed:\n{traceback.format_exc()}", "Cartouche UI", Qgis.MessageLevel.Warning)
        if not _alive(win):
            return
        trace.append(("detached+released", win.height()))
        if unchanged:
            win.restoreState(QByteArray(rec.before))
            trace.append(("restored", win.height()))
        _bring_to_front(front_at_close)  # the panel tabs as the user left them
        if win.layout() is not None:
            win.layout().activate()
        trace.append(("end", win.height()))
        diag.note(f"[designer] layout handed back ({'exact' if unchanged else 'as changed by the user'}); heights {trace}")
