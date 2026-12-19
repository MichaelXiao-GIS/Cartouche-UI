"""The two AppKit properties Cartouche sets directly.

NSWindow.titleVisibility (main window): Qt's cocoa plugin never reads or writes it
(checked against every source file of qtbase 6.11.3 src/plugins/platforms/cocoa;
see research/03-macos-native.md, section 3.4), so setting it cannot fight Qt. The
window's title *string* is untouched: Mission Control, the Window menu and
VoiceOver keep reading it. Cartouche draws the same text in its own title row.

NSWindow.backgroundColor (restyled dialogs and windows): with Qt's own
NoTitleBarBackgroundHint the title bar is see-through and shows this colour, so
it can match the grey below it. Qt never sets it; it only reads it, and answers
clearColor itself for frameless translucent windows and popups
(qtbase 6.11.3 qnswindow.mm:285-303). Cartouche sets it only on a window that
still has AppKit's default (windowBackgroundColor) and puts that default back.

Rules kept here, because an Objective-C exception would abort QGIS:
  * every objc_msgSend is cast to an exact prototype (no varargs);
  * every selector is checked with respondsToSelector: first;
  * the NSWindow pointer is re-resolved from winId() on every call, never cached
    (Qt may recreate the NSWindow);
  * main thread only; anything unexpected returns False instead of raising.
"""

import sys

_IMPL = None


def _impl():
    global _IMPL
    if _IMPL is None:
        _IMPL = _Cocoa() if sys.platform == "darwin" else False
    return _IMPL


class _Cocoa:
    def __init__(self):
        import ctypes
        from ctypes import c_bool, c_char_p, c_long, c_void_p

        self.ct = ctypes
        self.c_bool, self.c_long, self.c_void_p = c_bool, c_long, c_void_p
        objc = ctypes.cdll.LoadLibrary("/usr/lib/libobjc.A.dylib")
        objc.objc_getClass.restype = c_void_p
        objc.objc_getClass.argtypes = [c_char_p]
        objc.sel_registerName.restype = c_void_p
        objc.sel_registerName.argtypes = [c_char_p]
        self.objc = objc
        self.send_addr = ctypes.cast(objc.objc_msgSend, c_void_p).value
        self._protos = {}

    def msg(self, restype, *argtypes):
        key = (restype, argtypes)
        fn = self._protos.get(key)
        if fn is None:
            fn = self.ct.CFUNCTYPE(restype, self.c_void_p, self.c_void_p, *argtypes)(self.send_addr)
            self._protos[key] = fn
        return fn

    def sel(self, name):
        return self.objc.sel_registerName(name.encode())

    def cls(self, name):
        return self.objc.objc_getClass(name.encode())

    def responds(self, obj, selector):
        return bool(obj) and bool(self.msg(self.c_bool, self.c_void_p)(obj, self.sel("respondsToSelector:"), self.sel(selector)))

    def is_kind(self, obj, name):
        return bool(obj) and bool(self.msg(self.c_bool, self.c_void_p)(obj, self.sel("isKindOfClass:"), self.cls(name)))

    def main_thread(self):
        return bool(self.msg(self.c_bool)(self.cls("NSThread"), self.sel("isMainThread")))

    def nswindow(self, widget):
        top = widget.window()
        if top is None or top.windowHandle() is None:
            return None
        view = int(top.winId())  # a top-level is always native: this creates nothing new
        if not view or not self.is_kind(view, "NSView") or not self.responds(view, "window"):
            return None
        win = self.msg(self.c_void_p)(view, self.sel("window"))
        return win if self.is_kind(win, "NSWindow") else None


def set_title_hidden(widget, hidden: bool) -> bool:
    """Hide or show the title text AppKit draws for widget's window. True on success."""
    cocoa = _impl()
    if not cocoa:
        return False
    try:
        if not cocoa.main_thread():
            return False
        win = cocoa.nswindow(widget)
        if not win or not cocoa.responds(win, "setTitleVisibility:"):
            return False
        cocoa.msg(None, cocoa.c_long)(win, cocoa.sel("setTitleVisibility:"), 1 if hidden else 0)
        return True
    except Exception:  # noqa: BLE001 - never let a bridge problem reach QGIS
        return False


def title_double_click_action() -> str:
    """The user's "double-click a window's title bar to" choice (System Settings >
    Desktop & Dock): "Maximize" (zoom, the default), "Fill", "Minimize" or "None".
    Read-only; falls back to "Maximize"."""
    cocoa = _impl()
    if not cocoa:
        return "Maximize"
    try:
        c_void_p, c_bool = cocoa.c_void_p, cocoa.c_bool
        from ctypes import c_char_p

        defaults = cocoa.msg(c_void_p)(cocoa.cls("NSUserDefaults"), cocoa.sel("standardUserDefaults"))
        if not defaults:
            return "Maximize"

        def key(name):
            return cocoa.msg(c_void_p, c_char_p)(cocoa.cls("NSString"), cocoa.sel("stringWithUTF8String:"), name)

        value = cocoa.msg(c_void_p, c_void_p)(defaults, cocoa.sel("stringForKey:"), key(b"AppleActionOnDoubleClick"))
        if value:
            text = cocoa.msg(c_char_p)(value, cocoa.sel("UTF8String"))
            if text:
                return text.decode("utf-8", "replace")
        if cocoa.msg(c_bool, c_void_p)(defaults, cocoa.sel("boolForKey:"), key(b"AppleMiniaturizeOnDoubleClick")):
            return "Minimize"
    except Exception:  # noqa: BLE001
        pass
    return "Maximize"


def title_hidden(widget):
    """True/False for widget's window titleVisibility, None if it cannot be read."""
    cocoa = _impl()
    if not cocoa:
        return None
    try:
        win = cocoa.nswindow(widget) if cocoa.main_thread() else None
        if not win or not cocoa.responds(win, "titleVisibility"):
            return None
        return cocoa.msg(cocoa.c_long)(win, cocoa.sel("titleVisibility")) == 1
    except Exception:  # noqa: BLE001
        return None


def _color_components(cocoa, color):
    """(r, g, b, a) of an NSColor in sRGB, or None."""
    from ctypes import byref, c_double

    srgb_space = cocoa.msg(cocoa.c_void_p)(cocoa.cls("NSColorSpace"), cocoa.sel("sRGBColorSpace"))
    if not srgb_space or not cocoa.responds(color, "colorUsingColorSpace:"):
        return None
    conv = cocoa.msg(cocoa.c_void_p, cocoa.c_void_p)(color, cocoa.sel("colorUsingColorSpace:"), srgb_space)
    if not conv or not cocoa.responds(conv, "getRed:green:blue:alpha:"):
        return None
    r, g, b, a = c_double(), c_double(), c_double(), c_double()
    from ctypes import POINTER

    ptr = POINTER(c_double)
    cocoa.msg(None, ptr, ptr, ptr, ptr)(conv, cocoa.sel("getRed:green:blue:alpha:"), byref(r), byref(g), byref(b), byref(a))
    return (r.value, g.value, b.value, a.value)


def window_background(widget):
    """'#rrggbb' of widget's window background colour, 'default' if it is AppKit's
    windowBackgroundColor, None if it cannot be read."""
    cocoa = _impl()
    if not cocoa:
        return None
    try:
        win = cocoa.nswindow(widget) if cocoa.main_thread() else None
        if not win or not cocoa.responds(win, "backgroundColor"):
            return None
        current = cocoa.msg(cocoa.c_void_p)(win, cocoa.sel("backgroundColor"))
        default = cocoa.msg(cocoa.c_void_p)(cocoa.cls("NSColor"), cocoa.sel("windowBackgroundColor"))
        if current and default and cocoa.msg(cocoa.c_bool, cocoa.c_void_p)(current, cocoa.sel("isEqual:"), default):
            return "default"
        rgba = _color_components(cocoa, current) if current else None
        if rgba is None:
            return None
        return "#{:02x}{:02x}{:02x}".format(*(round(c * 255) for c in rgba[:3]))
    except Exception:  # noqa: BLE001
        return None


def set_window_background(widget, rgb, only_if_default: bool = True) -> bool:
    """Set widget's window background colour to rgb ('#rrggbb'). With only_if_default,
    a window whose colour someone else set is left alone. True on success."""
    cocoa = _impl()
    if not cocoa:
        return False
    try:
        if not cocoa.main_thread():
            return False
        win = cocoa.nswindow(widget)
        if not win or not cocoa.responds(win, "setBackgroundColor:") or not cocoa.responds(win, "backgroundColor"):
            return False
        if only_if_default and window_background(widget) != "default":
            return False
        rgb = rgb.lstrip("#")
        r, g, b = (int(rgb[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
        color = _color_in_window_space(cocoa, win, r, g, b)
        if not color:
            return False
        cocoa.msg(None, cocoa.c_void_p)(win, cocoa.sel("setBackgroundColor:"), color)
        return True
    except Exception:  # noqa: BLE001
        return False


def _color_in_window_space(cocoa, win, r, g, b):
    """An NSColor with these components in the window's own colour space, the space
    Qt tags its pixels with (qnsview_drawing.mm:72-75, qcocoabackingstore.mm:25-29),
    so AppKit shows the title bar exactly like Qt's content; an sRGB colour would
    be colour-matched and come out a few levels lighter on a display with another
    tone curve (review native-3). Falls back to sRGB."""
    from ctypes import POINTER, c_double

    ns_color = cocoa.cls("NSColor")
    space = cocoa.msg(cocoa.c_void_p)(win, cocoa.sel("colorSpace")) if cocoa.responds(win, "colorSpace") else None
    if (
        space
        and cocoa.responds(space, "numberOfColorComponents")
        and cocoa.responds(space, "colorSpaceModel")
        and cocoa.msg(cocoa.c_long)(space, cocoa.sel("numberOfColorComponents")) == 3
        and cocoa.msg(cocoa.c_long)(space, cocoa.sel("colorSpaceModel")) == 1  # NSColorSpaceModelRGB
        and cocoa.responds(ns_color, "colorWithColorSpace:components:count:")
    ):
        comps = (c_double * 4)(r, g, b, 1.0)
        color = cocoa.msg(cocoa.c_void_p, cocoa.c_void_p, POINTER(c_double), cocoa.c_long)(ns_color, cocoa.sel("colorWithColorSpace:components:count:"), space, comps, 4)
        if color:
            return color
    if not cocoa.responds(ns_color, "colorWithSRGBRed:green:blue:alpha:"):
        return None
    return cocoa.msg(cocoa.c_void_p, c_double, c_double, c_double, c_double)(ns_color, cocoa.sel("colorWithSRGBRed:green:blue:alpha:"), r, g, b, 1.0)


def window_level(widget):
    """widget's window level (NSWindowLevel), None if it cannot be read."""
    cocoa = _impl()
    if not cocoa:
        return None
    try:
        win = cocoa.nswindow(widget) if cocoa.main_thread() else None
        if not win or not cocoa.responds(win, "level"):
            return None
        return int(cocoa.msg(cocoa.c_long)(win, cocoa.sel("level")))
    except Exception:  # noqa: BLE001
        return None


def set_window_level(widget, level: int) -> bool:
    """Put widget's window back at a level it had (Qt's setWindowFlags recomputes the
    level and drops an exec()'d dialog from AppKit's modal level; review
    flags-modal-level-drop)."""
    cocoa = _impl()
    if not cocoa:
        return False
    try:
        if not cocoa.main_thread():
            return False
        win = cocoa.nswindow(widget)
        if not win or not cocoa.responds(win, "setLevel:"):
            return False
        cocoa.msg(None, cocoa.c_long)(win, cocoa.sel("setLevel:"), int(level))
        return True
    except Exception:  # noqa: BLE001
        return False


def reset_window_background(widget) -> bool:
    """Give widget's window AppKit's default background colour back."""
    cocoa = _impl()
    if not cocoa:
        return False
    try:
        if not cocoa.main_thread():
            return False
        win = cocoa.nswindow(widget)
        if not win or not cocoa.responds(win, "setBackgroundColor:"):
            return False
        default = cocoa.msg(cocoa.c_void_p)(cocoa.cls("NSColor"), cocoa.sel("windowBackgroundColor"))
        if not default:
            return False
        cocoa.msg(None, cocoa.c_void_p)(win, cocoa.sel("setBackgroundColor:"), default)
        return True
    except Exception:  # noqa: BLE001
        return False
