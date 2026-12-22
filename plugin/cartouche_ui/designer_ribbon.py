"""The Cartouche ribbon in the Print Layout and report designer.

Design: research/15-designer-ribbon-spec.md (what goes where), research/14 (how
the designer works), research/16 (how the Stage 1 ribbon is reused) and
research/17 (verification). In short:

* one ribbon per open designer, built from designer_spec.DESIGNER_TABS with the
  Stage 1 widgets (RibbonButton, MenuButton, ToolsButton, RibbonGroup, pages);
* every control triggers QGIS's own QAction or opens QGIS's own menu;
* QGIS's designer toolbars the ribbon fully covers are hidden, never removed;
  one that still holds something the ribbon cannot show stays visible;
* no trace: QGIS saves the designer's window layout (app/LayoutDesigner/state,
  shared by all designers) in closeEvent, right after it emits
  layoutDesignerWillBeClosed. Cartouche undoes the ribbon in that signal, so QGIS
  saves exactly what it would without Cartouche. Switching Cartouche off and
  unloading it undo every open designer too (on QgsApplication.exit(), the
  designers are saved later, after plugins are unloaded).
"""

import traceback

from qgis.core import Qgis, QgsLayoutItemRegistry, QgsMessageLog
from qgis.gui import QgsGui
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QEvent, QObject, QSize, Qt, QTimer, pyqtSlot
from qgis.PyQt.QtGui import QAction, QIcon, QKeySequence, QStandardItemModel
from qgis.PyQt.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QMenu,
    QStackedWidget,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)

from . import designer_spec as spec
from . import diag, iconswap, qss, settings
from .qss_ui import DESIGNER
from .ribbon import SCROLL_BAND, Chrome, QuickButton, Resolver, RibbonButton, ToolsButton, _ActionWatcher, alive
from .tokens import current_metrics

TAG = "Cartouche UI"
BAR_NAME = "CartoucheDesignerRibbon"
# px: a designer this short starts with the ribbon collapsed. The expanded ribbon fits
# a designer from about 412 px without growing it (edge probe p3); QGIS's default size
# for a new profile (about 537 px) gets the expanded ribbon.
SHORT_WINDOW = 480


def _log(message, level=Qgis.MessageLevel.Info):
    diag.note(f"[designer] {message}")
    if level != Qgis.MessageLevel.Info:
        QgsMessageLog.logMessage(message, TAG, level)


def _key(w) -> int:
    return int(sip.unwrapinstance(w))


def _kind(designer) -> str:
    """'print' or 'report' (a designer never changes kind)."""
    try:
        from qgis.core import QgsMasterLayoutInterface

        t = designer.masterLayout().layoutType()
        # an IntEnum: str() gives "1" on Python 3.12, so compare the member
        return "report" if t == QgsMasterLayoutInterface.Type.Report else "print"
    except Exception:  # noqa: BLE001
        return "print"


# ---------------------------------------------------------------------------
class DesignerResolver(Resolver):
    """Resolver over one designer window, with the designer's unnamed objects."""

    def __init__(self, designer, win):
        self.iface = designer
        self.win = win
        self.hidden = frozenset()
        self._items = None

    # -- unnamed actions -----------------------------------------------------
    def _edit_menu(self):
        try:
            menu = self.iface.editMenu()
            if alive(menu):
                return menu
        except Exception:  # noqa: BLE001
            pass
        return self.win.findChild(QMenu, "menuEdit")

    def _by_standard_key(self, standard):
        menu = self._edit_menu()
        if menu is None:
            return None
        wanted = {k.toString() for k in QKeySequence.keyBindings(standard)}
        for act in menu.actions():
            if act.isSeparator() or act.objectName() or act.menu() is not None:
                continue
            primary = act.shortcut().toString()
            if primary and primary in wanted:
                return act
        return None

    def _clipboard(self, index):
        """Cut, Copy, Paste: the three unnamed actions right before Paste in Place
        (QGIS creates them in that order, cpp:735-755). Their shortcuts are not a
        safe key: QGIS registers only the primary key and users can rebind them."""
        menu = self._edit_menu()
        anchor = self.win.findChild(QAction, "mActionPasteInPlace")
        if menu is None or anchor is None:
            return None
        acts = [a for a in menu.actions() if not a.isSeparator()]
        if anchor not in acts:
            return None
        before = acts[: acts.index(anchor)]
        unnamed = [a for a in before[-3:] if not a.objectName()]
        return unnamed[index] if len(unnamed) == 3 else None

    def action(self, name: str):
        if name == "@undo":
            return self._by_standard_key(QKeySequence.StandardKey.Undo)
        if name == "@redo":
            return self._by_standard_key(QKeySequence.StandardKey.Redo)
        if name in ("@cut", "@copy", "@paste"):
            return self._clipboard(("@cut", "@copy", "@paste").index(name))
        return super().action(name)

    def menu(self, ref: str):
        if ref == "@dynamicText":
            return self._dynamic_text_menu()
        return super().menu(ref)

    # -- add-item tools (QgsLayoutItemGuiRegistry) ------------------------------
    def _registry_actions(self):
        """[(metadata id, metadata, QAction)] for the designer's add-item actions."""
        if self._items is not None:
            return self._items
        registry = QgsGui.layoutItemGuiRegistry()
        found = []
        seen = set()
        for act in self.win.findChildren(QAction):
            data = act.data()
            if not isinstance(data, int) or isinstance(data, bool) or id(act) in seen:
                continue
            md = registry.itemMetadata(data)
            if md is None:
                continue  # QGIS leaves stale actions behind when a type is removed
            seen.add(id(act))
            found.append((data, md, act))
        found.sort(key=lambda t: t[0])
        self._items = found
        return found

    def item_action(self, key: str):
        rule = spec.DESIGNER_ITEM_TOOLS.get(key)
        if not rule:
            return None
        wanted_type = getattr(QgsLayoutItemRegistry.ItemType, rule["type"], None)
        if wanted_type is None:
            wanted_type = getattr(QgsLayoutItemRegistry, rule["type"], None)
        if wanted_type is None:
            return None
        matches = []
        for _id, md, act in self._registry_actions():
            try:
                if int(md.type()) != int(wanted_type) or (md.groupId() or "") != rule["group"]:
                    continue
            except (TypeError, ValueError):
                continue
            matches.append((md, act))
        for md, act in matches:  # the registry's icon, never the action's (Stage 2 swaps those)
            if rule["icon"] in iconswap.qgis_names(md.creationIcon()):
                return act
        nth = rule.get("nth", 0)
        return matches[nth][1] if len(matches) > nth else None

    def item_group(self, group_id: str):
        return [act for _id, md, act in self._registry_actions() if (md.groupId() or "") == group_id]

    def _dynamic_text_menu(self):
        item_menu = self.win.findChild(QMenu, "mItemMenu")
        label = self.item_action("label")
        if item_menu is None:
            return None
        acts = item_menu.actions()
        start = acts.index(label) + 1 if label in acts else 0
        for act in acts[start:]:
            if act.menu() is not None and not act.menu().objectName():
                return act.menu()
        return None

    def atlas_combo(self):
        tb = self.win.findChild(QToolBar, "mAtlasToolbar")
        if tb is None:
            return None, None
        for act in tb.actions():
            if isinstance(act, QWidgetAction):
                w = tb.widgetForAction(act)
                if isinstance(w, QComboBox):
                    return w, act
        return None, None


# ---------------------------------------------------------------------------
class AtlasPageStandIn(QComboBox):
    """A second view of QGIS's atlas page list (the same model), for the ribbon.

    A pick or a typed page is handed to QGIS's own combo box exactly as if the
    user had typed it there (its line edit, then editingFinished), so QGIS's own
    code seeks the atlas. QGIS updates its combo with signals blocked, so this
    follows the atlas's own signals instead (research/15 7.2, research/17)."""

    def __init__(self, source: QComboBox, atlas, parent=None):
        super().__init__(parent)
        self.setObjectName("CartoucheAtlasPage")
        self._source = source
        self._atlas = atlas
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setModel(source.model())  # QGIS keeps owning its model
        self.setMinimumContentsLength(14)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.activated.connect(self._picked)
        # QGIS's own box commits on its line edit's editingFinished (Return and focus-out,
        # page names too): do the same (review parity-3 / qtsafety-6)
        self.lineEdit().editingFinished.connect(self._typed)
        self._hooks = []
        for sig in (getattr(atlas, "featureChanged", None), getattr(atlas, "numberFeaturesChanged", None), getattr(atlas, "toggled", None)):
            if sig is not None:
                sig.connect(self._queue_sync)
                self._hooks.append(sig)
        source.installEventFilter(self)
        self._sync()

    def _forward(self, text):
        src = self._source
        if not alive(src) or src.lineEdit() is None:
            return
        src.lineEdit().setText(text)
        src.lineEdit().editingFinished.emit()
        # QGIS resets its box with signals blocked when it rejects the text, and no
        # atlas signal follows: show whatever QGIS's box shows now
        self._queue_sync()

    def _picked(self, index):
        try:
            if index >= 0:
                self._forward(self.itemText(index))
        except Exception:  # noqa: BLE001 - a slot must never raise
            pass

    def _typed(self):
        try:
            self._forward(self.currentText())
        except Exception:  # noqa: BLE001
            pass

    def _queue_sync(self, *_):
        if alive(self):
            QTimer.singleShot(0, self._sync_safe)

    def _sync_safe(self):
        try:
            self._sync()
        except Exception:  # noqa: BLE001
            pass

    def _sync(self):
        src = self._source
        if not alive(self) or not alive(src):
            return
        self.blockSignals(True)
        try:
            self.setCurrentIndex(src.currentIndex())
            self.setEditText(src.currentText())
            self.setEnabled(src.isEnabled())
        finally:
            self.blockSignals(False)

    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        try:
            if obj is self._source and event.type() == QEvent.Type.EnabledChange:
                self._queue_sync()
        except Exception:  # noqa: BLE001
            pass
        return False

    def detach(self):
        for sig in self._hooks:
            try:
                sig.disconnect(self._queue_sync)
            except (TypeError, RuntimeError):
                pass
        self._hooks = []
        if alive(self._source):
            self._source.removeEventFilter(self)
        if alive(self):
            self.setModel(QStandardItemModel(self))  # never touch QGIS's model again


# ---------------------------------------------------------------------------
class DesignerChrome(Chrome):
    """The ribbon of one designer: pill, tabs, quick access in the tab row, pages.
    No title row: the designer keeps its native title bar."""

    keep_band = True  # designers are often narrow: the band is always there

    def __init__(self, designer, icons, kind: str, parent=None):
        QWidget.__init__(self, parent)
        self.setObjectName("CartoucheChrome")
        self.iface = designer
        self.icons = icons
        self.kind = kind
        self.win = designer.window()
        self.resolver = DesignerResolver(designer, self.win)
        self.pages = {}
        self.mirrors = []
        self._collapsed = False
        self.title_row = None
        self.atlas_standin = None
        self._quick = {}  # ref -> QuickButton (undo/redo are re-created by QGIS)
        self._quick_room = True  # the tab row has room for them (see _fit_tab_row)
        self.covered_extra = set()

        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.tab_row = QWidget(self)
        self.tab_row.setObjectName("CartoucheTabRow")
        self.tab_row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.metrics = current_metrics()
        self.tab_row.setFixedHeight(self.metrics.tab_row_h + 6)
        tabs = QHBoxLayout(self.tab_row)
        tabs.setContentsMargins(8, 4, 8, 0)
        tabs.setSpacing(2)
        self.project_button = QToolButton(self.tab_row)
        self.project_button.setObjectName("CartoucheProjectButton")
        self.project_button.setText(spec.DESIGNER_PILL["label"].get(kind, "Layout"))
        self.project_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.project_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        pill_menu = self.resolver.menu(spec.DESIGNER_PILL["menu"])
        if pill_menu is not None:
            self.project_button.setMenu(pill_menu)
        tabs.addWidget(self.project_button)
        tabs.addSpacing(6)
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)
        self._tab_layout = tabs
        self.tab_buttons = {}

        self.stack = QStackedWidget(self)
        self.stack.setObjectName("CartoucheRibbon")
        self.stack.setFixedHeight(self.metrics.ribbon_h + SCROLL_BAND)
        v.addWidget(self.tab_row)
        v.addWidget(self.stack)
        self.bottom_rule = QFrame(self)
        self.bottom_rule.setObjectName("CartoucheRibbonRule")
        self.bottom_rule.setFixedHeight(1)
        v.addWidget(self.bottom_rule)

        self._build_tabs()
        tabs.addStretch(1)
        self._build_quick_access(tabs)
        self.collapse_button = QToolButton(self.tab_row)
        self.collapse_button.setObjectName("CartoucheCollapseButton")
        self.collapse_button.setAutoRaise(True)
        self.collapse_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.collapse_button.clicked.connect(lambda: self.set_collapsed(not self._collapsed))
        tabs.addWidget(self.collapse_button)
        self._update_collapse_icon()
        self.stack.currentChanged.connect(self._on_page_changed)
        first = next(iter(self.tab_buttons.values()), None)
        if first is not None:
            first.setChecked(True)
        self.tab_row.installEventFilter(self)

    def settle_height(self):
        """The ribbon's height for every tab, once, before it is shown. After that it stays:
        a change of height moves the panels, and the designer's layout is handed back to
        QGIS exactly only if nothing moved after it settled (DesignerLayoutKeeper)."""
        for page in self.pages.values():
            page.need_h = page.widget().minimumSizeHint().height()
        self._apply_height()

    @pyqtSlot()
    def _fit_height(self):
        pass  # see settle_height

    # ---- a narrow designer -------------------------------------------------------
    def eventFilter(self, obj, event):  # noqa: N802 - Qt override
        try:
            if obj is self.tab_row and event.type() == QEvent.Type.Resize:
                self._fit_tab_row()
        except Exception:  # noqa: BLE001
            pass
        return super().eventFilter(obj, event)

    def _fit_tab_row(self):
        """In a narrow designer (QGIS's default size for a new profile is about 550 pt
        wide) the tab names would be cut short. The quick-access buttons give way
        first: Save, Undo and Redo stay in the menu bar, with their shortcuts."""
        lay = self._tab_layout
        m = lay.contentsMargins()
        fixed = [self.project_button, *self.tab_buttons.values(), self.collapse_button]
        need = m.left() + m.right() + 6 + sum(w.sizeHint().width() for w in fixed) + lay.spacing() * len(fixed)
        quick = [b for b in self._quick.values() if alive(b)]
        need_quick = sum(b.sizeHint().width() + lay.spacing() for b in quick)
        room = self.tab_row.width() >= need + need_quick
        if room != self._quick_room:
            self._quick_room = room
            self.rebind_quick()

    # ---- hooks -----------------------------------------------------------------
    def _tabs(self):
        out = []
        for tab in spec.DESIGNER_TABS:
            if tab.get("only", self.kind) != self.kind:
                continue
            groups = [g for g in tab["groups"] if g.get("only", self.kind) == self.kind]
            out.append({**tab, "groups": groups})
        return out

    def _label(self, name):
        return spec.DESIGNER_LABELS.get(name)

    def _icon_key(self, name):
        return spec.DESIGNER_ICONS.get(name, name)

    def _is_lazy(self, ref):
        return ref in spec.DESIGNER_LAZY_MENUS

    def _icon_for(self, key: str):
        if not key:
            return QIcon()
        if not self.icons.has(key):
            key = spec.DESIGNER_ICON_FALLBACKS.get(key, key)
        return self.icons.icon(key)

    def _build_extra(self, kind, item, group, page) -> bool:
        if kind == "additem":
            key = item[1]
            size = item[2] if len(item) > 2 else "small"
            act = self.resolver.item_action(key)
            if act is None:
                return True
            icon = self._icon_for(spec.DESIGNER_ICONS.get(f"item:{key}"))
            group.add(RibbonButton(act, size, icon, spec.DESIGNER_LABELS.get(f"item:{key}"), group), size)
            return True
        if kind == "itemgroup":
            gid, label, icon_key = item[1], item[2], item[3]
            size = item[4] if len(item) > 4 else "small"
            acts = self.resolver.item_group(gid)
            if not acts:
                return True
            group_icon = self._icon_for(icon_key)
            icons = {a: group_icon for a in acts}  # a tool without a drawing of its own
            for key, rule in spec.DESIGNER_ITEM_TOOLS.items():
                if rule["group"] == gid:
                    act = self.resolver.item_action(key)
                    if act is not None:
                        icons[act] = self._icon_for(spec.DESIGNER_ICONS.get(f"item:{key}"))
            btn = ToolsButton(acts, label, icons, size, group)
            group.add(btn, size)
            self.covered_extra.update(acts)
            return True
        if kind == "combo" and item[1] == "@atlasPage":
            combo, wa = self.resolver.atlas_combo()
            if combo is None or combo.lineEdit() is None:
                return True
            try:
                atlas = self.iface.masterLayout().atlas()
            except Exception:  # noqa: BLE001
                atlas = None
            if atlas is None:
                return True
            standin = AtlasPageStandIn(combo, atlas, group)
            host = QWidget(group)
            lay = QVBoxLayout(host)
            lay.setContentsMargins(0, 1, 0, 1)  # with two buttons above it, as tall as a large button
            lay.addWidget(standin)
            host.setObjectName("CartoucheSmallButton")  # sized like a small button
            group.add(host, "small")
            self.atlas_standin = standin
            self.covered_extra.add(wa)
            return True
        return False

    # ---- quick access (right end of the tab row) -----------------------------
    def _build_quick_access(self, layout):
        for ref in spec.DESIGNER_QUICK_ACCESS:
            act = self.resolver.action(ref)
            btn = QuickButton(act if act is not None else QAction(self), self._icon_for(spec.DESIGNER_ICONS.get(ref)), self.tab_row)
            btn.setVisible(act is not None and self._quick_room)
            layout.addWidget(btn)
            self._quick[ref] = btn

    def rebind_quick(self):
        """QGIS deletes and re-creates Undo/Redo on every setCurrentLayout()."""
        for ref, btn in self._quick.items():
            if not alive(btn):
                continue
            act = self.resolver.action(ref)
            if act is not None and btn.defaultAction() is not act:
                btn.setDefaultAction(act)
                if btn._icon is not None:
                    btn.setIcon(btn._icon)
            btn.setVisible(act is not None and self._quick_room)

    def quick_actions(self):
        return [b.defaultAction() for b in self._quick.values() if alive(b) and alive(b.defaultAction())]

    def keep_shortcuts(self, actions):
        """Not needed in the designer: every designer action with a shortcut is also
        in the designer's menu bar, which keeps it working (research/14)."""
        return

    def builtin_actions(self):
        acts = set(super().builtin_actions())
        for page in self.pages.values():
            for g in page.groups:
                for b in g.buttons:
                    if isinstance(b, QToolButton):
                        acts.update(a for a in b.actions() if alive(a) and not a.isSeparator())
        acts.update(a for a in self.covered_extra if alive(a))
        return acts

    def teardown(self):
        if self.atlas_standin is not None:
            self.atlas_standin.detach()
        super().teardown()  # mirrors detached, QGIS menus handed back (never deleted)
        for page in self.pages.values():
            for g in page.groups:
                for b in g.buttons:
                    if isinstance(b, QToolButton) and isinstance(b.menu(), QMenu) and not isinstance(b, ToolsButton):
                        b.setMenu(None)  # e.g. QGIS's atlas export menu


# ---------------------------------------------------------------------------
class _DesignerRibbon:
    """The ribbon of one designer window, and how to take it away again."""

    def __init__(self, manager, designer):
        self.manager = manager
        self.designer = designer
        self.win = designer.window()
        self.key = _key(self.win)
        self.undo = []  # callables, run in reverse
        self.chrome = None
        self.bar = None
        self.size_before = None
        self.size_after = None
        self.user_collapse = False  # the user collapsed or expanded the ribbon here
        self._normalising = False
        self._prefs_saved = False

    def attach(self, palette, icons, css):
        win = self.win
        kind = _kind(self.designer)
        self.size_before = QSize(win.width(), win.height())
        chrome = DesignerChrome(self.designer, icons, kind)
        bar = QToolBar("Cartouche Ribbon", win)
        bar.setObjectName(BAR_NAME)
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.setAllowedAreas(Qt.ToolBarArea.TopToolBarArea)
        bar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        bar.toggleViewAction().setVisible(False)
        bar.setStyleSheet(css)
        bar.addWidget(chrome)
        # never let the ribbon widen the designer: QGIS saves the window geometry
        bar.setMinimumWidth(1)
        chrome.setMinimumWidth(1)
        self.chrome, self.bar = chrome, bar

        # The state the user left it in, set before the bar is shown: showing a bar
        # on a visible window lays the window out at once, and an expanded ribbon could
        # grow a short window, whose geometry QGIS saves (review lifecycle-window-growth).
        # The tab first: selecting a tab expands a collapsed ribbon (review qtsafety-1).
        chrome.select_tab(settings.get("designer_last_tab"))
        if settings.get("designer_ribbon_collapsed") or win.height() < SHORT_WINDOW:
            chrome.set_collapsed(True)
        chrome.collapsedChanged.connect(self._collapse_changed)

        top = [tb for tb in win.findChildren(QToolBar) if QObject.parent(tb) is win and tb is not bar and not tb.isHidden() and win.toolBarArea(tb) == Qt.ToolBarArea.TopToolBarArea]
        top.sort(key=lambda tb: (tb.geometry().top(), tb.geometry().left()))
        first = top[0] if top else None
        if first is not None:
            win.insertToolBar(first, bar)
            win.insertToolBarBreak(first)
        else:
            win.addToolBar(Qt.ToolBarArea.TopToolBarArea, bar)

        def remove_bar(win=win, bar=bar, chrome=chrome, first=first):
            for step in (chrome.teardown,):
                try:
                    step()
                except Exception:  # noqa: BLE001
                    _log(f"Designer ribbon cleanup step failed:\n{traceback.format_exc()}", Qgis.MessageLevel.Warning)
            if first is not None and alive(first) and win.toolBarBreak(first):
                win.removeToolBarBreak(first)
            if alive(bar):
                win.removeToolBar(bar)
                bar.hide()
                bar.setParent(None)
                bar.deleteLater()

        chrome.settle_height()
        self._hide_toolbars(kind)  # before the bar shows, for the same reason
        self._watch_undo()
        # Undone in reverse: the preferences first, then the ribbon goes, and only then
        # QGIS's toolbars come back. With both on screen at once a short window must
        # grow to fit them, and it would keep that height (edge probe p3).
        self.undo.append(remove_bar)
        self.undo.append(self.save_preferences)
        bar.show()
        self.size_after = QSize(win.width(), win.height())

    # ---- the user's ribbon preferences -----------------------------------------------
    def _collapse_changed(self, _collapsed):
        try:  # a Cartouche signal, but it runs inside Qt's event handling
            if self._normalising:
                return
            self.user_collapse = True
            win = self.win
            # the window may grow with the ribbon (a short window): follow, so detach
            # can still give the height back (review qtsafety-4)
            if alive(win) and self.size_after is not None and win.size() == self.size_after:
                if win.layout() is not None:
                    win.layout().activate()
                self.size_after = QSize(win.width(), win.height())
        except Exception:  # noqa: BLE001
            pass

    def save_preferences(self):
        """Remember the tab, and the collapsed state if the user chose it (an automatic
        collapse for a short window is not a preference: review qtsafety-5)."""
        chrome = self.chrome
        if self._prefs_saved or chrome is None or not alive(chrome):
            return
        self._prefs_saved = True
        for tab_id, btn in chrome.tab_buttons.items():
            if btn.isChecked():
                settings.set("designer_last_tab", tab_id)
        if self.user_collapse:
            settings.set("designer_ribbon_collapsed", chrome.is_collapsed())

    def is_collapsed(self):
        return self.chrome is not None and alive(self.chrome) and self.chrome.is_collapsed()

    def set_collapsed_quietly(self, collapsed):
        """Put the ribbon in a given collapsed state without it counting as the user's
        choice (DesignerLayoutKeeper compares layouts with the ribbon as it settled)."""
        if self.chrome is None or not alive(self.chrome) or self.chrome.is_collapsed() == collapsed:
            return
        self._normalising = True
        try:
            self.chrome.set_collapsed(collapsed)
            if alive(self.win) and self.win.layout() is not None:
                self.win.layout().activate()
        finally:
            self._normalising = False

    # ---- toolbars ----------------------------------------------------------------
    def _covered(self, tb, act, covered):
        if act in covered:
            return True
        if isinstance(act, QWidgetAction):
            w = tb.widgetForAction(act)
            if isinstance(w, QToolButton):
                inner = [a for a in w.actions() if not a.isSeparator()]
                if w.menu() is not None:
                    inner += [a for a in w.menu().actions() if not a.isSeparator()]
                # every action it offers, its default one included (setDefaultAction
                # adds it to actions()): a covered default alone is not enough (review parity-4)
                return bool(inner) and all(a in covered for a in inner)
        return False

    def _hide_toolbars(self, kind):
        win, chrome = self.win, self.chrome
        covered = chrome.builtin_actions()
        user_shown = settings.get_set("designer_shown_toolbars")
        for name in spec.DESIGNER_REPLACED_TOOLBARS:
            tb = win.findChild(QToolBar, name)
            if tb is None or QObject.parent(tb) is not win or tb.isHidden():
                continue  # QGIS hid it itself (Atlas in reports, Report in layouts)
            if name in user_shown:
                continue  # the user turned it back on in a designer: their choice wins
            if name == "mAtlasToolbar" and chrome.atlas_standin is None:
                continue  # its page selector has no home in the ribbon: it stays
            extras = [a for a in tb.actions() if not a.isSeparator() and not self._covered(tb, a, covered)]
            if extras:
                _log(f"Keeping designer toolbar {name}: the ribbon does not offer {[a.objectName() or a.text() for a in extras]}")
                continue
            self._hide(tb)

    def _hide(self, tb):
        win, name = self.win, tb.objectName()
        tb.hide()
        toggle = tb.toggleViewAction()
        # the user's choice for this toolbar in this window only: a toggle in another
        # designer must not keep this one hidden (review parity-1 / qtsafety-2)
        touched = [False]

        def user_toggled(checked, name=name):
            try:  # a slot on a QGIS action: never raise into Qt
                touched[0] = True
                shown = settings.get_set("designer_shown_toolbars")
                (shown.add if checked else shown.discard)(name)
                settings.set_set("designer_shown_toolbars", shown)
            except Exception:  # noqa: BLE001
                pass

        toggle.triggered.connect(user_toggled)
        watcher = _ActionWatcher(lambda tb=tb: self._recheck(tb))
        tb.installEventFilter(watcher)

        def undo(tb=tb, toggle=toggle, watcher=watcher):
            try:
                toggle.triggered.disconnect(user_toggled)
            except (TypeError, RuntimeError):
                pass
            if alive(tb):
                tb.removeEventFilter(watcher)
            watcher.deleteLater()
            if touched[0]:
                return  # left as the user set it in this window
            if alive(tb) and QObject.parent(tb) is win and win.toolBarArea(tb) != Qt.ToolBarArea.NoToolBarArea:
                tb.show()

        self.undo.append(undo)

    def _recheck(self, tb):
        """A plugin added something to a toolbar the ribbon hid: show it again if
        the ribbon does not offer it."""
        try:
            if not alive(tb) or not tb.isHidden() or not alive(self.chrome):
                return
            # QGIS re-creates Undo/Redo on mLayoutToolbar (every report section edit):
            # rebind first, or the new actions would look like something unoffered
            self.chrome.rebind_quick()
            covered = self.chrome.builtin_actions()
            if any(not a.isSeparator() and not self._covered(tb, a, covered) for a in tb.actions()):
                tb.show()
        except Exception:  # noqa: BLE001 - runs from a timer
            pass

    def _watch_undo(self):
        tb = self.win.findChild(QToolBar, "mLayoutToolbar")
        if tb is None:
            return
        chrome = self.chrome

        def rebind():
            try:
                if alive(chrome):
                    chrome.rebind_quick()
            except Exception:  # noqa: BLE001
                pass

        watcher = _ActionWatcher(rebind)
        tb.installEventFilter(watcher)

        def undo(tb=tb, watcher=watcher):
            if alive(tb):
                tb.removeEventFilter(watcher)
            watcher.deleteLater()

        self.undo.append(undo)

    # ---- undo ----------------------------------------------------------------------
    def detach(self):
        win = self.win
        if self.chrome is not None and alive(self.chrome):
            try:
                self.chrome.collapsedChanged.disconnect(self._collapse_changed)
            except (TypeError, RuntimeError):
                pass
        for fn in reversed(self.undo):
            try:
                fn()
            except Exception:  # noqa: BLE001 - one failing step must not keep the rest
                _log(f"Designer ribbon undo step failed:\n{traceback.format_exc()}", Qgis.MessageLevel.Warning)
        self.undo = []
        if not alive(win):
            return
        diag.note(f"[designer] detach: size_before={self.size_before} size_after={self.size_after} now={win.size()}")
        try:
            # settle first: the window's minimum size still counts the ribbon until the
            # layout runs, and would clamp the resize below (review qtsafety-4)
            if win.layout() is not None:
                win.layout().activate()
            # give back the height the ribbon took, if the user did not resize since
            if self.size_after is not None and self.size_before is not None and win.size() == self.size_after and self.size_after != self.size_before:
                win.resize(self.size_before)
            # settle the layout now: QGIS saves dock sizes right after this
            if win.layout() is not None:
                win.layout().activate()
        except RuntimeError:
            pass


# ---------------------------------------------------------------------------
class DesignerRibbons(QObject):
    """One ribbon per open designer, attached on open and removed before QGIS
    saves the designer's layout."""

    def __init__(self, iface):
        super().__init__()
        self.iface = iface
        self._ribbons = {}
        self._failed = set()  # designers whose ribbon could not be built
        self.on_failed = None  # callback(window): the window styler re-tints it
        self._active = False
        self._palette = None
        self._icons = None
        self._css = ""

    def start(self, palette, icons, glyphs):
        self._palette, self._icons = palette, icons
        css = qss.build(palette, current_metrics(), root=DESIGNER, themed=True, g=glyphs)
        self._css = css.replace("QToolBar#CartoucheRibbonBar", f"QToolBar#{BAR_NAME}")
        self._active = True
        self.iface.layoutDesignerOpened.connect(self._opened)
        self.iface.layoutDesignerWillBeClosed.connect(self._closing)
        try:
            designers = list(self.iface.openLayoutDesigners())
        except Exception:  # noqa: BLE001
            designers = []
        for d in designers:
            self._opened(d)

    def stop(self):
        if not self._active:
            return
        self._active = False
        for sig, slot in ((self.iface.layoutDesignerOpened, self._opened), (self.iface.layoutDesignerWillBeClosed, self._closing)):
            try:
                sig.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        for key in list(self._ribbons):
            self._detach_key(key)

    def _opened(self, designer):
        try:
            if not self._active or designer is None:
                return
            win = designer.window()
            if not alive(win):
                return
            key = _key(win)
            if key in self._ribbons:
                return
            ribbon = _DesignerRibbon(self, designer)
            self._ribbons[key] = ribbon
            win.destroyed.connect(lambda *_, k=key: self._ribbons.pop(k, None))
            ribbon.attach(self._palette, self._icons, self._css)
            _log(f"ribbon attached ({_kind(designer)} designer)")
        except Exception:  # noqa: BLE001 - never break opening a layout
            _log(f"Could not build the designer ribbon:\n{traceback.format_exc()}", Qgis.MessageLevel.Warning)
            try:
                win = designer.window()
                self._detach_key(_key(win))
                self._failed.add(_key(win))
                win.destroyed.connect(lambda *_, k=_key(win): self._failed.discard(k))
                if self.on_failed is not None:
                    self.on_failed(win)  # its title bar takes the toolbars' grey, not the ribbon's
            except Exception:  # noqa: BLE001
                pass

    def _closing(self, designer):
        # runs inside the designer's closeEvent, right before QGIS saves its layout
        try:
            if designer is not None and alive(designer.window()):
                self._detach_key(_key(designer.window()))
        except Exception:  # noqa: BLE001
            _log(f"Designer ribbon removal failed:\n{traceback.format_exc()}", Qgis.MessageLevel.Warning)

    def _detach_key(self, key):
        ribbon = self._ribbons.pop(key, None)
        if ribbon is not None:
            ribbon.detach()

    def expects_ribbon(self, win) -> bool:
        """True while win has its ribbon, or is about to get it (a designer being
        opened: the window styler runs before the ribbon attaches)."""
        if not self._active or not alive(win):
            return False
        key = _key(win)
        return key in self._ribbons or key not in self._failed

    def detach_window(self, win):
        """Take the ribbon off win now (DesignerLayoutKeeper calls this at close)."""
        if alive(win):
            self._detach_key(_key(win))

    def ribbon_for(self, win):
        return self._ribbons.get(_key(win)) if alive(win) else None
