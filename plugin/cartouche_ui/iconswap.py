"""Show Cartouche's icons in place of QGIS's classic ones, presentation-only.

How an icon is recognised: QGIS builds its icons from files in its compiled
resources (":/images/themes/default/<name>"), either through
QgsApplication.getThemeIcon() or from .ui files. Qt records that source path in
the icon, and QDataStream serialisation exposes it (research/06 section 5), so
any icon can be traced back to its QGIS name without asking QGIS for icons (which
would fill QGIS's icon cache). Icons that are not QGIS theme icons (legend
symbols, plugin icons, user actions, previews) have no such name and are never
touched.

Three tiers, all reversible:
* objects  - QAction and button icons are replaced with setIcon; the original is
             kept and put back on undo, unless QGIS has set another icon since.
* views    - item views that use Qt's plain delegate (the Browser, the
             Processing Toolbox, dialog sidebars) get a Cartouche delegate that
             swaps the icon only while painting; the model is never changed.
* menus    - context menus QGIS builds on demand are converted as they open.
"""

import json
import os
import re

from qgis.PyQt import sip
from qgis.PyQt.QtCore import QByteArray, QDataStream, QIODevice, QObject, QRect, QRectF, Qt, QTimer
from qgis.PyQt.QtGui import QAction, QColor, QIcon, QPainter
from qgis.PyQt.QtWidgets import QAbstractButton, QAbstractItemView, QListView, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QToolButton

RESOURCE = ":/images/themes/default/"
MAP_FILE = os.path.join(os.path.dirname(__file__), "icon_map.json")



def set_icon(obj, icon):
    """obj.setIcon(icon), keeping a disable QGIS set on a tool button itself: an action's
    icon change makes each QToolButton showing it as its default action copy the action's
    enabled state (QToolButton::actionEvent -> setDefaultAction), which would re-enable
    the snapping buttons QGIS greys out while snapping is off (review cues-1)."""
    held = []
    if isinstance(obj, QAction):
        try:
            held = [o for o in obj.associatedObjects()
                    if isinstance(o, QToolButton) and o.defaultAction() is obj and o.testAttribute(Qt.WidgetAttribute.WA_ForceDisabled)]
        except (AttributeError, RuntimeError):
            held = []
    obj.setIcon(icon)
    for o in held:
        o.setEnabled(False)

def alive(obj) -> bool:
    try:
        return obj is not None and not sip.isdeleted(obj)
    except (TypeError, RuntimeError):
        return False


def source_paths(icon: QIcon):
    """File paths Qt recorded for an SVG-engine icon (empty for other engines)."""
    ba = QByteArray()
    out = QDataStream(ba, QIODevice.OpenModeFlag.WriteOnly)
    out << icon
    rd = QDataStream(ba, QIODevice.OpenModeFlag.ReadOnly)
    try:
        if rd.readQString() != "svg":
            return []
        n = rd.readUInt32()
        paths = []
        for _ in range(min(n, 16)):
            rd.readInt32()  # mode << 4 | state
            paths.append(rd.readQString())
        return paths
    except Exception:  # noqa: BLE001 - unknown payload: leave the icon alone
        return []


def qgis_names(icon: QIcon) -> set:
    """Every QGIS theme image an icon is built from."""
    if icon is None or icon.isNull():
        return set()
    return {p[len(RESOURCE):].lstrip("/") for p in source_paths(icon) if p.startswith(RESOURCE)}


def qgis_name(icon: QIcon):
    """'mActionZoomIn.svg', 'propertyicons/symbology.svg', ... or None. None also
    for icons built from several QGIS images, one per state (a lock button that
    shows locked when off and unlocked when on): a single Cartouche drawing would
    hide the state, so such icons are left as QGIS made them (review F2)."""
    names = qgis_names(icon)
    return next(iter(names)) if len(names) == 1 else None


def load_map() -> dict:
    try:
        with open(MAP_FILE, encoding="utf-8") as fh:
            return {k: v for k, v in json.load(fh).items() if isinstance(k, str) and isinstance(v, str)}
    except (OSError, ValueError):
        return {}


class IconSwapper(QObject):
    def __init__(self, provider, mapping=None):
        super().__init__()
        self._provider = provider
        self._map = mapping if mapping is not None else load_map()
        self._by_key = {}  # cacheKey -> Cartouche QIcon or None
        self._ours = set()  # cacheKeys of Cartouche icons handed out
        self._objects = {}  # id -> (obj, original QIcon, cartouche cacheKey, kind)
        self._watched = {}  # id -> (action, slot): QGIS actions whose icon we follow
        self._pending = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(0)
        self._timer.timeout.connect(self._flush)
        self._delegates = []  # (view, original delegate, ours)
        self._stopped = False
        # (selected, selected in a background window, hover) colours for QGIS's
        # options sidebars shrunk to icons only; None leaves them to the stylesheet
        self.sidebar_colors = None
        # True: only paints icon-only sidebars and swaps no icon ("Modern icons" off
        # while dialogs are restyled; review sidebar-fix-gated-by-modern-icons)
        self.sidebar_only = False
        self._key_by_ck = {}  # cacheKey of a QGIS icon -> Cartouche key
        self._orig_by_ours = {}  # cacheKey of a Cartouche icon -> a QGIS icon it replaced

    # ---- lookup ----------------------------------------------------------
    def cartouche_for(self, icon: QIcon):
        if icon is None or icon.isNull():
            return None
        ck = icon.cacheKey()
        if ck in self._ours:
            return None
        if ck in self._by_key:
            return self._by_key[ck]
        if len(self._by_key) > 20000:  # views that build a new icon per paint
            self._by_key.clear()
        if icon.availableSizes():
            # pixmap icons (PNGs, previews, GDAL's provider rows that are rebuilt on
            # every paint) never carry a QGIS theme SVG path: skip the serialisation
            self._by_key[ck] = None
            return None
        name = qgis_name(icon)
        key = self._map.get(name) if name else None
        ours = self._provider.icon(key) if key else None
        if ours is not None and ours.isNull():
            ours = None
        if ours is not None:
            self._ours.add(ours.cacheKey())
            self._key_by_ck[ck] = key
            self._orig_by_ours.setdefault(ours.cacheKey(), QIcon(icon))
        self._by_key[ck] = ours
        return ours

    def on_fill(self, icon: QIcon):
        """The on-accent variant of the Cartouche icon that replaces icon, or None."""
        key = self.key_for(icon)
        if key is None or not hasattr(self._provider, "icon_on_fill"):
            return None
        ours = self._provider.icon_on_fill(key)
        if ours is None or ours.isNull():
            return None
        self._ours.add(ours.cacheKey())
        return ours

    def key_for(self, icon: QIcon):
        """The Cartouche key for a QGIS icon cartouche_for() has seen, or None."""
        return self._key_by_ck.get(icon.cacheKey()) if icon is not None else None

    def is_ours(self, icon: QIcon) -> bool:
        return icon is not None and icon.cacheKey() in self._ours

    # ---- objects (actions, buttons) ----------------------------------------
    def swap(self, obj) -> bool:
        """Give one QAction or QAbstractButton its Cartouche icon. True if changed."""
        if self._stopped or not alive(obj) or id(obj) in self._objects and self.is_ours(obj.icon()):
            return False
        if isinstance(obj, QAbstractButton) and getattr(obj, "defaultAction", None) and obj.defaultAction() is not None:
            return False  # its action carries the icon
        current = obj.icon()
        ours = self.cartouche_for(current)
        if ours is None:
            return False
        self._objects[id(obj)] = (obj, QIcon(current), ours.cacheKey())
        set_icon(obj, ours)
        if isinstance(obj, QAction) and id(obj) not in self._watched:
            # QGIS re-assigns some icons at runtime (Add Feature on layer change,
            # status bar buttons, ...): follow it
            def slot(o=obj, me=self):
                # connected to a QGIS action: must never raise (at QGIS shutdown an
                # exception here aborts the process)
                try:
                    me._queue(o)
                except Exception:  # noqa: BLE001
                    pass

            obj.changed.connect(slot)
            self._watched[id(obj)] = (obj, slot)
        return True

    def swap_all(self, objects) -> int:
        n = 0
        for obj in objects:
            try:
                n += self.swap(obj)
            except RuntimeError:  # deleted while iterating
                continue
        return n

    def _queue(self, obj):
        if not self._stopped and alive(obj) and alive(self._timer):
            self._pending[id(obj)] = obj
            self._timer.start()

    def _flush(self):
        if self._stopped:
            return
        pending, self._pending = self._pending, {}
        for obj in pending.values():
            if alive(obj) and not self.is_ours(obj.icon()):
                self.swap(obj)

    def restore(self, obj):
        rec = self._objects.pop(id(obj), None)
        if rec is None:
            return
        o, original, ours_key = rec
        if alive(o) and o.icon().cacheKey() == ours_key:
            set_icon(o, original)

    def sweep(self, root):
        """Put QGIS's icon back on any object under root that still shows a Cartouche
        icon without a record: QGIS sometimes copies one object's current icon to
        another (3D view editing tools, Feature Action), review F5."""
        if not alive(root):
            return
        try:
            objs = list(root.findChildren(QAction)) + list(root.findChildren(QAbstractButton))
        except RuntimeError:
            return
        for o in objs:
            try:
                if o.objectName().startswith("Cartouche"):
                    continue  # a ribbon button: its Cartouche icon is its own
                ck = o.icon().cacheKey()
                if ck in self._ours and ck in self._orig_by_ours:
                    if isinstance(o, QAbstractButton) and getattr(o, "defaultAction", None) and o.defaultAction() is not None:
                        continue
                    set_icon(o, self._orig_by_ours[ck])
            except RuntimeError:
                continue

    def restore_all(self):
        # order matters: disconnect first, so restoring an icon (which emits
        # QAction.changed) cannot queue a re-swap after teardown
        self._stopped = True
        for obj, slot in self._watched.values():
            try:
                if alive(obj):
                    obj.changed.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        self._watched.clear()
        if alive(self._timer):
            self._timer.stop()
        self._pending.clear()
        for rec in list(self._objects.values()):
            o, original, ours_key = rec
            try:
                if alive(o) and o.icon().cacheKey() == ours_key:
                    set_icon(o, original)
            except RuntimeError:
                pass
        self._objects.clear()

    # ---- item views ------------------------------------------------------
    def decorate_view(self, view) -> bool:
        """Install the icon delegate on a view that uses Qt's plain delegate."""
        if not alive(view) or not isinstance(view, QAbstractItemView):
            return False
        if self.sidebar_only and view.objectName() != SIDEBAR:
            return False
        current = view.itemDelegate()
        if current is None or current.metaObject().className() != "QStyledItemDelegate":
            return False  # QGIS's own delegates draw more than icons: never replace them
        if any(v is view for v, _, _ in self._delegates):
            return False
        ours = IconDelegate(self, view)
        if view.objectName() == SIDEBAR and self.sidebar_colors:
            ours.set_sidebar_colors(*self.sidebar_colors)
        view.setItemDelegate(ours)
        self._delegates.append((view, current, ours))
        view.viewport().update()
        return True

    def undecorate_view(self, view):
        keep = []
        for v, original, ours in self._delegates:
            if v is view:
                self._remove_delegate(v, original, ours)
            else:
                keep.append((v, original, ours))
        self._delegates = keep

    @staticmethod
    def _remove_delegate(view, original, ours):
        try:
            if alive(view) and alive(original) and view.itemDelegate() is ours:
                view.setItemDelegate(original)
                view.viewport().update()
        except RuntimeError:
            pass
        if alive(ours):
            ours.deleteLater()

    def undecorate_all(self):
        for v, original, ours in self._delegates:
            self._remove_delegate(v, original, ours)
        self._delegates = []

    # ---- on-demand menus ---------------------------------------------------
    def convert_menu(self, menu, _root=None):
        """Context menus are rebuilt on every right-click: swap as they open.
        Actions the menu owns die with it and are swapped in place; any other
        action (a plugin's, a QGIS one) goes through swap(), which records it and
        puts QGIS's icon back on teardown (review L3)."""
        if self._stopped or not alive(menu):
            return
        root = _root or menu
        for act in menu.actions():
            try:
                owner = QObject.parent(act)
                owned = False
                while owner is not None:
                    if owner is root:
                        owned = True
                        break
                    owner = QObject.parent(owner)
                if owned:
                    ours = self.cartouche_for(act.icon())
                    if ours is not None:
                        set_icon(act, ours)
                else:
                    self.swap(act)
                sub = act.menu()
                if sub is not None and sub is not menu:
                    self.convert_menu(sub, root)
            except RuntimeError:
                continue

    def stop(self):
        self._stopped = True
        self.undecorate_all()
        self.restore_all()


SIDEBAR = "mOptionsListWidget"  # QgsOptionsDialogBase's page list (Data Source Manager, Layer Properties)

_RGBA = re.compile(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)")


def token_color(value) -> QColor:
    """A colour token ('#rrggbb', '#rrggbbaa' or the stylesheet form 'rgba(r,g,b,a)'
    with a in 0..1) as a QColor. QColor itself rejects the rgba() form and would
    paint it opaque black (review sidebar-hover-black). Invalid -> invalid QColor."""
    if isinstance(value, QColor):
        return QColor(value)
    text = str(value or "").strip()
    m = _RGBA.fullmatch(text)
    if m:
        r, g, b = (max(0, min(255, round(float(x)))) for x in m.group(1, 2, 3))
        a = m.group(4)
        return QColor(r, g, b, 255 if a is None else max(0, min(255, round(float(a) * 255))))
    return QColor(text)


class IconDelegate(QStyledItemDelegate):
    """Qt's plain delegate, except that QGIS theme icons are painted as Cartouche's.
    On a selected row of the active window (an accent band) the icon is drawn in
    the on-accent colour, as macOS source lists do (review F6).

    In a QGIS options sidebar that QGIS has shrunk to icons only, each row is still
    laid out as wide as its hidden label (135 px in the Data Source Manager, whose
    list is 40 px wide), so the stylesheet's highlight was cut off at the right and
    the icon sat off-centre. There the delegate draws a square highlight centred in
    the visible width, and the icon centred in it."""

    GAP = 4  # px from the list's edges, as the stylesheet's item margin
    RADIUS = 6

    def __init__(self, swapper, parent):
        super().__init__(parent)
        self._swapper = swapper
        self._sidebar = None

    def set_sidebar_colors(self, selected, selected_inactive, hover):
        self._sidebar = (token_color(selected), token_color(selected_inactive), token_color(hover))

    def _icon_only(self, view) -> bool:
        # QGIS's own rule (QgsOptionsDialogBase::updateOptionsListVerticalTabs): the
        # list shows icons only when it is at most the icon width + 32 px wide
        return isinstance(view, QListView) and view.width() <= view.iconSize().width() + 32

    def paint(self, painter, option, index):  # noqa: D401 - Qt override
        try:
            view = self.parent()
            if self._sidebar is not None and alive(view) and self._icon_only(view):
                self._paint_icon_only(painter, option, index, view)
                return
        except Exception:  # noqa: BLE001 - fall back to the normal painting
            pass
        super().paint(painter, option, index)

    def _paint_icon_only(self, painter, option, index, view):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)  # Cartouche's icon, on-accent when selected
        # Whole pixels, with the icon exactly in the middle of its square: QGIS makes
        # the list the icon width + 9 px (+ 22 with a scroll bar), an odd margin that
        # centred with fractions put the icon half a pixel off (review
        # sidebar-icon-offcentre-rounding). Padding up to 4 px, at least 2 px outside.
        icon_size = view.iconSize()
        icon = max(icon_size.width(), 1)
        width = view.viewport().width()
        rect = option.rect
        pad = max(0, min(4, (width - icon - 4) // 2, (rect.height() - icon - 2) // 2))
        side = icon + 2 * pad
        x0 = (width - side) // 2
        y0 = rect.y() + (rect.height() - side) // 2
        pill = QRectF(x0, y0, side, side)
        state = opt.state
        selected = bool(state & QStyle.StateFlag.State_Selected)
        active = bool(state & QStyle.StateFlag.State_Active)
        fill = None
        if selected:
            fill = self._sidebar[0] if active else self._sidebar[1]
        elif state & QStyle.StateFlag.State_MouseOver:
            fill = self._sidebar[2]
        painter.save()
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            if fill is not None and fill.isValid():
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(fill)
                painter.drawRoundedRect(pill, self.RADIUS, self.RADIUS)
            enabled = bool(state & QStyle.StateFlag.State_Enabled)
            target = QRect(x0 + pad, y0 + pad, icon, icon_size.height())
            opt.icon.paint(painter, target, Qt.AlignmentFlag.AlignCenter, QIcon.Mode.Normal if enabled else QIcon.Mode.Disabled, QIcon.State.Off)
        finally:
            painter.restore()

    def initStyleOption(self, option, index):  # noqa: N802 - Qt override
        super().initStyleOption(option, index)
        try:
            icon = option.icon
            if icon is not None and not icon.isNull():
                ours = self._swapper.cartouche_for(icon)
                if ours is not None:
                    state = option.state
                    if state & QStyle.StateFlag.State_Selected and state & QStyle.StateFlag.State_Active:
                        on_fill = self._swapper.on_fill(icon)
                        if on_fill is not None:
                            ours = on_fill
                    option.icon = ours
        except Exception:  # noqa: BLE001 - painting must never raise
            pass
