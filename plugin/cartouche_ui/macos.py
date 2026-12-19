"""The one AppKit property Cartouche sets directly: NSWindow.titleVisibility.

Qt's cocoa plugin never reads or writes titleVisibility (checked against every
source file of qtbase 6.11.3 src/plugins/platforms/cocoa; see
research/03-macos-native.md, section 3.4), so setting it cannot fight Qt. The
window's title *string* is untouched: Mission Control, the Window menu and
VoiceOver keep reading it. Cartouche draws the same text in its own title row.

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
