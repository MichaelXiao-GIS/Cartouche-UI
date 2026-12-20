"""Cartouche settings, stored in the active QGIS profile under cartouche_ui/."""

from qgis.core import QgsSettings

PREFIX = "cartouche_ui/"

DEFAULTS = {
    "enabled": True,  # master switch
    "appearance": "auto",  # auto | light | dark
    "seamless_titlebar": True,  # title row drawn under a transparent macOS title bar (macOS only)
    "search_in_titlebar": True,  # move the QGIS Locator into the title row (Windows: off by default, see get)
    "absorb_plugin_toolbars": True,  # mirror plain plugin toolbars into the Plugins tab
    "ribbon_collapsed": False,
    "last_tab": "home",
    "modern_icons": True,  # Cartouche icons in menus, panels and dialogs
    "style_windows": True,  # restyle dialogs and other QGIS windows (and the panels' controls)
    "fit_docks": True,  # let panels of controls (Layer Styling...) fit a narrow dock
    "shown_toolbars": "",  # comma-separated toolbars the user turned back on while Cartouche was active
    "designer_ribbon": True,  # a ribbon in the Print Layout and report designer
    "designer_last_tab": "home",
    "designer_ribbon_collapsed": False,
    "designer_shown_toolbars": "",
    "hidden_toolbars": "",  # toolbars Cartouche hid this session (for a missed quit-time clean-up)  # designer toolbars the user turned back on while Cartouche was active
}


LEGACY_PREFIX = "contour_ui/"  # the plugin's earlier name, Contour UI


def migrate_legacy() -> bool:
    """Carry settings over from the earlier name once: copy contour_ui/* to
    cartouche_ui/* when there are none yet, then remove the old keys (they belong to
    this plugin). Returns True when something was carried over."""
    s = QgsSettings()
    s.beginGroup(PREFIX.rstrip("/"))
    have_new = bool(s.childKeys())
    s.endGroup()
    s.beginGroup(LEGACY_PREFIX.rstrip("/"))
    old = {k: s.value(k) for k in s.childKeys()}
    s.endGroup()
    if not old:
        return False
    if not have_new:
        for k, v in old.items():
            if k in DEFAULTS:
                s.setValue(PREFIX + k, v)
    s.remove(LEGACY_PREFIX.rstrip("/"))
    return not have_new


def get_set(key: str) -> set:
    raw = get(key) or ""
    if isinstance(raw, (list, tuple)):
        return {str(x) for x in raw if x}
    return {x for x in str(raw).split(",") if x}


def set_set(key: str, values) -> None:
    set(key, ",".join(sorted(v for v in values if v)))


# defaults that differ on Windows: the title row shares the tab row there, with no
# room to spare for QGIS's search field, which stays in the status bar
WINDOWS_DEFAULTS = {"search_in_titlebar": False}


def get(key: str):
    default = DEFAULTS[key]
    from .os_support import is_windows

    if is_windows():
        default = WINDOWS_DEFAULTS.get(key, default)
    value = QgsSettings().value(PREFIX + key, default)
    if isinstance(default, bool):
        if isinstance(value, str):
            return value.lower() in ("1", "true", "yes", "on")
        return bool(value)
    return value if value is not None else default


def set(key: str, value):  # noqa: A001 - mirrors QgsSettings API
    QgsSettings().setValue(PREFIX + key, value)
