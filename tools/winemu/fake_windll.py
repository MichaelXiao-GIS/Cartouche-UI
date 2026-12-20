"""A recording stand-in for ctypes.windll (dwmapi, user32), for macOS test runs.

It mimics what matters for correctness on Windows and is invisible on macOS:
  * functions are looked up as attributes (windll.dwmapi.DwmSetWindowAttribute);
  * argtypes / restype are plain attributes the caller should set (checked);
  * calls receive ctypes objects; byref()/pointer arguments are dereferenced
    so the recorded value is what Windows would read (COLORREF, BOOL, int);
  * HRESULTs: S_OK (0) or a configured failure (E_INVALIDARG 0x80070057) per
    attribute, to emulate an old Windows build that does not know an attribute;
  * DwmGetWindowAttribute writes back the last value set (or a configured
    default), like DWM.

Every call is appended to .calls as (dll, function, args...) so a test can check
that each set has a matching reset (the plugin's "no trace" rule).
"""

import ctypes

S_OK = 0
E_INVALIDARG = -2147024809  # 0x80070057 as a signed HRESULT


def _deref(arg, size=None):
    """Value a Windows API would read through a pointer argument."""
    obj = getattr(arg, "_obj", None)  # ctypes.byref(x) -> CArgObject with _obj
    if obj is not None:
        return getattr(obj, "value", bytes(obj))
    if isinstance(arg, ctypes._Pointer):
        return arg.contents.value
    if isinstance(arg, ctypes._SimpleCData):
        return arg.value
    return arg


class _Func:
    def __init__(self, dll, name, impl):
        self.dll, self.name, self._impl = dll, name, impl
        self.argtypes = None
        self.restype = ctypes.c_int

    def __call__(self, *args):
        if self.argtypes is None:
            # on 64-bit Windows an HWND passed without argtypes is truncated to
            # a 32-bit int by ctypes: always declare argtypes (rule from macos.py)
            raise AssertionError(f"{self.dll}.{self.name} called without argtypes")
        if len(args) != len(self.argtypes):
            raise TypeError(f"{self.name}: {len(args)} args, argtypes has {len(self.argtypes)}")
        return self._impl(*args)


class _Dll:
    def __init__(self, owner, name):
        self._owner, self._name = owner, name
        self._funcs = {}

    def __getattr__(self, fname):
        if fname.startswith("_"):
            raise AttributeError(fname)
        impl = getattr(self._owner, f"_{self._name}_{fname}", None)
        if impl is None:
            raise AttributeError(f"function '{fname}' not found")  # like ctypes
        f = self._funcs.get(fname)
        if f is None:
            f = self._funcs[fname] = _Func(self._name, fname, impl)
        return f


class FakeWindll:
    def __init__(self, build=22631, unsupported=(), windows=(0x10010,)):
        self.build = build  # Windows 11 23H2; 19045 = Windows 10 22H2
        self.unsupported = set(unsupported)  # DWMWA ids that fail with E_INVALIDARG
        self.windows = None if windows is None else set(windows)  # valid HWNDs (None: any non-zero)
        self.attrs = {}  # (hwnd, attr) -> value
        self.calls = []
        self.dwmapi = _Dll(self, "dwmapi")
        self.user32 = _Dll(self, "user32")

    # dwmapi -------------------------------------------------------------------
    def _dwmapi_DwmSetWindowAttribute(self, hwnd, attr, pvalue, size):  # noqa: N802
        hwnd, attr, size = _deref(hwnd), _deref(attr), _deref(size)
        value = _deref(pvalue)
        self.calls.append(("dwmapi", "DwmSetWindowAttribute", hwnd, attr, value, size))
        if not self._valid(hwnd) or attr in self.unsupported or size != 4:
            return E_INVALIDARG
        if attr in (35, 34, 36) and self.build < 22000:  # caption/border/text colour: Windows 11 only
            return E_INVALIDARG
        self.attrs[(hwnd, attr)] = value
        return S_OK

    def _dwmapi_DwmGetWindowAttribute(self, hwnd, attr, pvalue, size):  # noqa: N802
        hwnd, attr = _deref(hwnd), _deref(attr)
        self.calls.append(("dwmapi", "DwmGetWindowAttribute", hwnd, attr))
        if not self._valid(hwnd) or attr in self.unsupported or (hwnd, attr) not in self.attrs:
            return E_INVALIDARG
        obj = getattr(pvalue, "_obj", None)
        if obj is not None:
            obj.value = self.attrs[(hwnd, attr)]
        return S_OK

    # user32 -------------------------------------------------------------------
    def _user32_IsWindow(self, hwnd):  # noqa: N802
        hwnd = _deref(hwnd)
        self.calls.append(("user32", "IsWindow", hwnd))
        return 1 if self._valid(hwnd) else 0

    def _user32_GetAncestor(self, hwnd, flags):  # noqa: N802
        hwnd = _deref(hwnd)
        self.calls.append(("user32", "GetAncestor", hwnd, _deref(flags)))
        return hwnd if self._valid(hwnd) else 0

    def _valid(self, hwnd):
        return bool(hwnd) and (self.windows is None or hwnd in self.windows)

    # helpers for tests ----------------------------------------------------------
    def sets(self):
        return [c for c in self.calls if c[1] == "DwmSetWindowAttribute"]
