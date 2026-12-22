"""Measure ribbon pages for the QGIS scroll test.

A page fails when its vertical range is not 0, a wheel turn moved its content up or
down, or a visible button or caption is cut off by the page, squeezed below the height
it needs, or drawn over another one.
"""

import os

from qgis.PyQt.QtCore import QPoint, QPointF, QRect, Qt
from qgis.PyQt.QtGui import QWheelEvent
from qgis.PyQt.QtWidgets import QApplication, QLabel, QToolButton


def pump(n=6):
    for _ in range(n):
        QApplication.processEvents()


def wheel(target, dx, dy, trackpad):
    pos = QPointF(target.rect().center())
    gpos = QPointF(target.mapToGlobal(target.rect().center()))
    P = Qt.ScrollPhase
    steps = [(P.ScrollBegin, 0, 0), (P.ScrollUpdate, dx, dy), (P.ScrollUpdate, dx, dy), (P.ScrollEnd, 0, 0)] if trackpad else [(P.NoScrollPhase, dx, dy)]
    for phase, x, y in steps:
        pixel = QPoint(x, y) if trackpad else QPoint()
        ev = QWheelEvent(pos, gpos, pixel, QPoint(x * 2, y * 2) if trackpad else QPoint(x, y),
                         Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, phase, False)
        QApplication.sendEvent(target, ev)
    pump(2)


def measure(page):
    inner, vp = page.widget(), page.viewport()
    v, h = page.verticalScrollBar(), page.horizontalScrollBar()
    v.setValue(0)
    h.setValue(0)
    buttons = [b for b in inner.findChildren(QToolButton) if b.isVisible()]
    captions = [c for c in inner.findChildren(QLabel) if c.isVisible()]
    out = {
        "contentMin": inner.minimumSizeHint().height(), "contentHint": inner.sizeHint().height(),
        "contentH": inner.height(), "viewportH": vp.height(), "pageH": page.height(),
        "contentW": inner.width(), "viewportW": vp.width(),
        "vMax": v.maximum(), "hMax": h.maximum(), "hBarShown": h.isVisible(),
        "tallestGroupMin": max((g.minimumSizeHint().height() for g in page.groups if g.isVisible()), default=0),
        "captionH": sorted({c.height() for c in captions}), "captionHint": sorted({c.sizeHint().height() for c in captions}),
    }
    largest = [b for b in buttons if b.objectName() == "CartoucheLargeButton"]
    small = [b for b in buttons if b.objectName() == "CartoucheSmallButton"]
    out["large"] = {"h": sorted({b.height() for b in largest}), "hint": sorted({b.sizeHint().height() for b in largest})}
    out["small"] = {"h": sorted({b.height() for b in small}), "hint": sorted({b.sizeHint().height() for b in small})}
    # cut off: any visible button or caption not wholly inside the content, or the content's
    # bottom outside the page; overlaps: two of them in one group sharing pixels
    problems = []
    room = QRect(0, 0, inner.width(), vp.height())
    rects = []
    for w in buttons + captions:
        r = QRect(w.mapTo(inner, QPoint(0, 0)), w.size())
        name = (w.text() or w.objectName()).replace("\n", " ")
        if r.top() < 0 or r.bottom() > room.bottom():
            problems.append(f"cut: {name} {r.top()}..{r.bottom()} of {room.height()}")
        if w.height() < w.sizeHint().height():
            problems.append(f"squeezed: {name} {w.height()} < {w.sizeHint().height()}")
        rects.append((name, r))
    for i, (n1, r1) in enumerate(rects):
        for n2, r2 in rects[i + 1:]:
            s = r1.intersected(r2)
            if not s.isEmpty():
                problems.append(f"overlap: {n1} / {n2} {s.height()} px")
    out["problems"] = problems[:12]
    moved = {}
    # the biggest vertical move seen on either target, in either direction
    targets = {"page": vp}
    enabled = next((b for b in buttons if b.isEnabled()), None)
    if enabled is not None:
        targets["button"] = enabled
    for tname, t in targets.items():
        for kind, trackpad in (("trackpad", True), ("mouse", False)):
            for dname, dx, dy in (("down", 0, -120), ("up", 0, 120), ("diag", -40, -60), ("side", -120, 0)):
                v.setValue(0)
                h.setValue(0)
                y0 = inner.y()
                wheel(t, dx, dy, trackpad)
                moved[f"{tname}/{kind}/{dname}"] = [h.value(), inner.y() - y0]
    v.setValue(0)
    h.setValue(0)
    out["wheel"] = moved
    out["movedVertically"] = sorted(k for k, m in moved.items() if m[1] != 0)
    return out


def run_window(name, window, chrome, widths, out_dir, label, height=700):
    """Every tab at every width. Returns ({width: measurements}, [failures])."""
    res, failures = {}, []
    for width in widths:
        window.resize(width, height)
        pump()
        at = res.setdefault(str(width), {"actualWidth": window.width(), "pages": {}})
        for tab, btn in chrome.tab_buttons.items():
            btn.setChecked(True)
            pump()
            page = chrome.pages[tab]
            m = measure(page)
            at["pages"][tab] = m
            if m["vMax"] or m["movedVertically"] or m["problems"]:
                failures.append(
                    f"{name} {width} {tab}: vMax {m['vMax']}, moved {len(m['movedVertically'])}, {'; '.join(m['problems'][:3])}")
        first = next(iter(chrome.tab_buttons.values()))
        first.setChecked(True)
        pump()
        at["chromeH"] = chrome.height()
        chrome.grab().save(os.path.join(out_dir, f"{label}-ribbon-{name}-{width}.png"))
    return res, failures
