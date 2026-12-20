"""Windows 11 title bars: the Windows counterpart of the title-bar part of macos.py.

DwmSetWindowAttribute(hwnd, DWMWA_CAPTION_COLOR / DWMWA_TEXT_COLOR, &COLORREF) colours a
window's caption; DWMWA_COLOR_DEFAULT (0xFFFFFFFF) gives it back to the system, which is
exactly stock: Qt never sets these two attributes (it sets only the immersive dark mode
attribute, which Cartouche never touches). Windows 10 does not know them, so nothing is
attempted below build 22000 and the caption stays as Windows draws it.

Safety rules, as in macos.py:
* argument and return types declared once, exactly (an HWND passed without argtypes is
  truncated to 32 bits by ctypes on 64-bit Windows), with fixed-width types;
* the HWND is read from winId() on every call and never kept: Qt recreates native
  windows (a panel docked and floated again, a 3D view added), and only for a top-level
  that already has its native window (winId() on anything else would create one);
* main thread only; anything unexpected returns False instead of raising.
"""

import ctypes  # at module level: a test hook may give this module its own ctypes
import sys

DWMWA_CAPTION_COLOR = 35
DWMWA_TEXT_COLOR = 36
DWMWA_COLOR_DEFAULT = 0xFFFFFFFF
WIN11_BUILD = 22000

_API = None
build_override = None  # tests: pretend to be this Windows build


def _windows_build() -> int:
    """The real Windows build. Not sys.getwindowsversion().build alone: that comes from
    GetVersionExW, which tells an executable without a Windows 10 compatibility manifest
    (QGIS's qgis-bin.exe has none) that it runs on Windows 8, build 9200 (review RW-1).
    Qt reads the version with RtlGetVersion; Python's platform_version comes from
    kernel32.dll's file version."""
    if build_override is not None:
        return build_override
    try:
        from qgis.PyQt.QtCore import QOperatingSystemVersion as V

        cur = V.current()
        if cur.type() == V.OSType.Windows and cur.majorVersion() >= 10:
            return cur.microVersion()
    except Exception:  # noqa: BLE001
        pass
    try:
        v = sys.getwindowsversion()
    except AttributeError:  # not Windows
        return 0
    pv = getattr(v, "platform_version", None) or (0, 0, 0)
    return max(v.build, pv[2] if len(pv) > 2 else 0)


def _api():
    global _API
    if _API is None:
        _API = False
        if sys.platform != "win32":
            return _API
        try:
            # Cartouche's own library handles: argtypes set on ctypes.windll's shared
            # function objects would apply to every other Python caller in QGIS (RW-3)
            dwm, user32 = _load("dwmapi"), _load("user32")
            hwnd_t, dword, hresult = ctypes.c_void_p, ctypes.c_uint32, ctypes.c_long
            set_attr = dwm.DwmSetWindowAttribute
            set_attr.argtypes = [hwnd_t, dword, ctypes.c_void_p, dword]
            set_attr.restype = hresult
            is_window = user32.IsWindow
            is_window.argtypes = [hwnd_t]
            is_window.restype = ctypes.c_int
            _API = {"ct": ctypes, "set": set_attr, "is_window": is_window}
        except Exception:  # noqa: BLE001 - no DWM: title bars stay as Windows draws them
            _API = False
    return _API


def _load(name):
    """A private instance of a system DLL. ctypes.WinDLL exists only on Windows; elsewhere
    only a test stand-in (tools/winemu) offers DLLs, as attributes of .windll."""
    loader = getattr(ctypes, "WinDLL", None)
    if loader is None:
        return getattr(ctypes.windll, name)  # AttributeError without a stand-in: no DWM
    return loader(name)


def frame_matches(dark: bool) -> bool:
    """True when a caption of Cartouche's colour (dark or light) suits the caption buttons
    Windows will draw. Their glyphs follow DWM's immersive dark mode, which Qt sets (and
    Cartouche never touches) only when Windows is in dark mode AND QGIS's palette is dark
    (qwindowswindow.cpp shouldApplyDarkFrame). A dark caption under light glyph mode, or
    the reverse, would hide minimise, maximise and close (review RW-2)."""
    try:
        from qgis.PyQt.QtCore import Qt
        from qgis.PyQt.QtGui import QGuiApplication, QPalette

        pal = QGuiApplication.palette()
        palette_dark = pal.color(QPalette.ColorRole.WindowText).lightness() > pal.color(QPalette.ColorRole.Window).lightness()
        frame_dark = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark and palette_dark
        return frame_dark == bool(dark)
    except Exception:  # noqa: BLE001
        return False


def reset_for_tests():
    global _API
    _API = None


def available() -> bool:
    """True where caption colours can be set (Windows 11)."""
    return bool(_api()) and _windows_build() >= WIN11_BUILD


def colorref(hex_rgb: str) -> int:
    """'#RRGGBB' -> COLORREF 0x00BBGGRR."""
    h = hex_rgb.lstrip("#")[:6]
    if len(h) != 6:
        raise ValueError(hex_rgb)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


def _main_thread() -> bool:
    try:
        from qgis.PyQt.QtCore import QCoreApplication, QThread

        app = QCoreApplication.instance()
        return app is None or QThread.currentThread() == app.thread()
    except ImportError:
        return True


def _hwnd(w):
    """The HWND of top-level w, only if its native window exists already."""
    from qgis.PyQt.QtCore import Qt

    if w is None or not w.isWindow() or w.windowHandle() is None or not w.testAttribute(Qt.WidgetAttribute.WA_WState_Created):
        return None
    return int(w.winId()) or None


def _set(w, attr, value) -> bool:
    if not available():
        return False
    try:
        if not _main_thread():
            return False
        api = _api()
        hwnd = _hwnd(w)
        if not hwnd or not api["is_window"](hwnd):
            return False
        ct = api["ct"]
        v = ct.c_uint32(value)
        return api["set"](hwnd, attr, ct.byref(v), ct.sizeof(v)) == 0
    except Exception:  # noqa: BLE001 - never let a bridge problem reach QGIS
        return False


def set_caption(w, background: str, text: str) -> bool:
    """Colour w's title bar; True if Windows took the background colour."""
    try:
        ok = _set(w, DWMWA_CAPTION_COLOR, colorref(background))
        if ok:
            _set(w, DWMWA_TEXT_COLOR, colorref(text))
        return ok
    except ValueError:
        return False


def reset_caption(w) -> bool:
    """Give w's title bar back to Windows."""
    a = _set(w, DWMWA_CAPTION_COLOR, DWMWA_COLOR_DEFAULT)
    b = _set(w, DWMWA_TEXT_COLOR, DWMWA_COLOR_DEFAULT)
    return a and b
