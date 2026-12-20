"""Which operating system Cartouche runs on, in one place.

Cartouche supports QGIS on macOS and on Windows; elsewhere it stays inactive. The
checks read sys.platform at call time (never at import), so a test hook that gives the
plugin's modules another `sys` (tools: Windows emulation on a Mac) is honoured.
"""

import sys


def is_mac() -> bool:
    return sys.platform == "darwin"


def is_windows() -> bool:
    return sys.platform == "win32"


def supported() -> bool:
    return is_mac() or is_windows()


def name() -> str:
    """The system's name as users know it, for messages and settings."""
    if is_windows():
        return "Windows"
    if is_mac():
        return "macOS"
    return sys.platform


def safe_mode_key() -> str:
    """The key that, held while QGIS starts, skips Cartouche for the session. On
    Windows, holding Alt while double-clicking a shortcut opens its Properties
    instead of starting QGIS, so Shift works there too."""
    return "Shift or Alt" if is_windows() else "Option"


def safe_mode_held(modifiers) -> bool:
    from qgis.PyQt.QtCore import Qt

    keys = Qt.KeyboardModifier.AltModifier
    if is_windows():
        keys = keys | Qt.KeyboardModifier.ShiftModifier
    return bool(modifiers & keys)
