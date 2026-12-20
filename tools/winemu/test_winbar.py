"""Unit tests for plugin/cartouche_ui/winbar.py (the Windows 11 title-bar bridge), on
macOS, with a recording stand-in for ctypes.windll:

    tools/qpy.sh -m unittest -v tools/winemu/test_winbar.py

Widgets are stubs exposing what the bridge reads (isWindow, windowHandle, testAttribute,
winId)."""

import ctypes
import os
import sys
import types
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "plugin"))
from fake_windll import FakeWindll  # noqa: E402

from cartouche_ui import winbar as W  # noqa: E402

BIG_HWND = 0x7FF6_1234_5678  # more than 32 bits: catches HWND truncation


class Stub:
    def __init__(self, hwnd=BIG_HWND, native=True, created=True, window=True):
        self._hwnd, self._native, self._created, self._window = hwnd, native, created, window

    def isWindow(self):  # noqa: N802
        return self._window

    def windowHandle(self):  # noqa: N802
        return object() if self._native else None

    def testAttribute(self, _attr):  # noqa: N802
        return self._created

    def winId(self):  # noqa: N802
        return self._hwnd


class _Sys(types.ModuleType):
    def __getattr__(self, n):
        return getattr(sys, n)


class _Ct(types.ModuleType):
    def __getattr__(self, n):
        return getattr(ctypes, n)


class WinbarTests(unittest.TestCase):
    def setUp(self):
        self.real = (W.sys, W.ctypes, W.build_override)
        self.fake = FakeWindll(build=22631, windows={BIG_HWND})
        winsys = _Sys("sys")
        winsys.platform = "win32"
        ct = _Ct("ctypes")
        ct.windll = self.fake
        W.sys, W.ctypes, W.build_override = winsys, ct, 22631
        W.reset_for_tests()

    def tearDown(self):
        W.sys, W.ctypes, W.build_override = self.real
        W.reset_for_tests()

    def test_colorref_byte_order(self):
        self.assertEqual(W.colorref("#336699"), 0x00996633)
        self.assertEqual(W.colorref("#F5F6F8"), 0x00F8F6F5)

    def test_set_then_reset_is_stock(self):
        w = Stub()
        self.assertTrue(W.set_caption(w, "#E9ECF0", "#1F2328"))
        self.assertTrue(W.reset_caption(w))
        attrs = self.fake.attrs
        self.assertEqual(attrs[(BIG_HWND, W.DWMWA_CAPTION_COLOR)], W.DWMWA_COLOR_DEFAULT)
        self.assertEqual(attrs[(BIG_HWND, W.DWMWA_TEXT_COLOR)], W.DWMWA_COLOR_DEFAULT)
        first = self.fake.sets()[0]
        self.assertEqual((first[3], first[4]), (W.DWMWA_CAPTION_COLOR, 0x00F0ECE9))

    def test_never_touches_dark_mode_attribute(self):
        w = Stub()
        W.set_caption(w, "#1B1E23", "#E6E8EB")
        W.reset_caption(w)
        self.assertTrue(all(c[3] in (W.DWMWA_CAPTION_COLOR, W.DWMWA_TEXT_COLOR) for c in self.fake.sets()))

    def test_hwnd_not_truncated_and_size_is_4(self):
        W.set_caption(Stub(), "#000000", "#FFFFFF")
        _, _, hwnd, _, _, size = self.fake.sets()[0]
        self.assertEqual(hwnd, BIG_HWND)
        self.assertEqual(size, 4)

    def test_argtypes_declared(self):
        W.set_caption(Stub(), "#000000", "#FFFFFF")  # the fake raises without argtypes
        f = self.fake.dwmapi.DwmSetWindowAttribute
        self.assertEqual(f.argtypes[0], ctypes.c_void_p)
        self.assertEqual(f.restype, ctypes.c_long)

    def test_windows10_not_attempted(self):
        W.build_override = 19045
        self.assertFalse(W.available())
        self.assertFalse(W.set_caption(Stub(), "#000000", "#FFFFFF"))
        self.assertEqual(self.fake.sets(), [])

    def test_failure_is_false_not_exception(self):
        self.fake.unsupported.add(W.DWMWA_CAPTION_COLOR)
        self.assertFalse(W.set_caption(Stub(), "#000000", "#FFFFFF"))

    def test_only_created_top_levels(self):
        for stub in (Stub(hwnd=0x1234), Stub(native=False), Stub(created=False), Stub(window=False)):
            self.assertFalse(W.set_caption(stub, "#000000", "#FFFFFF"))
        self.assertEqual(self.fake.sets(), [])

    def test_bad_colour(self):
        self.assertFalse(W.set_caption(Stub(), "teal", "#FFFFFF"))

    def test_api_exception_is_swallowed(self):
        self.fake._dwmapi_DwmSetWindowAttribute = lambda *a: (_ for _ in ()).throw(OSError("access violation"))
        W.reset_for_tests()
        self.assertFalse(W.set_caption(Stub(), "#000000", "#FFFFFF"))


class RealVersionGate(unittest.TestCase):
    """No build_override: the gate as it runs inside qgis-bin.exe, which has no Windows
    10 manifest, so GetVersionExW (sys.getwindowsversion().build) says Windows 8."""

    def setUp(self):
        self.real = (W.sys, W.ctypes, W.build_override)
        self.fake = FakeWindll(build=22631, windows={BIG_HWND})
        ct = _Ct("ctypes")
        ct.windll = self.fake
        W.ctypes, W.build_override = ct, None
        W.reset_for_tests()

    def tearDown(self):
        W.sys, W.ctypes, W.build_override = self.real
        W.reset_for_tests()

    def _sys(self, build, platform_version):
        winsys = _Sys("sys")
        winsys.platform = "win32"
        winsys.getwindowsversion = lambda: types.SimpleNamespace(major=6, minor=2, build=build, platform_version=platform_version)
        return winsys

    def test_windows11_behind_an_unmanifested_exe(self):
        W.sys = self._sys(9200, (10, 0, 22631))
        self.assertTrue(W.available())
        self.assertTrue(W.set_caption(Stub(), "#E9ECF0", "#1F2328"))

    def test_windows10_behind_an_unmanifested_exe(self):
        W.sys = self._sys(9200, (10, 0, 19045))
        self.assertFalse(W.available())
        self.assertFalse(W.set_caption(Stub(), "#E9ECF0", "#1F2328"))


class NotWindows(unittest.TestCase):
    def test_macos_makes_no_call(self):
        W.reset_for_tests()
        self.assertFalse(W.available())
        self.assertFalse(W.set_caption(Stub(), "#000000", "#FFFFFF"))
        self.assertFalse(W.reset_caption(Stub()))
        W.reset_for_tests()


if __name__ == "__main__":
    unittest.main()
