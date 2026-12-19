"""Render a contact sheet of Cartouche icons (headless).

    tools/qpy.sh tools/icon_sheet.py [--keys k1,k2,...] [--out sheet.png] [--icons DIR]

Each icon is drawn at 16, 20 and 32 px on a light and a dark tile, with the ink
(#1F2328) and accent (#2F6FED) placeholders recoloured the way the plugin does
at runtime, so what you see is what QGIS will show. Rendered at 2x for Retina.
"""

import argparse
import json
import os
import sys

from PyQt6.QtCore import QByteArray, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ICONS = os.path.join(ROOT, "plugin", "cartouche_ui", "icons")
MANIFEST = os.path.join(ROOT, "plugin", "cartouche_ui", "icon_manifest.json")

INK, ACCENT = "#1F2328", "#2F6FED"
SCHEMES = {
    "light": {"bg": "#F5F6F8", "ink": "#1F2328", "accent": "#2F6FED", "text": "#5B6270", "danger": "#C4322A", "warning": "#A35A00", "success": "#16784A"},
    "dark": {"bg": "#24282E", "ink": "#E6E8EB", "accent": "#5B9BFF", "text": "#9AA1AC", "danger": "#FF6F66", "warning": "#F0B13E", "success": "#4CC38A"},
}
STATUS = {"#C4322A": "danger", "#A35A00": "warning", "#16784A": "success"}
SIZES = [16, 20, 32]
SCALE = 2


def recolor(svg: str, scheme: dict) -> bytes:
    out = svg.replace(INK, scheme["ink"]).replace(INK.lower(), scheme["ink"]).replace(ACCENT, scheme["accent"]).replace(ACCENT.lower(), scheme["accent"])
    for literal, role in STATUS.items():
        out = out.replace(literal, scheme[role]).replace(literal.lower(), scheme[role])
    return out.encode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keys", default="")
    ap.add_argument("--out", default=os.path.join(ROOT, "screenshots", "icon-sheet.png"))
    ap.add_argument("--icons", default=ICONS)
    ap.add_argument("--cols", type=int, default=6)
    a = ap.parse_args()
    app = QGuiApplication(sys.argv)  # noqa: F841

    if a.keys:
        keys = [k.strip() for k in a.keys.split(",") if k.strip()]
    else:
        keys = [m["key"] for m in json.load(open(MANIFEST))]
    labels = {m["key"]: m["label"] for m in json.load(open(MANIFEST))} if os.path.exists(MANIFEST) else {}

    cell_w, cell_h = 260, 64
    cols = a.cols
    rows = (len(keys) + cols - 1) // cols
    W, H = cols * cell_w, rows * cell_h * 2
    img = QImage(W * SCALE, H * SCALE, QImage.Format.Format_ARGB32)
    img.fill(QColor("#FFFFFF"))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(SCALE, SCALE)
    font = QFont(".AppleSystemUIFont")
    font.setPixelSize(10)
    p.setFont(font)
    missing, invalid = [], []
    for i, key in enumerate(keys):
        r, c = divmod(i, cols)
        path = os.path.join(a.icons, key + ".svg")
        svg = open(path).read() if os.path.exists(path) else None
        if svg is None:
            missing.append(key)
        for si, (name, sch) in enumerate(SCHEMES.items()):
            x0, y0 = c * cell_w, (r * 2 + si) * cell_h
            p.fillRect(QRectF(x0, y0, cell_w, cell_h), QColor(sch["bg"]))
            x = x0 + 8
            for s in SIZES:
                if svg is not None:
                    rend = QSvgRenderer(QByteArray(recolor(svg, sch)))
                    if not rend.isValid():
                        if key not in invalid:
                            invalid.append(key)
                    else:
                        rend.render(p, QRectF(x, y0 + (40 - s) / 2 + 4, s, s))
                else:
                    p.setPen(QColor("#D33"))
                    p.drawRect(QRectF(x, y0 + (40 - s) / 2 + 4, s, s))
                x += s + 10
            p.setPen(QColor(sch["text"]))
            p.drawText(QRectF(x0 + 4, y0 + 46, cell_w - 8, 16), Qt.AlignmentFlag.AlignLeft, f"{key}  {labels.get(key, '')}"[:48])
    p.end()
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    img.save(a.out)
    print(json.dumps({"out": a.out, "count": len(keys), "missing": missing, "invalid": invalid}))


if __name__ == "__main__":
    main()
