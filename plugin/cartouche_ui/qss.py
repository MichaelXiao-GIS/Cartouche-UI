"""Scoped stylesheets built from design tokens.

Cartouche never calls qApp.setStyleSheet() and never installs a global UI theme,
so QGIS's own application stylesheet, Options dialog settings and every
dialog's native look are left untouched. Instead it sets one stylesheet on the
main window whose selectors are all anchored to:

* Cartouche's own widgets (#Cartouche...)            - the title row and ribbon
* direct children of the main window (QgisApp > ...) - panels (qss_ui.panels),
  dock tab bars, splitter handles, the status bar
* pop-up menus under the main window (QgisApp QMenu)

Dialogs get their rules on their own stylesheet (qss_ui.window, windows.py).
"""

from . import qss_ui
from .tokens import METRICS, Palette

MAIN = "QgisApp"  # class name of the QGIS main window


QGIS_AREAS = "/* ---------- QGIS-owned areas (left to a QGIS UI theme) ---------- */"


def build(p: Palette, m=METRICS, root: str = MAIN, themed: bool = False, g=None) -> str:
    """themed: a QGIS UI theme is active; it owns panels, splitters, toolbars,
    menus and the status bar, so only Cartouche's own widgets are styled.
    g: glyph name -> file path (glyphs.write); None leaves image rules out."""
    r = m.radius
    rs = m.radius_small
    PANELS = qss_ui.panels(p, m, g, root)  # noqa: N806 - template slot
    MENUS = qss_ui.menus(p, g, root)  # noqa: N806 - template slot
    MENUBAR = qss_ui.menubar(p, root)  # noqa: N806 - template slot (Windows only)
    css = f"""
/* ---------- the ribbon host ------------------------------------------------ */

/* ---------- the ribbon host toolbar ----------------------------------- */
{root} > QToolBar#CartoucheRibbonBar {{
    background: {p.chrome};
    border: none;
    padding: 0px;
    margin: 0px;
    spacing: 0px;
}}
{root} > QToolBar#CartoucheRibbonBar::handle {{
    width: 0px;
    height: 0px;
    image: none;
}}

/* ---------- Cartouche chrome --------------------------------------------- */
#CartoucheChrome {{
    background: {p.chrome};
    color: {p.text};
}}
#CartoucheTitleRow {{
    background: {p.chrome};
}}
#CartoucheWindowTitle {{
    color: {p.text2};
    background: transparent;
    font-weight: 600;
    font-size: {m.font_pt_base}pt;
}}
#CartoucheQuickButton {{
    border: 1px solid transparent;
    border-radius: {rs}px;
    padding: 3px;
    margin: 0px 1px;
}}
#CartoucheQuickButton:hover {{
    background: {p.hover};
}}
#CartoucheQuickButton:pressed {{
    background: {p.pressed};
}}

#CartoucheTabRow {{
    background: {p.chrome};
}}
#CartoucheTab {{
    color: {p.text2};
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    border-top-left-radius: {rs}px;
    border-top-right-radius: {rs}px;
    padding: 4px 10px 4px 10px;
    margin: 0px;
    font-size: {m.font_pt_base - 0.5}pt;
}}
#CartoucheTab:hover {{
    color: {p.text};
    background: {p.hover};
}}
#CartoucheTab:checked {{
    color: {p.text};
    background: {p.ribbon};
    border-bottom: 2px solid {p.accent};
    font-weight: 600;
}}
#CartoucheProjectButton {{
    color: {p.on_brand};
    background: {p.brand};
    border: none;
    border-radius: {r}px;
    padding: 3px 12px;
    font-weight: 600;
    font-size: {m.font_pt_base - 0.5}pt;
}}
#CartoucheProjectButton:hover {{
    background: {p.brand};
    border: 1px solid {p.on_brand};
}}
#CartoucheProjectButton::menu-indicator {{
    image: none;
    width: 0px;
}}
#CartoucheCollapseButton {{
    border: none;
    border-radius: {rs}px;
    padding: 3px;
}}
#CartoucheCollapseButton:hover {{
    background: {p.hover};
}}

#CartoucheRibbon, #CartouchePage, #CartouchePageInner {{
    background: {p.ribbon};
    border: none;
}}
#CartoucheRibbonRule {{
    background: {p.hairline};
    border: none;
}}
#CartoucheGroup {{
    background: transparent;
}}
#CartoucheGroupCaption {{
    color: {p.text2};
    font-size: {m.font_pt_caption}pt;
    padding: 0px 2px 2px 2px;
}}
#CartoucheGroupSeparator {{
    background: {p.hairline};
    border: none;
    margin: 8px 0px 8px 0px;
}}

#CartoucheLargeButton, #CartoucheSmallButton {{
    color: {p.text};
    background: transparent;
    border: 1px solid transparent;
    border-radius: {r}px;
    font-size: {m.font_pt_small}pt;
}}
#CartoucheLargeButton {{
    padding: 3px 4px 2px 4px;
}}
#CartoucheSmallButton {{
    padding: 1px 6px 1px 3px;
    text-align: left;
}}
#CartoucheLargeButton:hover, #CartoucheSmallButton:hover {{
    background: {p.hover};
}}
#CartoucheLargeButton:pressed, #CartoucheSmallButton:pressed {{
    background: {p.pressed};
}}
#CartoucheLargeButton:checked, #CartoucheSmallButton:checked {{
    background: {p.checked};
    border: 1px solid {p.checked_border};
}}
#CartoucheLargeButton:disabled, #CartoucheSmallButton:disabled {{
    color: {p.text3};
}}
#CartoucheLargeButton::menu-button, #CartoucheSmallButton::menu-button {{
    border: none;
    width: 12px;
}}
#CartoucheLargeButton[popupMode="1"] {{
    padding-right: 14px;
}}

#CartouchePage QScrollBar:horizontal {{
    height: 6px;
    background: transparent;
    margin: 0px;
}}
#CartouchePage QScrollBar::handle:horizontal {{
    background: {p.hairline};
    border-radius: 3px;
    min-width: 30px;
}}
#CartouchePage QScrollBar::add-line, #CartouchePage QScrollBar::sub-line {{
    width: 0px;
}}

/* ---------- locator in the title row ------------------------------------- */
#CartoucheSearchHost QLineEdit {{
    background: {p.surface};
    color: {p.text};
    border: 1px solid {p.hairline};
    border-radius: {r}px;
    padding: 2px 8px 2px 8px;
    min-height: 18px;
    selection-background-color: {p.accent};
    selection-color: {p.on_accent};
}}
#CartoucheSearchHost QLineEdit:focus {{
    border: 1px solid {p.accent};
}}

{QGIS_AREAS}
/* ---------- main window (shows behind the status bar and between panels) ---- */
{root} {{
    background: {p.chrome};
}}
/* ---------- main-window splitters ------------------------------------------ */
{root}::separator {{
    background: {p.hairline};
    width: 1px;
    height: 1px;
}}
{root}::separator:hover {{
    background: {p.accent};
}}

/* other toolbars that stay visible (plugins, snapping, ...) */
{root} > QToolBar {{
    background: {p.ribbon};
    border: none;
    border-bottom: 1px solid {p.hairline};
    spacing: 2px;
    padding: 2px 4px;
}}
{root} > QToolBar QToolButton {{
    border: 1px solid transparent;
    border-radius: {rs}px;
    padding: 2px;
}}
{root} > QToolBar QToolButton:hover {{
    background: {p.hover};
}}
{root} > QToolBar QToolButton:pressed,
{root} > QToolBar QToolButton:checked {{
    background: {p.checked};
    border-color: {p.checked_border};
}}

{PANELS}
/* ---------- status bar --------------------------------------------------- */
{root} > QStatusBar {{
    background: {p.chrome};
    color: {p.text2};
    border-top: 1px solid {p.hairline};
    min-height: 24px;
}}
{root} > QStatusBar::item {{
    border: none;
}}
{root} > QStatusBar QLabel {{
    color: {p.text2};
    background: transparent;
}}
{root} > QStatusBar QLineEdit, {root} > QStatusBar QComboBox, {root} > QStatusBar QAbstractSpinBox {{
    background: transparent;
    color: {p.text};
    border: 1px solid transparent;
    border-radius: {rs}px;
    padding: 0px 4px;
    min-height: 16px;
}}
{root} > QStatusBar QLineEdit:hover, {root} > QStatusBar QComboBox:hover, {root} > QStatusBar QAbstractSpinBox:hover {{
    border: 1px solid {p.hairline};
    background: {p.surface};
}}
{root} > QStatusBar QLineEdit:focus, {root} > QStatusBar QComboBox:focus, {root} > QStatusBar QAbstractSpinBox:focus {{
    border: 1px solid {p.accent};
    background: {p.surface};
}}
{root} > QStatusBar QToolButton {{
    color: {p.text2};
    background: transparent;
    border: 1px solid transparent;
    border-radius: {rs}px;
    padding: 1px 6px;
}}
{root} > QStatusBar QToolButton:hover {{
    background: {p.hover};
    color: {p.text};
}}
{root} > QStatusBar QCheckBox {{
    color: {p.text2};
    background: transparent;
}}

{MENUS}
"""
    css += MENUBAR  # Windows only ("" on macOS: the output stays as it was)
    if themed:
        css = css.split(QGIS_AREAS, 1)[0]
    return css
