"""Install the packaged ZIP the way a user does: run inside QGIS with --code
(tools/run_qgis.sh zip <label> <zip>), ideally in a fresh profile.

Calls QGIS's own Plugins > Install from ZIP code (pyplugin_installer
installFromZipFile, minus the file chooser and its security notice), then checks
that the plugin is installed as files (not a link), started and active, that the
ribbon is on screen, and that a layout designer gets its ribbon. With "installed"
as third argument it skips the install and only checks a start-up with the
plugin already there. Writes <out_dir>/<label>.zip.json and <label>-zip.png.
"""

import json
import os
import sys
import traceback

from qgis.core import Qgis, QgsApplication, QgsLayoutItemMap, QgsPrintLayout, QgsProject
from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QToolBar
from qgis.utils import iface

ARGS = sys.argv[1:]
OUT_DIR, LABEL = ARGS[0], ARGS[1]
ZIP = ARGS[2] if len(ARGS) > 2 else ""
ONLY_CHECK = ZIP == "installed"
R = {"label": LABEL, "errors": [], "pythonErrors": []}
CTX = {}


def _on_message(message, tag, level):
    lvl = int(level.value) if hasattr(level, "value") else int(level)
    if tag.lower().startswith("python") or (tag == "Cartouche UI" and lvl >= int(Qgis.MessageLevel.Warning.value)):
        R["pythonErrors"].append({"tag": tag, "message": str(message)[:3000]})


QgsApplication.messageLog().messageReceived[str, str, Qgis.MessageLevel].connect(_on_message)


def install():
    import qgis.utils

    R["loadedBefore"] = "cartouche_ui" in qgis.utils.plugins
    if ONLY_CHECK:
        return
    import pyplugin_installer

    R["installReturned"] = bool(pyplugin_installer.instance().installFromZipFile(ZIP))


def check():
    import qgis.utils

    p = qgis.utils.plugins.get("cartouche_ui")
    folder = os.path.join(QgsApplication.qgisSettingsDirPath(), "python", "plugins", "cartouche_ui")
    R["pluginFolder"] = {
        "exists": os.path.isdir(folder),
        "isLink": os.path.islink(folder),
        "files": sum(len(f) for _, _, f in os.walk(folder)) if os.path.isdir(folder) else 0,
    }
    R["metadataVersion"] = qgis.utils.pluginMetadata("cartouche_ui", "version")
    R["metadata"] = {k: qgis.utils.pluginMetadata("cartouche_ui", k) for k in ("name", "author", "email", "homepage")}
    R["started"] = p is not None
    R["active"] = bool(p is not None and p.active)
    bar = iface.mainWindow().findChild(QToolBar, "CartoucheRibbonBar")
    R["ribbonVisible"] = bool(bar is not None and bar.isVisible())
    iface.mainWindow().grab().save(os.path.join(OUT_DIR, f"{LABEL}-zip.png"))
    layout = QgsPrintLayout(QgsProject.instance())
    layout.initializeDefaults()
    layout.addLayoutItem(QgsLayoutItemMap(layout))
    QgsProject.instance().layoutManager().addLayout(layout)
    CTX["designer"] = iface.openLayoutDesigner(layout)


def check_designer():
    win = CTX["designer"].window()
    bar = win.findChild(QToolBar, "CartoucheDesignerRibbon")
    R["designerRibbon"] = bool(bar is not None and bar.isVisible())
    win.grab().save(os.path.join(OUT_DIR, f"{LABEL}-zip-designer.png"))
    win.close()


def finish():
    with open(os.path.join(OUT_DIR, f"{LABEL}.zip.json"), "w") as fh:
        json.dump(R, fh, indent=1)
    QgsProject.instance().setDirty(False)
    QTimer.singleShot(300, QgsApplication.instance().quit)


def run(steps):
    if not steps:
        finish()
        return
    delay, fn = steps[0]

    def step():
        try:
            fn()
        except Exception:  # noqa: BLE001
            R["errors"].append(f"{getattr(fn, '__name__', fn)}: {traceback.format_exc()}")
        run(steps[1:])

    QTimer.singleShot(delay, step)


sys._cartouche_zip_globals = globals()
run([(3000, install), (3000, check), (3000, check_designer), (800, lambda: None)])
