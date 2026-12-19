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

Deliberately NOT styled (verified hazards, research/07, 10, 12, 13):
* text fields, spin boxes, combo boxes and tool buttons in dialogs: a stylesheet
  rule on them hides Processing's yellow invalid-value cue (a palette change)
  and the red text of invalid expressions, loses spin/combo arrows, and breaks
  QGIS's swatch buttons. They get the token palette instead (windows.py).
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
{j('{d} QgsFilterLineEdit[showSearchIcon="true"]')} {{
    background: {p.hover};
    color: {p.text};
    border: 2px solid transparent;
    border-radius: 12px;
    padding: 2px 7px;
    selection-background-color: {p.accent_fill};
    selection-color: {p.on_accent_fill};
}}
{j('{d} QgsFilterLineEdit[showSearchIcon="true"]:focus')} {{
    background: {p.field};
    border: 2px solid {p.accent};
}}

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


def window(p: Palette, m, g) -> str:
    """Rules for one QGIS window (dialog), set on that window's own stylesheet."""
    return f"""
/* cartouche-ui window rules */
{menus(p, g)}

/* ---------- options-style sidebars: a source list ---------------------------- */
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

/* ---------- push buttons ------------------------------------------------------ */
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

/* ---------- tabs: the ribbon's underline -------------------------------------- */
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

/* ---------- group boxes: cards (QgsCollapsibleGroupBox keeps its own title rules) */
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

/* ---------- tree disclosure: the panels' chevrons ----------------------------- */
QTreeView::branch:has-children:closed {{ {_img("image", g, "branch-closed")} border-image: none; }}
QTreeView::branch:has-children:open {{ {_img("image", g, "branch-open")} border-image: none; }}
QTreeView::branch:has-children:closed:selected:active {{ {_img("image", g, "branch-closed-on")} }}
QTreeView::branch:has-children:open:selected:active {{ {_img("image", g, "branch-open-on")} }}

/* ---------- table and tree headers ------------------------------------------- */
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

/* ---------- check boxes and radio buttons ------------------------------------ */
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

/* ---------- sliders and progress bars ---------------------------------------- */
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

/* ---------- Processing help: QGIS bakes grey text (#555/#666) meant for a light
   background, which fails contrast on dark (2.2-2.9:1): keep it on light paper --- */
QTextBrowser#textShortHelp {{
    background: #FCFCFD;
    border: 1px solid {p.hairline};
    border-radius: 8px;
    padding: 4px;
}}

/* ---------- scroll bars -------------------------------------------------------- */
{_scrollbars(p, ("",))}
/* the help paper is light in both appearances: light-mode thumbs there */
QTextBrowser#textShortHelp QScrollBar::handle:vertical, QTextBrowser#textShortHelp QScrollBar::handle:horizontal {{
    background: rgba(31,35,40,0.32);
}}
QTextBrowser#textShortHelp QScrollBar::handle:vertical:hover, QTextBrowser#textShortHelp QScrollBar::handle:horizontal:hover {{
    background: rgba(31,35,40,0.50);
}}
"""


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


def designer(p: Palette, m, g) -> str:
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
{scope(window(p, m, g), areas)}
{menus(p, g, DESIGNER)}
{panels(p, m, g, DESIGNER)}
{toolbars(p, g, DESIGNER)}
{statusbar(p, DESIGNER)}
"""
