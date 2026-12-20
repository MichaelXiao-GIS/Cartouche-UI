"""Design tokens for Cartouche: one source of truth for colours, type and spacing.

Two palettes (light / dark). The active one follows macOS appearance unless the
user pins one in Cartouche settings. Everything Cartouche styles (ribbon, title row,
panels, menus, dialogs, status bar) takes its colours from these tokens.
"""

from dataclasses import dataclass, field, replace

from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QGuiApplication, QPalette

# The icon SVGs are drawn with these literal colours; IconProvider swaps them for
# the active palette. Ink and accent are used everywhere; the three status colours
# only by status icons (warning triangle, error, success), which keep their meaning.
ICON_INK = "#1F2328"
ICON_ACCENT = "#2F6FED"
ICON_DANGER = "#C4322A"
ICON_WARNING = "#A35A00"
ICON_SUCCESS = "#16784A"


@dataclass(frozen=True)
class Palette:
    name: str
    dark: bool
    chrome: str  # title row + tab row
    ribbon: str  # ribbon page background
    panel: str  # dock panels
    surface: str  # fields, cards
    hairline: str  # 1px separators
    hover: str
    pressed: str
    checked: str
    checked_border: str
    text: str
    text2: str
    text3: str  # disabled / placeholders
    accent: str
    on_accent: str
    accent_soft: str  # selection background in trees
    brand: str  # the Project pill
    on_brand: str
    icon_ink: str
    icon_accent: str
    icon_disabled: str
    shadow: str = "rgba(0,0,0,0.10)"
    extra: dict = field(default_factory=dict)
    # ---- Stage 2: panels, menus, dialogs (research/08-stage2-design.md section 2.3)
    window: str = ""  # dialog background
    card: str = ""  # group-box card, tab pane
    field: str = ""  # text field fill
    field_border: str = ""
    button: str = ""  # push button fill
    button_hover: str = ""
    button_pressed: str = ""
    control_edge: str = ""  # check box / radio outline (3:1)
    track: str = ""  # slider groove, progress track
    accent_fill: str = ""  # default button, active selection, menu highlight
    accent_fill_hover: str = ""
    on_accent_fill: str = "#FFFFFF"
    link: str = ""
    icon_muted: str = ""  # chevrons, header glyphs at rest
    placeholder: str = ""
    sidebar: str = ""  # options-dialog source list
    menu: str = ""
    menu_border: str = ""
    tooltip: str = ""
    seg_selected: str = ""  # selected dock-tab segment
    row_alt: str = ""
    scroll_thumb: str = ""
    scroll_thumb_hover: str = ""
    danger: str = ""
    warning: str = ""
    success: str = ""
    danger_soft: str = ""
    warning_soft: str = ""
    success_soft: str = ""
    info_soft: str = ""


LIGHT = Palette(
    name="light",
    dark=False,
    chrome="#E9ECF0",
    ribbon="#F5F6F8",
    panel="#FAFBFC",
    surface="#FFFFFF",
    hairline="#D6DAE0",
    hover="rgba(31,35,40,0.07)",
    pressed="rgba(31,35,40,0.12)",
    checked="#DCE6FB",
    checked_border="#2F6FED",  # the active tool must stand out: 4.2:1 on the ribbon
    text="#1F2328",
    text2="#5B6270",
    text3="#A3A9B3",
    accent="#2F6FED",
    on_accent="#FFFFFF",
    accent_soft="#DCE6FB",
    brand="#0E7C6B",
    on_brand="#FFFFFF",
    icon_ink="#2B3038",
    icon_accent="#2F6FED",
    icon_disabled="#B4B9C1",
    window="#F5F6F8",
    card="#FFFFFF",
    field="#FFFFFF",
    field_border="#C3C8D0",
    button="#E9EBEE",
    button_hover="#E1E4E8",
    button_pressed="#D6DADF",
    control_edge="#878E99",
    track="#DDE1E6",
    accent_fill="#2F6FED",  # white text 4.55:1
    accent_fill_hover="#2A63D6",
    link="#2A62DA",
    icon_muted="#737A86",
    placeholder="#6E7581",
    sidebar="#EEF0F3",
    menu="#FFFFFF",
    menu_border="#CDD1D7",
    tooltip="#FFFFFF",
    seg_selected="#FFFFFF",
    row_alt="#F7F8FA",
    scroll_thumb="rgba(31,35,40,0.32)",
    scroll_thumb_hover="rgba(31,35,40,0.50)",
    danger="#C4322A",
    warning="#A35A00",
    success="#16784A",
    danger_soft="#FCEBEA",
    warning_soft="#FFF3D9",
    success_soft="#E5F3EB",
    info_soft="#E6EEFD",
)

DARK = Palette(
    name="dark",
    dark=True,
    chrome="#1B1E23",
    ribbon="#23272D",
    panel="#1E2126",
    surface="#2A2F36",
    hairline="#343A42",
    hover="rgba(255,255,255,0.08)",
    pressed="rgba(255,255,255,0.14)",
    checked="#243A60",
    checked_border="#5B9BFF",  # 5.4:1 on the ribbon
    text="#E6E8EB",
    text2="#A0A7B2",
    text3="#5E6672",
    accent="#5B9BFF",
    on_accent="#0B1220",
    accent_soft="#263C61",
    brand="#0F8370",  # white text 4.67:1 (AA); pill vs chrome 3.58:1
    on_brand="#FFFFFF",
    icon_ink="#DDE1E6",
    icon_accent="#6FA8FF",
    icon_disabled="#5A616B",
    shadow="rgba(0,0,0,0.35)",
    window="#23272D",
    card="#2A2F36",
    field="#1B1E23",
    field_border="#4A515C",
    button="#353A42",
    button_hover="#3D434C",
    button_pressed="#474E58",
    control_edge="#7D8592",
    track="#3A4049",
    accent_fill="#3068DE",  # white text 5.05:1
    accent_fill_hover="#3A72E6",
    link="#6FA8FF",
    icon_muted="#8C939F",
    placeholder="#8E95A1",
    sidebar="#1B1E23",
    menu="#2C3038",
    menu_border="#454C57",
    tooltip="#2C3038",
    seg_selected="#3A4049",
    row_alt="#252930",
    scroll_thumb="rgba(230,232,235,0.30)",
    scroll_thumb_hover="rgba(230,232,235,0.48)",
    danger="#FF6F66",
    warning="#F0B13E",
    success="#4CC38A",
    danger_soft="#3D2426",
    warning_soft="#3A3119",
    success_soft="#1D3529",
    info_soft="#22324D",
)


@dataclass(frozen=True)
class Metrics:
    title_row_h: int = 38  # unified title row (traffic lights live here)
    traffic_light_inset: int = 78  # left space kept free for the window buttons
    tab_row_h: int = 30
    ribbon_h: int = 92  # page height incl. group captions
    large_icon: int = 32
    small_icon: int = 16
    radius: int = 6
    radius_small: int = 4
    font_pt_base: float = 13.0  # macOS system size
    font_pt_small: float = 11.0  # ribbon button labels
    font_pt_caption: float = 10.0  # ribbon group captions, status bar


METRICS = Metrics()
# Windows: QGIS's default font is the system's 9 pt Segoe UI at 96 dpi (12 px), and pt
# sizes are a third larger in pixels than on the Mac (72 dpi). The same pixel sizes as
# on the Mac, never below the 8 pt QGIS keeps on Windows; the caption row is native
# (no title row), the rows that hold text a little taller for Segoe UI's line height.
WIN_METRICS = replace(
    METRICS,
    title_row_h=0,
    traffic_light_inset=0,
    tab_row_h=30,
    ribbon_h=102,
    font_pt_base=9.0,
    font_pt_small=8.25,
    font_pt_caption=8.0,
)


def base_metrics() -> Metrics:
    """The metrics for this system at QGIS's default font size."""
    from .os_support import is_windows

    return WIN_METRICS if is_windows() else METRICS


def font_scale() -> float:
    """The application font QGIS applied, relative to the system's default (13 pt on
    macOS, 9 pt on Windows).

    QGIS 4.4 applies its font size (Settings > Options > General) with
    QApplication::setFont at start-up only ("restart required"), so the live
    application font, not the saved setting, is what widgets use (review C4).
    """
    try:
        from qgis.PyQt.QtWidgets import QApplication

        size = float(QApplication.font().pointSizeF())
    except (ImportError, TypeError, ValueError, RuntimeError):
        size = 0.0
    if size <= 0:
        return 1.0
    scale = size / base_metrics().font_pt_base
    if abs(scale - 1.0) < 0.01:
        return 1.0
    return max(0.75, min(1.75, scale))


def current_metrics() -> Metrics:
    """METRICS with text sizes (and the rows that hold text) following QGIS's font size."""
    base = base_metrics()
    s = font_scale()
    if abs(s - 1.0) < 0.01:
        return base
    floor = 8.0 if base is WIN_METRICS else 0.0  # QGIS's own minimum on Windows
    return replace(
        base,
        tab_row_h=max(base.tab_row_h, round(base.tab_row_h * s)) if floor else round(base.tab_row_h * s),
        ribbon_h=round(base.ribbon_h * max(1.0, s)),
        font_pt_base=round(base.font_pt_base * s, 1),
        font_pt_small=max(floor, round(base.font_pt_small * s, 1)),
        font_pt_caption=max(floor, round(base.font_pt_caption * s, 1)),
    )


def system_is_dark() -> bool:
    """True when the system is in Dark appearance (falls back to the palette)."""
    hints = QGuiApplication.styleHints()
    try:
        scheme = hints.colorScheme()
        if scheme == Qt.ColorScheme.Dark:
            return True
        if scheme == Qt.ColorScheme.Light:
            return False
    except AttributeError:  # very old Qt; not expected on QGIS 4
        pass
    window = QGuiApplication.palette().color(QPalette.ColorRole.Window)
    return window.lightness() < 128


def qgis_ui_theme() -> str:
    """The QGIS UI theme QGIS applied in this session; 'default' if none.

    QGIS 4.4 applies a theme chosen in Options only after a restart, so the
    saved UI/UITheme setting can name a theme that is not active yet; the live
    QgsApplication.themeName() is what is on screen (review C4)."""
    try:
        from qgis.core import QgsApplication

        return str(QgsApplication.themeName() or "default")
    except (ImportError, RuntimeError):
        return "default"


def windows_contrast_theme() -> bool:
    """Windows has a Contrast Theme on: forced colours the user chose, which Cartouche
    must not paint over (Qt then reports HighContrast, or an Unknown colour scheme)."""
    from .os_support import is_windows

    if not is_windows():
        return False
    try:
        return QGuiApplication.styleHints().accessibility().contrastPreference() == Qt.ContrastPreference.HighContrast
    except AttributeError:  # Qt < 6.10: under a contrast theme Qt reports no colour scheme
        pass
    try:
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Unknown
    except AttributeError:
        return False


def high_contrast() -> bool:
    """macOS Accessibility > Display > Increase contrast (Windows: see windows_contrast_theme)."""
    try:
        hints = QGuiApplication.styleHints().accessibility()
        return hints.contrastPreference() == Qt.ContrastPreference.HighContrast
    except AttributeError:  # Qt < 6.10
        return False


def _with_high_contrast(p: Palette) -> Palette:
    # separators, secondary text and disabled text all at least 3:1
    edge = "#8B949E" if p.dark else "#6E7681"
    thumb = "rgba(230,232,235,0.55)" if p.dark else "rgba(31,35,40,0.55)"
    thumb_hover = "rgba(230,232,235,0.75)" if p.dark else "rgba(31,35,40,0.75)"
    return replace(
        p,
        text2=p.text,
        text3=edge,
        hairline=edge,
        checked_border=p.accent,
        icon_disabled=edge,
        field_border=edge,
        menu_border=edge,
        icon_muted=p.text,
        scroll_thumb=thumb,
        scroll_thumb_hover=thumb_hover,
        extra={**p.extra, "high_contrast": True},
    )


def resolve(mode: str) -> Palette:
    """mode is 'auto', 'light' or 'dark'."""
    if mode == "light":
        base = LIGHT
    elif mode == "dark":
        base = DARK
    elif qgis_ui_theme() != "default":
        # A QGIS UI theme (Night Mapping, Blend of Gray, ...) sets the application
        # palette regardless of macOS appearance: match the theme, not macOS.
        # judge by the theme's text colour: light text means a dark theme
        # (Night Mapping), dark text a light one (Blend of Gray's panels)
        text = QGuiApplication.palette().color(QPalette.ColorRole.WindowText)
        base = DARK if text.lightness() > 128 else LIGHT
    else:
        base = DARK if system_is_dark() else LIGHT
    return _with_high_contrast(base) if high_contrast() else base
