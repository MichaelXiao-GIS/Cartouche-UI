"""Stage 2 stylesheet rules: panels, menus, dialogs (research/08-stage2-design.md).

Three builders, all from design tokens:

* panels(p, m, g, root)  - dock widgets of the main window (title bars, panel
  toolbars, trees, search fields, tabbed docks, scroll bars). Appended to the
  main window's stylesheet, anchored at `QgisApp > QDockWidget` and repeated for
  floating tab groups (`QgisApp > QDockWidgetGroupWindow > QDockWidget`).
* menus(p, g, scope)     - pop-up menus, combo pop-ups and tooltips. The menu bar
  is native (NSMenu) and never affected.
* window(p, m, g)        - dialogs and other QGIS windows. Set on each window's
  own stylesheet (see windows.py), so it is closer than QGIS's main-window
  sheet and wins, and never reaches a window Cartouche did not choose.

Controls in dialogs (Stage 3, research3): see controls() and fields(). Deliberately
NOT styled (verified hazards, research/07, 10, 12, 13 and research3):
* text fields, spin boxes and editable combo boxes in a window that holds a
  Processing form: a stylesheet border hides Processing's yellow invalid-value
  cue (a palette change); elsewhere they get a border-only rule (fields()).
* tool buttons other than the known "..." buttons (controls()): QGIS's swatch,
  data-defined and placeholder-icon buttons draw themselves.
* `color` on combos, fields and spin boxes, `::item` rules on combos, and
  palette(...) references for cue colours (they resolve against the application
  palette, qstylesheetstyle.cpp:885).
* `color` or `background` on non-selected `::item` rules: they would erase the
  colours QGIS models carry (faded hidden layers, conditional formatting).
* font sizes in dialogs, and icon-size / font on any rule that can match an
  action's parent (it would change native menu-bar icon sizes).
"""

import re

from .tokens import Palette


def _u(g, name):
    """url() for a glyph; None when it is unavailable."""
    if not g or name not in g:
        return None
    return f'url("{g[name]}")'


def _img(prop, g, name):
    """'prop: url(...);' or '' when the glyph is missing: a declared 'none' would
    make Qt draw nothing at all (check boxes, branch arrows, dock buttons would
    vanish), while leaving the declaration out lets Fusion draw its own (review C2)."""
    url = _u(g, name)
    return f"{prop}: {url};" if url else ""


def _inner_edge() -> str:
    """The sidebar's edge that faces the content: right, or left in right-to-left
    languages (Arabic, Hebrew, Persian), where Qt mirrors layouts but not
    stylesheet borders (review C6)."""
    try:
        from qgis.PyQt.QtCore import Qt
        from qgis.PyQt.QtWidgets import QApplication

        if QApplication.layoutDirection() == Qt.LayoutDirection.RightToLeft:
            return "left"
    except Exception:  # noqa: BLE001
        pass
    return "right"


def _far_edge() -> str:
    """The trailing edge (right, or left in right-to-left languages). Qt mirrors a
    subcontrol's position and offsets, but not padding, border sides or corner radii
    (review layout-rtl-ellipsis-menu-overlap)."""
    return "left" if _inner_edge() == "left" else "right"


def _titlebar_icons(g) -> str:
    names = ("hdr-close-muted", "hdr-close-ink", "hdr-float-muted", "hdr-float-ink")
    if not all(_u(g, n) for n in names):
        return ""  # Qt's own title-bar buttons
    return (
        f"titlebar-close-icon: {_u(g, names[0])} normal, {_u(g, names[1])} active;\n"
        f"    titlebar-normal-icon: {_u(g, names[2])} normal, {_u(g, names[3])} active;"
    )


def _join(templates, roots):
    return ",\n".join(t.format(d=d) for d in roots for t in templates)


def panels(p: Palette, m, g, root: str) -> str:
    docks = (f"{root} > QDockWidget", f"{root} > QDockWidgetGroupWindow > QDockWidget")
    tabbars = (f"{root} > QTabBar", f"{root} > QDockWidgetGroupWindow > QTabBar")
    b = m.font_pt_base
    title_pt = round(b - 2, 1)
    row_pt = round(b - 1, 1)

    def j(*templates):
        return _join(templates, docks)

    def jt(*templates):
        return _join(templates, tabbars)

    return f"""
/* ---------- panels (dock widgets): header ------------------------------------ */
{j("{d}")} {{
    {_titlebar_icons(g)}
    font-size: {title_pt}pt;  /* paints only the title: Qt does not cascade stylesheet fonts */
    font-weight: 600;
    color: {p.text};
}}
{j("{d}::title")} {{
    background: {p.panel};
    color: {p.text2};
    text-align: left;
    padding: 7px 6px 7px 10px;
    border: none;
}}
{j("{d}::close-button", "{d}::float-button")} {{
    border: none;
    background: transparent;
    border-radius: 5px;
    min-width: 20px;
    min-height: 20px;
    padding: 0px;
    icon-size: 20px;  /* Fusion draws the glyph at 5/8: a 12 px box */
}}
{j("{d}::close-button:hover", "{d}::float-button:hover")} {{
    background: {p.hover};
}}
{j("{d}::close-button:pressed", "{d}::float-button:pressed")} {{
    background: {p.pressed};
}}
{j("{d} > QWidget")} {{
    background: {p.panel};
}}

/* ---------- panels: toolbars ------------------------------------------------- */
{j("{d} QToolBar")} {{
    background: {p.panel};
    border: none;
    border-bottom: 1px solid {p.hairline};
    padding: 2px 6px;
    spacing: 2px;
}}
{j("{d} QToolBar::separator")} {{
    background: {p.hairline};
    width: 1px;
    height: 1px;
    margin: 5px 3px;
}}
{j("{d} QToolBar QToolButton")} {{
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 3px;
    background: transparent;
}}
{j("{d} QToolBar QToolButton:hover")} {{
    background: {p.hover};
}}
{j("{d} QToolBar QToolButton:pressed")} {{
    background: {p.pressed};
}}
{j("{d} QToolBar QToolButton:checked")} {{
    background: {p.checked};
    border-color: {p.checked_border};
}}
{j('{d} QToolBar QToolButton[popupMode="2"]')} {{
    padding-right: 10px;
}}
{j('{d} QToolBar QToolButton[popupMode="2"]::menu-indicator')} {{
    {_img("image", g, "menu-chevron")}
    subcontrol-origin: padding;
    subcontrol-position: bottom right;
    width: 8px;
    height: 8px;
    right: 1px;
    bottom: 1px;
}}
{j('{d} QToolBar QToolButton[popupMode="1"]')} {{
    padding-right: 13px;
}}
{j('{d} QToolBar QToolButton[popupMode="1"]::menu-button')} {{
    border: none;
    width: 11px;
}}
{j('{d} QToolBar QToolButton[popupMode="1"]::menu-arrow')} {{
    {_img("image", g, "menu-chevron")}
    width: 8px;
    height: 8px;
}}

/* ---------- panels: trees -------------------------------------------------- */
{j("{d} QTreeView", "{d} QListView")} {{
    background: {p.panel};
    color: {p.text};  /* view level only: item colours from QGIS models still apply */
    border: none;
    outline: 0;
    show-decoration-selected: 1;
    selection-background-color: {p.accent_fill};
    selection-color: {p.on_accent_fill};
}}
{j("{d} QTreeView")} {{
    font-size: {row_pt}pt;
}}
{j("{d} QTreeView::item")} {{
    min-height: 24px;  /* never height: legend rows with large symbols must grow */
    padding: 0px 4px 0px 2px;
    /* no border/background here: either makes Qt paint the item panel itself and
       erases colours QGIS models carry (Processing's relief classes, plugin rows) */
}}
{j("{d} QTreeView::item:hover", "{d} QTreeView::branch:hover")} {{
    background: {p.hover};
}}
/* the current layer decides what many commands act on: a full-width band */
{j("{d} QTreeView::item:selected:active", "{d} QTreeView::branch:selected:active", "{d} QListView::item:selected:active")} {{
    background: {p.accent_fill};
    color: {p.on_accent_fill};
}}
{j("{d} QTreeView::item:selected:!active", "{d} QTreeView::branch:selected:!active", "{d} QListView::item:selected:!active")} {{
    background: {p.accent_soft};
    color: {p.text};
}}
{j("{d} QTreeView::branch:has-children:closed")} {{
    {_img("image", g, "branch-closed")}
    border-image: none;
}}
{j("{d} QTreeView::branch:has-children:open")} {{
    {_img("image", g, "branch-open")}
    border-image: none;
}}
{j("{d} QTreeView::branch:has-children:closed:selected:active")} {{
    {_img("image", g, "branch-closed-on")}
}}
{j("{d} QTreeView::branch:has-children:open:selected:active")} {{
    {_img("image", g, "branch-open-on")}
}}
{_indicators(g, docks, "QTreeView")}

/* ---------- panels: search fields ------------------------------------------ */
{_search_fields(p, docks)}

/* ---------- panels: the Layer Styling icon strip (QGIS's dark sidebar rule) ---- */
{j("{d} QFrame#mOptionsListFrame")} {{
    background: {p.sidebar};
    border: none;
    border-{_inner_edge()}: 1px solid {p.hairline};
}}
{j("{d} QListWidget#mOptionsListWidget")} {{
    background: transparent;
    border: none;
    outline: 0;
}}
{j("{d} QListWidget#mOptionsListWidget::item")} {{
    color: {p.text};
    padding: 2px;
    margin: 1px 2px;
    border-radius: 6px;
}}
{j("{d} QListWidget#mOptionsListWidget::item:hover")} {{
    background: {p.hover};
}}
{j("{d} QListWidget#mOptionsListWidget::item:selected")} {{
    background: {p.accent_fill};
    color: {p.on_accent_fill};
    padding: 2px;
}}

/* ---------- panels: scroll bars -------------------------------------------- */
{_scrollbars(p, docks)}

/* ---------- tabbed panels: a segmented control ------------------------------ */
{jt("{d}")} {{
    background: transparent;
    border: none;
    /* the font goes on the bar, not on ::tab: Qt measures tab widths with the
       bar's font, so a ::tab font makes every label elide ("Ite...") */
    font-size: {title_pt}pt;
    font-weight: 500;
}}
{jt("{d}::tab")} {{
    color: {p.text2};
    background: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 3px 10px;
    margin: 4px 1px;
}}
{jt("{d}::tab:hover")} {{
    color: {p.text};
    background: {p.hover};
}}
{jt("{d}::tab:selected")} {{
    color: {p.text};
    background: {p.seg_selected};
    border: 1px solid {p.hairline};  /* full shorthand: wins over a dialog tab underline */
}}
"""


def _search_fields(p: Palette, scopes) -> str:
    """The panels' search fields: a pill. Also part of each dock's own sheet (dock()),
    which is closer than the main window's and would otherwise draw them as fields."""
    def sel(suffix=""):
        return ",\n".join(f'{s} QgsFilterLineEdit[showSearchIcon="true"]{suffix}'.strip() for s in scopes)

    return f"""
{sel()} {{
    background: {p.hover};
    color: {p.text};
    border: 2px solid transparent;
    border-radius: 12px;
    padding: 2px 7px;
    selection-background-color: {p.accent_fill};
    selection-color: {p.on_accent_fill};
}}
{sel(":focus")} {{
    background: {p.field};
    border: 2px solid {p.accent};
}}
"""


def _indicators(g, scopes, view="QAbstractItemView") -> str:
    """Check boxes inside item views (layer visibility and other check roles)."""

    def sel(suffix):
        return ",\n".join(f"{s} {view}::indicator{suffix}" for s in scopes)

    return f"""
{sel("")} {{
    width: 14px;
    height: 14px;
}}
{sel(":unchecked")} {{ {_img("image", g, "check-off")} }}
{sel(":checked")} {{ {_img("image", g, "check-on")} }}
{sel(":indeterminate")} {{ {_img("image", g, "check-mixed")} }}
{sel(":unchecked:disabled")} {{ {_img("image", g, "check-off-disabled")} }}
{sel(":checked:disabled")} {{ {_img("image", g, "check-on-disabled")} }}
{sel(":indeterminate:disabled")} {{ {_img("image", g, "check-mixed-disabled")} }}
/* the symbol-layer tree hides its partly-checked state on purpose (its own sheet
   draws nothing there): no glyph either */
{",".join(f"{s} QTreeView#layersTree::indicator:indeterminate".strip() for s in scopes)} {{
    image: none;
}}
{sel(":unchecked:selected:active")} {{ {_img("image", g, "check-off-inv")} }}
{sel(":checked:selected:active")} {{ {_img("image", g, "check-on-inv")} }}
{sel(":indeterminate:selected:active")} {{ {_img("image", g, "check-mixed-inv")} }}
"""


def _scrollbars(p: Palette, scopes) -> str:
    def sel(*parts):
        return ",\n".join(f"{s} {part}".strip() for s in scopes for part in parts)

    return f"""
{sel("QScrollBar:vertical")} {{
    background: transparent;
    width: 10px;
    margin: 0px;
    border: none;
}}
{sel("QScrollBar:horizontal")} {{
    background: transparent;
    height: 10px;
    margin: 0px;
    border: none;
}}
{sel("QScrollBar::handle:vertical")} {{
    background: {p.scroll_thumb};
    min-height: 28px;
    border-radius: 3px;
    margin: 2px;
}}
{sel("QScrollBar::handle:horizontal")} {{
    background: {p.scroll_thumb};
    min-width: 28px;
    border-radius: 3px;
    margin: 2px;
}}
{sel("QScrollBar::handle:vertical:hover", "QScrollBar::handle:horizontal:hover")} {{
    background: {p.scroll_thumb_hover};
}}
{sel("QScrollBar::add-line", "QScrollBar::sub-line")} {{
    width: 0px;
    height: 0px;
    border: none;
    background: transparent;
}}
{sel("QScrollBar::add-page", "QScrollBar::sub-page")} {{
    background: transparent;
}}
"""


def menubar(p: Palette, root: str) -> str:
    """The menu bar of a QGIS main window where it is part of the window (Windows; on
    macOS it is the system's). It shares the chrome colour with the title bar and the
    ribbon's tab row; it stays shown and keyboard-driven (Alt, F10) as QGIS has it."""
    from .os_support import is_windows

    if not is_windows():
        return ""
    return f"""
/* ---------- the menu bar (in the window on Windows) -------------------------- */
{root} > QMenuBar {{
    background: {p.chrome};
    color: {p.text};
    border: none;
    padding: 1px 4px;
}}
{root} > QMenuBar::item {{
    background: transparent;
    padding: 4px 8px;
    border-radius: 5px;
}}
{root} > QMenuBar::item:selected {{
    background: {p.hover};
}}
{root} > QMenuBar::item:pressed {{
    background: {p.accent_fill};
    color: {p.on_accent_fill};
}}
{root} > QMenuBar::item:disabled {{
    color: {p.text3};
}}
"""


def menus(p: Palette, g, scope: str = "") -> str:
    """Pop-up menus, combo pop-ups and tooltips under `scope` ('' = the sheet's owner)."""
    s = f"{scope} " if scope else ""
    return f"""
/* ---------- menus (Qt-drawn pop-ups; the menu bar stays native) ------------- */
{s}QMenu {{
    background: {p.menu};
    color: {p.text};
    border: 1px solid {p.menu_border};
    padding: 5px 0px;
}}
{s}QMenu::item {{
    background: transparent;
    padding: 4px 28px 4px 8px;
    margin: 0px 5px;
    border-radius: 5px;
}}
{s}QMenu::item:selected {{
    background: {p.accent_fill};
    color: {p.on_accent_fill};
}}
{s}QMenu::item:disabled {{
    color: {p.text3};
    background: transparent;
}}
{s}QMenu::separator {{
    height: 1px;
    background: {p.hairline};
    margin: 5px 13px;
}}
{s}QMenu::icon {{
    padding-left: 6px;
}}
/* an item rule hides the checked state of items with icons: draw it here */
{s}QMenu::icon:checked {{
    background: {p.checked};
    border: 1px solid {p.checked_border};
    border-radius: 4px;
}}
{s}QMenu::indicator {{
    width: 10px;
    height: 10px;
    padding-left: 6px;
}}
{s}QMenu::indicator:non-exclusive:checked {{ {_img("image", g, "menu-check")} }}
{s}QMenu::indicator:non-exclusive:checked:selected {{ {_img("image", g, "menu-check-on")} }}
{s}QMenu::indicator:exclusive:checked {{ {_img("image", g, "menu-dot")} }}
{s}QMenu::indicator:exclusive:checked:selected {{ {_img("image", g, "menu-dot-on")} }}
{s}QMenu::right-arrow {{
    {_img("image", g, "submenu")}
    width: 10px;
    height: 10px;
    padding-right: 8px;
}}
{s}QComboBox QAbstractItemView {{
    background: {p.menu};
    color: {p.text};
    border: 1px solid {p.menu_border};
    border-radius: 0px;  /* not a dialog box (see boxes()) */
    padding: 0px;
    outline: 0;
    selection-background-color: {p.accent_fill};
    selection-color: {p.on_accent_fill};
}}
QToolTip {{
    background: {p.tooltip};
    color: {p.text};
    border: 1px solid {p.menu_border};
    padding: 3px 7px;
}}
"""


def boxes(p: Palette) -> str:
    """Lists, trees, tables and text areas in dialogs: a rounded frame instead of
    Fusion's square one. Only the frame: the background stays the view's own palette
    (QGIS's colour cues, alternate rows) and a view's own stylesheet still wins. Views
    QGIS made frameless stay frameless. QGIS's code editors (QScintilla: expression,
    SQL, HTML, Python) are included: they set no frame or sheet of their own, and
    their line-number margin and editing are unchanged. Graphics views (map and symbol
    previews) are another class and are not reached. A 1 px padding keeps the
    square viewport inside the 4 px corners and costs content-sized views no more
    than 2 px (QGIS sizes a few tables and one-line editors to their content); it
    also keeps the gutter between the border and a code editor's paper thin."""
    return f"""
/* ---------- boxes: rounded frames for lists, trees, tables and text areas ---- */
QAbstractItemView, QTextEdit, QPlainTextEdit, QsciScintillaBase {{
    border: 1px solid {p.hairline};
    border-radius: 4px;
    padding: 1px;
}}
QAbstractItemView:focus, QTextEdit:focus, QPlainTextEdit:focus, QsciScintillaBase:focus {{
    border: 1px solid {p.accent};
}}
QAbstractItemView[frameShape="NoFrame"], QTextEdit[frameShape="NoFrame"], QPlainTextEdit[frameShape="NoFrame"], QsciScintillaBase[frameShape="NoFrame"] {{
    border: none;
    border-radius: 0px;
    padding: 0px;
}}
/* a combo's pop-up list is a view too (NoFrame, and focused while open): keep the
   square outline menus() gives it */
QComboBox QAbstractItemView, QComboBox QAbstractItemView:focus, QComboBox QAbstractItemView[frameShape="NoFrame"] {{
    border: 1px solid {p.menu_border};
    border-radius: 0px;
    padding: 0px;
}}
"""


# ---------- "..." buttons ----------------------------------------------------------
# Only buttons Cartouche knows, by an exact-class selector (".QToolButton": no subclass,
# so never QgsColorButton, QgsPropertyOverrideButton or other self-painted buttons)
# anchored to their parent widget class or to an object name from QGIS's .ui files,
# always together with the "..." text. 132 .ui buttons carry "..." as a placeholder
# under an icon, and three sort buttons keep it under an arrow: those match nothing
# here. Inventory and probes: research3 (Stage 3), verified against QGIS 4.4 sources.
_ELLIPSIS = "\u2026"
_FILE_PARENTS = ("QgsFileWidget", "QgsAbstractFileContentSourceLineEdit", "FileDirectorySelector", "MultipleDirectorySelector")
_MORE_PARENTS = (
    "QgsProcessingMapLayerComboBox", "QgsProcessingEnumPanelWidget", "QgsProcessingFieldPanelWidget",
    "QgsProcessingRasterBandPanelWidget", "QgsProcessingMultipleLayerPanelWidget",
    "QgsProcessingPointCloudAttributePanelWidget", "QgsProcessingPointPanel", "QgsProcessingMatrixParameterPanel",
    "QgsProcessingMeshDatasetGroupsWidget", "QgsProcessingDxfLayersWidget", "QgsProcessingVectorTileWriterLayersWidget",
    "QgsProcessingAlignRasterLayersWidget", "QgsProcessingTileExtentMaxZoomParameterPanel",
    "QgsModelChildDependenciesWidget", "QgsMaskSourceSelectionWidget",
)
_FILE_NAMES = (
    "mButtonSetProjectHome", "mBrowseToolButton", "pbnSelectEditForm", "toolButtonNewDatabase", "btnCertPath",
    "btnImportFile", "btnPkiPathsKey", "btnPkiPathsCert", "btnPkiPkcs12Bundle", "btnCaFile", "mRootPathButton", "mFileToolButton",
)
_MORE_NAMES = (
    "mToolButtonConfigureSubstitutes", "mDirectSymbLeftToolBtn", "mDirectSymbRightToolBtn", "mStartMarkerToolButton",
    "mEndMarkerToolButton", "mOptionsToolButton", "mSchemeToolButton", "mButtonAdvanced",
)
_MORE_NAMES_3DOTS = ("mFilterToolButton", "mButtonLinkedMaps", "mCalloutPropertiesButton", "mTemporalToolButton")


def _ellipsis_selectors(kind: str):
    t = f'[text="{_ELLIPSIS}"]'
    if kind == "file":
        sels = [f"{a} > .QToolButton{t}" for a in _FILE_PARENTS]
        sels.append(f"QgsProcessingLayerOutputDestinationWidget > .QToolButton#mSelectButton{t}")
        sels += [f".QToolButton#{n}{t}" for n in _FILE_NAMES]
    else:
        sels = [f"{a} > .QToolButton{t}" for a in _MORE_PARENTS]
        sels += [f".QToolButton#{n}{t}" for n in _MORE_NAMES]
        sels += [f'.QToolButton#{n}[text="..."]' for n in _MORE_NAMES_3DOTS]
    return sels


def _sel(sels, suffix=""):
    return ",\n".join(f"{s}{suffix}" for s in sels)


def controls(p: Palette, g) -> str:
    """Pop-up buttons (non-editable combo boxes) and "..." buttons, in every restyled
    window. Safe for QGIS's state cues: Fusion draws non-editable combos with the
    Button role, so Processing's yellow (palette Base) never showed on them, and
    cues set through a widget's own stylesheet still win. No color (QGIS's palette
    and models colour the text), no min-width/min-height (not undone when the rule
    goes), no :hover (Qt then switches on mouse tracking for good, which removing
    the rule does not undo). [editable="false"] is decided when a combo is polished; the window styler
    repolishes a combo whose editability changes later. Each block is left out when
    its glyph is missing, so Fusion's own arrow stays (review C2)."""
    out = []
    if _u(g, "updown"):
        out.append(f"""
/* ---------- pop-up buttons: non-editable combo boxes ---------------------------- */
QComboBox[editable="false"] {{
    background: palette(base);
    border: 1px solid {p.field_border};
    border-radius: 6px;
    padding: 2px 4px 2px 7px;
    /* the pop-up rows are the combo's menu items, drawn with this rule: give them
       the accent current row (an ::item rule would add check marks and misalign) */
    selection-background-color: {p.accent_fill};
    selection-color: {p.on_accent_fill};
}}
QComboBox[editable="false"]:focus {{
    border-color: {p.accent};
}}
QComboBox[editable="false"]:disabled {{
    background: {p.window};
    border-color: {p.hairline};
}}
QComboBox[editable="false"]::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 16px;
    border: none;
    background: transparent;
}}
QComboBox[editable="false"]::down-arrow {{
    image: {_u(g, "updown")};
    width: 8px;
    height: 10px;
}}
QComboBox[editable="false"]::down-arrow:disabled {{
    {_img("image", g, "updown-disabled")}
}}
/* inside a table cell or tree row (Identify Results' format list, attribute-table
   editors) the cell is the box */
QAbstractItemView QComboBox[editable="false"] {{
    border: none;
    border-radius: 0px;
}}
""")
    every = _ellipsis_selectors("file") + _ellipsis_selectors("more")
    far = _far_edge()
    near = "left" if far == "right" else "right"
    out.append(f"""
/* ---------- "..." buttons: a rounded button with a centred glyph --------------- */
{_sel(every)} {{
    background: {p.button};
    border: 1px solid {p.field_border};
    border-radius: 6px;
    padding: 1px 5px;  /* never taller than the field beside it */
}}
{_sel(every, ":pressed")},
{_sel(every, ":open")} {{
    background: {p.button_pressed};
}}
{_sel(every, ":focus")} {{
    border-color: {p.accent};
}}
{_sel(every, ":disabled")} {{
    background: transparent;
    border-color: {p.hairline};
}}
""")
    for kind, glyph in (("file", "folder"), ("more", "dots")):
        sels = _ellipsis_selectors(kind)
        if _u(g, glyph):
            # the "..." text gives way to the glyph (the text stays for VoiceOver)
            out.append(f"""
{_sel(sels)} {{
    color: transparent;
    image: {_u(g, glyph)};
}}
{_sel(sels, ":disabled")} {{
    {_img("image", g, glyph + "-disabled")}
}}
""")
    if _u(g, "menu-chevron"):
        out.append(f"""
/* "..." buttons that open a menu keep a menu mark */
{_sel(every, '[popupMode="2"]')} {{
    padding-{far}: 14px;
}}
{_sel(every, "::menu-indicator")} {{
    image: {_u(g, "menu-chevron")};
    subcontrol-origin: padding;
    subcontrol-position: right center;
    width: 8px;
    height: 8px;
    right: 3px;
}}
{_sel(every, "::menu-indicator:disabled")} {{
    {_img("image", g, "menu-chevron-disabled")}
}}
/* split "..." buttons (SVG, image and texture sources): a menu half with a divider */
{_sel(every, '[popupMode="1"]')} {{
    padding-{far}: 15px;
}}
{_sel(every, "::menu-button")} {{
    subcontrol-origin: border;
    width: 14px;
    border: none;
    border-{near}: 1px solid {p.field_border};
    border-top-{far}-radius: 6px;
    border-bottom-{far}-radius: 6px;
    background: transparent;
}}
{_sel(every, "::menu-button:pressed")},
{_sel(every, "::menu-button:open")} {{
    background: {p.button_pressed};
}}
{_sel(every, "::menu-arrow")} {{
    image: {_u(g, "menu-chevron")};
    width: 8px;
    height: 8px;
}}
{_sel(every, "::menu-arrow:disabled")} {{
    {_img("image", g, "menu-chevron-disabled")}
}}
""")
    return "".join(out)


def fields(p: Palette, g) -> str:
    """Text fields, spin boxes and editable combo boxes: a rounded border only. Never
    in a window that holds a Processing form (QgsProcessingAlgorithmWidgetBase): any
    stylesheet border makes Qt paint a field's background from the application
    palette (qstylesheetstyle.cpp:885, 980-985), and Processing flags an invalid
    value by turning the field's own palette Base yellow. Every other QGIS cue on
    fields comes through a widget's own stylesheet (null values, expression errors,
    form constraints) or palette Text, and survives a border-only rule: no color here,
    and a background only where Qt would otherwise lose one (disabled fields, which
    it would paint with the active Base). Fields QGIS made frameless (read-only
    attribute forms, label-like fields) stay frameless: :no-frame follows setFrame at
    paint time. Embedded line edits (inside combos and spin boxes) draw nothing of
    their own; editors inside item views stay opaque, so the cell below never shows
    through. Spin boxes keep Fusion's size exactly (QgsSpinBox bakes its size hint
    into a minimum size in its constructor, which would outlive the rule)."""
    if not (_u(g, "spin-up") and _u(g, "spin-down") and _u(g, "menu-chevron")):
        return ""  # without arrows a styled spin box or combo would show none
    lead = "right" if _far_edge() == "left" else "left"  # where text starts
    return f"""
/* ---------- fields: text fields, spin boxes, editable combo boxes --------------- */
QLineEdit, QAbstractSpinBox, QComboBox[editable="true"] {{
    border: 1px solid {p.field_border};
    border-radius: 6px;
    padding: 2px 4px;  /* Fusion's field height */
}}
QAbstractSpinBox {{
    /* Fusion's size hint to the pixel at every font size: the text area may reach
       under the border (its line edit is transparent), and the 2 px text inset is
       the 2 px the step buttons give up against Fusion's 14 px; Qt takes the
       buttons' width off the text area itself */
    padding: -1px 0px;
    padding-{lead}: 2px;
}}
QLineEdit:focus, QAbstractSpinBox:focus, QComboBox[editable="true"]:focus {{
    border-color: {p.accent};
}}
QLineEdit:disabled, QAbstractSpinBox:disabled, QComboBox[editable="true"]:disabled {{
    border-color: {p.hairline};
    background: {p.window};
}}
QLineEdit:no-frame, QAbstractSpinBox:no-frame {{
    border: none;
    border-radius: 0px;
    padding: 0px;
}}
QAbstractItemView QLineEdit, QAbstractItemView QAbstractSpinBox {{
    border: none;
    border-radius: 0px;
    padding: 0px;
}}
QAbstractItemView QComboBox[editable="true"] {{
    border: none;
    border-radius: 0px;
}}
QComboBox QLineEdit, QAbstractSpinBox QLineEdit, QComboBox QLineEdit:disabled, QAbstractSpinBox QLineEdit:disabled {{
    border: none;
    border-radius: 0px;
    padding: 0px;
    background: transparent;
}}
QComboBox[editable="true"]::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 16px;
    border: none;
    background: transparent;
}}
QComboBox[editable="true"]::down-arrow {{
    image: {_u(g, "menu-chevron")};
    width: 8px;
    height: 8px;
}}
QComboBox[editable="true"]::down-arrow:disabled {{
    {_img("image", g, "menu-chevron-disabled")}
}}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
    subcontrol-origin: border;
    width: 12px;
    border: none;
    background: transparent;
}}
QAbstractSpinBox::up-button {{
    subcontrol-position: top right;
}}
QAbstractSpinBox::down-button {{
    subcontrol-position: bottom right;
}}
QAbstractSpinBox::up-arrow {{
    image: {_u(g, "spin-up")};
    width: 8px;
    height: 5px;
}}
QAbstractSpinBox::down-arrow {{
    image: {_u(g, "spin-down")};
    width: 8px;
    height: 5px;
}}
QAbstractSpinBox::up-arrow:disabled, QAbstractSpinBox::up-arrow:off {{
    {_img("image", g, "spin-up-disabled")}
}}
QAbstractSpinBox::down-arrow:disabled, QAbstractSpinBox::down-arrow:off {{
    {_img("image", g, "spin-down-disabled")}
}}
QDateTimeEdit[calendarPopup="true"]::drop-down {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 16px;
    border: none;
    background: transparent;
}}
QDateTimeEdit[calendarPopup="true"]::down-arrow {{
    image: {_u(g, "menu-chevron")};
    width: 8px;
    height: 8px;
}}
QDateTimeEdit[calendarPopup="true"]::down-arrow:disabled {{
    {_img("image", g, "menu-chevron-disabled")}
}}
"""


# ---------- sections of the dialog block (also used by dock()) ------------------
def _w_sidebars(p: Palette, g) -> str:
    return f"""/* ---------- options-style sidebars: a source list ---------------------------- */
QFrame#mOptionsListFrame {{
    background: {p.sidebar};
    border: none;
    border-{_inner_edge()}: 1px solid {p.hairline};
}}
QTreeView#mOptionsTreeView {{
    show-decoration-selected: 0;  /* no band in the indentation: only the item pill */
}}
QListWidget#mOptionsListWidget, QTreeView#mOptionsTreeView {{
    background: transparent;
    border: none;
    border-radius: 0px;
    padding: 0px;  /* not a box (see boxes()): QGIS sizes the icon-only list to the pixel */
    outline: 0;
    color: {p.text};
    selection-background-color: {p.accent_fill};
    selection-color: {p.on_accent_fill};
}}
QListWidget#mOptionsListWidget::item, QTreeView#mOptionsTreeView::item {{
    color: {p.text};  /* QGIS's sidebar rule makes it white */
    padding: 3px;
    margin: 1px 4px;  /* 4 px: QGIS's icon-only mode leaves icon width + 9 px */
    border-radius: 6px;
    background: transparent;
}}
QListWidget#mOptionsListWidget::item:hover, QTreeView#mOptionsTreeView::item:hover {{
    background: {p.hover};
}}
QListWidget#mOptionsListWidget::item:selected:active, QTreeView#mOptionsTreeView::item:selected:active {{
    background: {p.accent_fill};
    color: {p.on_accent_fill};
    padding: 3px;
}}
QListWidget#mOptionsListWidget::item:selected:!active, QTreeView#mOptionsTreeView::item:selected:!active {{
    background: {p.accent_soft};
    color: {p.text};
    padding: 3px;
}}
QTreeView#mOptionsTreeView::branch,
QTreeView#mOptionsTreeView::branch:selected,
QTreeView#mOptionsTreeView::branch:selected:active,
QTreeView#mOptionsTreeView::branch:selected:!active {{
    background: transparent;  /* only the rounded item highlights */
}}
QTreeView#mOptionsTreeView::branch:has-children:closed {{ {_img("image", g, "branch-closed")} border-image: none; }}
QTreeView#mOptionsTreeView::branch:has-children:open {{ {_img("image", g, "branch-open")} border-image: none; }}
QgsFilterLineEdit#mSearchLineEdit {{
    background: {p.hover};
    color: {p.text};
    border: 2px solid transparent;
    border-radius: 12px;
    padding: 2px 7px;
}}
QgsFilterLineEdit#mSearchLineEdit:focus {{
    background: {p.field};
    border: 2px solid {p.accent};
}}
"""


def _w_push_buttons(p: Palette, g) -> str:
    return f"""/* ---------- push buttons ------------------------------------------------------ */
/* no min-width/min-height: a stylesheet minimum replaces QGIS's own size limits
   (the expression builder's operator buttons would overlap), and Qt does not give
   the original minimum back when the rule is removed (review F1) */
QPushButton {{
    background: {p.button};
    color: {p.text};
    border: 1px solid {p.button};
    border-radius: 10px;
    padding: 3px 6px;
}}
QDialogButtonBox QPushButton {{
    padding: 3px 14px;
}}
QPushButton:hover {{
    background: {p.button_hover};
    border-color: {p.button_hover};
}}
QPushButton:pressed, QPushButton:checked {{
    background: {p.button_pressed};
    border-color: {p.button_pressed};
}}
QPushButton:default {{
    background: {p.accent_fill};
    border-color: {p.accent_fill};
    color: {p.on_accent_fill};
}}
QPushButton:default:hover {{
    background: {p.accent_fill_hover};
    border-color: {p.accent_fill_hover};
}}
QPushButton:focus {{
    border-color: {p.accent};
}}
QPushButton:disabled {{
    background: {p.hover};
    border-color: transparent;
    color: {p.text3};
}}
QPushButton:flat {{
    background: transparent;
    border-color: transparent;
}}
QPushButton:flat:hover {{
    background: {p.hover};
}}
/* only buttons with a menu draw this; a ':default' variant of the rule makes Qt
   draw the chevron on every default button (verified), so there is none */
QPushButton::menu-indicator {{
    {_img("image", g, "menu-chevron")}
    subcontrol-origin: padding;
    subcontrol-position: right center;
    width: 8px;
    height: 8px;
    right: 4px;
}}
"""


def _w_tabs(p: Palette, g) -> str:
    return f"""/* ---------- tabs: the ribbon's underline -------------------------------------- */
QTabWidget::pane {{
    background: {p.card};
    border: 1px solid {p.hairline};
    border-radius: 8px;
    top: -1px;
}}
QTabWidget::tab-bar {{
    left: 6px;
}}
QTabBar::tab {{
    background: transparent;
    color: {p.text2};
    border: none;
    border-bottom: 2px solid transparent;
    padding: 5px 12px 4px 12px;
}}
QTabBar::tab:hover {{
    color: {p.text};
}}
QTabBar::tab:selected {{
    color: {p.text};
    border-bottom: 2px solid {p.accent};
}}
QTabBar::tab:disabled {{
    color: {p.text3};
}}
"""


def _w_scroll_pages(p: Palette, g) -> str:
    return """/* ---------- scrolling pages: the window grey under the cards ------------------ */
/* QGIS's scroll-area pages (Options, Processing parameters, ...) fill their viewport and
   contents widget with the white window colour of QGIS's palette, which the token
   palette never reaches (rule 7, review D5): the page came out white, the white cards
   flat, and the title bar's grey stopped at the page. Only QScrollArea: item views are
   other QAbstractScrollAreas and keep their base colour. A widget's own sheet wins. */
QScrollArea {
    background: transparent;  /* Qt hands a scroll area's background to its viewport */
}
QScrollArea > QWidget#qt_scrollarea_viewport > QWidget {
    background: transparent;
}
"""


def _w_group_boxes(p: Palette, g) -> str:
    return f"""/* ---------- group boxes: cards (QgsCollapsibleGroupBox keeps its own title rules) */
QGroupBox {{
    background: {p.card};
    border: 1px solid {p.hairline};
    border-radius: 8px;
    margin-top: 1.4em;
    padding: 6px 6px 6px 6px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 6px;
    padding: 0px 4px;
    color: {p.text};
    background: transparent;
}}
QGroupBox::indicator {{
    width: 14px;
    height: 14px;
}}
QGroupBox::indicator:unchecked {{ {_img("image", g, "check-off")} }}
QGroupBox::indicator:checked {{ {_img("image", g, "check-on")} }}
QGroupBox::indicator:unchecked:disabled {{ {_img("image", g, "check-off-disabled")} }}
QGroupBox::indicator:checked:disabled {{ {_img("image", g, "check-on-disabled")} }}
"""


def _w_disclosure(p: Palette, g) -> str:
    return f"""/* ---------- tree disclosure: the panels' chevrons ----------------------------- */
QTreeView::branch:has-children:closed {{ {_img("image", g, "branch-closed")} border-image: none; }}
QTreeView::branch:has-children:open {{ {_img("image", g, "branch-open")} border-image: none; }}
QTreeView::branch:has-children:closed:selected:active {{ {_img("image", g, "branch-closed-on")} }}
QTreeView::branch:has-children:open:selected:active {{ {_img("image", g, "branch-open-on")} }}
"""


def _w_headers(p: Palette, g) -> str:
    return f"""/* ---------- table and tree headers ------------------------------------------- */
QHeaderView::section {{
    background: {p.window};
    color: {p.text2};
    border: none;
    border-right: 1px solid {p.hairline};
    border-bottom: 1px solid {p.hairline};
    padding: 3px 8px;
    font-weight: 600;
}}
QTableCornerButton::section {{
    background: {p.window};
    border: none;
    border-right: 1px solid {p.hairline};
    border-bottom: 1px solid {p.hairline};
}}
"""


def _w_checks(p: Palette, g) -> str:
    return f"""/* ---------- check boxes and radio buttons ------------------------------------ */
QCheckBox {{
    spacing: 6px;
}}
QCheckBox::indicator, QRadioButton::indicator {{
    width: 14px;
    height: 14px;
}}
QCheckBox::indicator:unchecked {{ {_img("image", g, "check-off")} }}
QCheckBox::indicator:checked {{ {_img("image", g, "check-on")} }}
QCheckBox::indicator:indeterminate {{ {_img("image", g, "check-mixed")} }}
QCheckBox::indicator:unchecked:disabled {{ {_img("image", g, "check-off-disabled")} }}
QCheckBox::indicator:checked:disabled {{ {_img("image", g, "check-on-disabled")} }}
QCheckBox::indicator:indeterminate:disabled {{ {_img("image", g, "check-mixed-disabled")} }}
QRadioButton {{
    spacing: 6px;
}}
QRadioButton::indicator:unchecked {{ {_img("image", g, "radio-off")} }}
QRadioButton::indicator:checked {{ {_img("image", g, "radio-on")} }}
QRadioButton::indicator:unchecked:disabled {{ {_img("image", g, "radio-off-disabled")} }}
QRadioButton::indicator:checked:disabled {{ {_img("image", g, "radio-on-disabled")} }}
{_indicators(g, ("",), "QAbstractItemView")}
"""


def _w_sliders(p: Palette, g) -> str:
    return f"""/* ---------- sliders and progress bars ---------------------------------------- */
QSlider::groove:horizontal {{
    height: 4px;
    background: {p.track};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {p.accent};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: {p.button};
    border: 1px solid {p.control_edge};
    width: 14px;
    height: 14px;
    margin: -6px 0px;
    border-radius: 8px;
}}
QSlider::groove:vertical {{
    width: 4px;
    background: {p.track};
    border-radius: 2px;
}}
QSlider::add-page:vertical {{
    background: {p.accent};
    border-radius: 2px;
}}
QSlider::handle:vertical {{
    background: {p.button};
    border: 1px solid {p.control_edge};
    width: 14px;
    height: 14px;
    margin: 0px -6px;
    border-radius: 8px;
}}
QProgressBar {{
    background: {p.track};
    color: {p.text};
    border: none;
    border-radius: 4px;
    text-align: center;
}}
QProgressBar::chunk {{
    background: {p.accent};
    border-radius: 4px;
}}
"""


def _w_processing_help(p: Palette, g) -> str:
    return f"""/* ---------- Processing help: QGIS bakes grey text (#555/#666) meant for a light
   background, which fails contrast on dark (2.2-2.9:1): keep it on light paper --- */
QTextBrowser#textShortHelp {{
    background: #FCFCFD;
    color: #1F2328;  /* the paper is light in both appearances: so is QGIS's uncoloured text */
    border: 1px solid {p.hairline};
    border-radius: 8px;
    padding: 4px;
}}
"""


def _w_scrollbars(p: Palette, g) -> str:
    return f"""/* ---------- scroll bars -------------------------------------------------------- */
{_scrollbars(p, ("",))}
/* the help paper is light in both appearances: light-mode thumbs there */
QTextBrowser#textShortHelp QScrollBar::handle:vertical, QTextBrowser#textShortHelp QScrollBar::handle:horizontal {{
    background: rgba(31,35,40,0.32);
}}
QTextBrowser#textShortHelp QScrollBar::handle:vertical:hover, QTextBrowser#textShortHelp QScrollBar::handle:horizontal:hover {{
    background: rgba(31,35,40,0.50);
}}"""


_CHECK_SPACING = ("QCheckBox {\n    spacing: 6px;\n}\n", "QRadioButton {\n    spacing: 6px;\n}\n")


def _without_button_boxes(css: str) -> str:
    """Leave out the check and radio button spacing: under a base style other than Fusion
    (macOS), any box on a button clears WA_MacShowFocusRect, which nothing restores, and
    QMacStyle then draws no focus ring on it, also after switch-off (review RT-1)."""
    for block in _CHECK_SPACING:
        css = css.replace(block, "")
    return css


def window(p: Palette, m, g, with_boxes: bool = True, with_fields: bool = True, with_buttons: bool = True) -> str:
    """Rules for one QGIS window (dialog), set on that window's own stylesheet.
    with_boxes=False for the layout designer's panels, which stay flat like the
    main window's; with_fields=False for a window that holds a Processing form;
    with_buttons=False under a base style other than Fusion (no push-button rules,
    see _without_button_boxes)."""
    if not with_buttons:
        return _without_button_boxes(window(p, m, g, with_boxes, with_fields).replace(_w_push_buttons(p, g), ""))
    return f"""
/* cartouche-ui window rules */
{menus(p, g)}
{boxes(p) if with_boxes else ""}
{controls(p, g)}
{fields(p, g) if with_fields else ""}

{_w_sidebars(p, g)}
{_w_push_buttons(p, g)}
{_w_tabs(p, g)}
{_w_scroll_pages(p, g)}
{_w_group_boxes(p, g)}
{_w_disclosure(p, g)}
{_w_headers(p, g)}
{_w_checks(p, g)}
{_w_sliders(p, g)}
{_w_processing_help(p, g)}
{_w_scrollbars(p, g)}
"""


DOCK_KINDS = ("form", "panel", "processing")
_TAB_HOVER = """QTabBar::tab:hover {{
    color: {text};
}}
"""
# QPushButtons that QGIS gives a menu (no property says so): room for the chevron
_MENU_PUSH_BUTTONS = ("btnAdvanced", "btnRefineRule", "btnShare", "btnManageGroups", "btnAddItem")


def _dock_push_buttons(p: Palette, g) -> str:
    far = _far_edge()
    menu_buttons = ", ".join(f"QPushButton#{n}" for n in _MENU_PUSH_BUTTONS)
    return f"""/* ---------- push buttons in panels: compact, with an edge -------------------- */
/* Panel content often lets the main window's chrome show through, close to the button
   colour: the edge keeps buttons visible. Compact padding: panels are narrow. No min-width
   (review F1) and no :hover: Qt would switch on mouse tracking for good on these
   long-lived widgets, and macOS push buttons have no hover state. */
QPushButton {{
    background: {p.button};
    color: {p.text};
    border: 1px solid {p.field_border};
    border-radius: 10px;
    padding: 3px 4px;
}}
QDialogButtonBox QPushButton {{
    padding: 3px 10px;
}}
QPushButton:pressed, QPushButton:checked {{
    background: {p.button_pressed};
}}
QPushButton:default {{
    background: {p.accent_fill};
    border-color: {p.accent_fill};
    color: {p.on_accent_fill};
}}
QPushButton:focus {{
    border-color: {p.accent};
}}
QPushButton:disabled {{
    background: transparent;
    border-color: {p.hairline};
    color: {p.text3};
}}
QPushButton:flat {{
    background: transparent;
    border-color: transparent;
}}
QPushButton::menu-indicator {{
    {_img("image", g, "menu-chevron")}
    subcontrol-origin: padding;
    subcontrol-position: right center;
    width: 8px;
    height: 8px;
    right: 4px;
}}
{menu_buttons} {{
    padding-{far}: 14px;
}}
"""


def dock(p: Palette, m, g, kind: str = "panel", with_fields: bool = True, with_boxes: bool = True, with_buttons: bool = True) -> str:
    """Rules for one dock widget of the main window, set on that dock's OWN stylesheet
    (docks.py), so they are closer than the main window's panels() rules and the
    variant is chosen per dock:

    * "form": panels of controls (Layer Styling, Temporal Controller, GPS, Advanced
      Digitizing...): everything below plus rounded boxes for the lists, tables and
      text areas nested in them;
    * "panel": panels that are mostly one list (Layers, Browser, Processing Toolbox,
      Identify Results...): their main view stays flat (panels());
    * "processing": a docked Processing algorithm form: no field rules, so QGIS's
      yellow invalid-value cue (a palette change) keeps showing (rule 7).

    Push buttons are compact and edged, group boxes are compact cards, tabs carry no
    :hover rule (dock widgets live for the whole session). The panels' search pills
    are repeated here, or the field rules would win over them."""
    form = kind == "form"
    parts = [f"/* cartouche-ui dock rules: {kind} */"]
    if form and with_boxes:
        parts.append(boxes(p))
        parts.append("""/* not a box: Layer Styling's icon strip (panels() draws it) */
QListWidget#mOptionsListWidget {
    border: none;
    border-radius: 0px;
    padding: 0px;
}
""")
    parts.append(controls(p, g))
    if with_fields and kind != "processing":
        parts.append(fields(p, g))
        parts.append("/* the panels' search fields stay pills */" + _search_fields(p, ("",)))
    if with_buttons:
        parts.append(_dock_push_buttons(p, g))
    parts.append(_w_tabs(p, g).replace(_TAB_HOVER.format(text=p.text), ""))
    parts.append(_w_group_boxes(p, g) + "QGroupBox {\n    padding: 2px;  /* compact cards in narrow panels */\n}\n")
    parts.append(_w_headers(p, g))
    # panel tables are narrow and QGIS stretches their columns to fit: a bold label with
    # wide padding would be cut at both ends (review cues-3)
    parts.append("QHeaderView::section {\n    padding: 3px 3px;\n    font-weight: normal;\n}\n")
    parts.append(_w_checks(p, g) if with_buttons else _without_button_boxes(_w_checks(p, g)))
    parts.append(_w_sliders(p, g))
    if kind == "processing":
        parts.append(_w_processing_help(p, g))
    return "\n".join(parts)


def toolbars(p: Palette, g, root: str) -> str:
    """Flat toolbars of a QGIS main window (the Print Layout designer's, incl. its
    vertical Toolbox): quiet surface, hover and checked states, menu chevrons."""
    tb = f"{root} > QToolBar"
    return f"""
/* ---------- toolbars ------------------------------------------------------------ */
{tb} {{
    background: {p.ribbon};
    border: none;
    spacing: 2px;
    padding: 3px;  /* Qt applies padding-left on every side: keep it uniform */
}}
{tb}:top {{
    border-bottom: 1px solid {p.hairline};
}}
{tb}:left {{
    border-right: 1px solid {p.hairline};
}}
{tb}:right {{
    border-left: 1px solid {p.hairline};
}}
/* keep Fusion's grip (an 'image' would replace it): toolbars stay movable and visibly so */
{tb}::handle {{
    width: 8px;
    height: 8px;
}}
{tb}::separator:horizontal {{
    background: {p.hairline};
    width: 1px;
    margin: 5px 4px;
}}
{tb}::separator:vertical {{
    background: {p.hairline};
    height: 1px;
    margin: 4px 5px;
}}
{tb} QToolButton {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 3px;
}}
{tb} QToolButton:hover {{
    background: {p.hover};
}}
{tb} QToolButton:pressed {{
    background: {p.pressed};
}}
{tb} QToolButton:checked {{
    background: {p.checked};
    border-color: {p.checked_border};
}}
{tb} QToolButton[popupMode="1"] {{
    padding-right: 13px;
}}
{tb} QToolButton[popupMode="1"]::menu-button {{
    border: none;
    width: 11px;
}}
{tb} QToolButton[popupMode="1"]::menu-arrow {{
    {_img("image", g, "menu-chevron")}
    width: 8px;
    height: 8px;
}}
{tb} QToolButton[popupMode="2"] {{
    padding-right: 10px;
}}
{tb} QToolButton[popupMode="2"]::menu-indicator {{
    {_img("image", g, "menu-chevron")}
    subcontrol-origin: padding;
    subcontrol-position: bottom right;
    width: 8px;
    height: 8px;
}}
"""


def statusbar(p: Palette, root: str) -> str:
    sb = f"{root} > QStatusBar"
    return f"""
/* ---------- status bar ------------------------------------------------------------ */
{sb} {{
    background: {p.chrome};
    color: {p.text2};
    border-top: 1px solid {p.hairline};
}}
{sb}::item {{
    border: none;
}}
{sb} QLabel {{
    color: {p.text2};
    background: transparent;
}}
"""


DESIGNER = "QgsLayoutDesignerDialog"


def scope(css: str, prefixes, keep=("QToolTip",)) -> str:
    """Prefix every selector of css with each of prefixes (descendant combinator).
    Rules whose selector starts with one of keep stay as they are."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out = []
    for m_ in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        selectors, body = m_.group(1).strip(), m_.group(2)
        if not selectors:
            continue
        parts = [sel.strip() for sel in selectors.split(",") if sel.strip()]
        if all(sel.startswith(keep) for sel in parts):
            out.append(f"{', '.join(parts)} {{{body}}}")
            continue
        scoped = [f"{pre} {sel}" for pre in prefixes for sel in parts]
        out.append(f"{', '.join(scoped)} {{{body}}}")
    return "\n".join(out)


def designer(p: Palette, m, g, with_fields: bool = True, with_buttons: bool = True) -> str:
    """The Print Layout (and report) designer: a QGIS main window of its own. Its
    panels, toolbars and status bar get the main window's treatment, and the
    controls inside its panels (Item Properties, Atlas, ...) the dialog rules,
    scoped to the panels and status bar: a dialog another plugin parents to the
    designer, and that styles itself, is not reached (review D3). The layout
    page, its items and the rulers are content and are never styled."""
    areas = (
        f"{DESIGNER} > QDockWidget",
        f"{DESIGNER} > QDockWidgetGroupWindow > QDockWidget",
        f"{DESIGNER} > QStatusBar",
    )
    return f"""
{scope(window(p, m, g, with_boxes=False, with_fields=with_fields, with_buttons=with_buttons), areas)}
{menus(p, g, DESIGNER)}{menubar(p, DESIGNER)}
{panels(p, m, g, DESIGNER)}
{toolbars(p, g, DESIGNER)}
{statusbar(p, DESIGNER)}
"""
