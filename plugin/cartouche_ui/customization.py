"""Respect QGIS Interface Customization (Settings > Interface Customization).

Customization hides toolbars and docks and *removes* actions from QGIS's own
toolbars and menus. Cartouche finds QGIS actions by name, so without this the
ribbon would bring back commands an administrator or user chose to hide.

QGIS 4 keeps the customization in <profile>/QGIS/QGISCUSTOMIZATION.xml (or the
file given with --customizationfile); --nocustomization turns it off for a
session. The live QgsCustomization object is not exposed to Python, so this
module reads the same inputs QGIS reads at start-up. Any problem reading it
means "no customization": Cartouche then shows what stock QGIS toolbars would.
"""

import os
import xml.etree.ElementTree as ET

from qgis.core import QgsApplication
from qgis.PyQt.QtCore import QSettings
from qgis.PyQt.QtWidgets import QApplication, QToolBar

FILE_NAME = "QGISCUSTOMIZATION.xml"
LEGACY_FILE_NAME = "QGISCUSTOMIZATION3.ini"  # QGIS 3 format, still imported by QGIS 4
XML_VERSION = "1"  # QGIS ignores files with any other version


def _path_and_enabled():
    args = list(QApplication.arguments())
    if "--nocustomization" in args or "-C" in args:
        return None
    path = None
    for flag in ("--customizationfile", "-z"):
        if flag in args:
            i = args.index(flag)
            if i + 1 < len(args):
                path = args[i + 1]
    if not path:
        path = os.path.join(QgsApplication.qgisSettingsDirPath(), "QGIS", FILE_NAME)
    return path


def _hidden(elem):
    return elem.get("visible") == "false"


def hidden_names(win):
    """objectNames of actions and docks the ribbon must not show.

    - every action hidden under ToolBars (the ribbon replaces the toolbars);
    - every action on a toolbar that customization hides as a whole;
    - actions hidden in Menus that are on no QGIS toolbar (menu-only commands
      the ribbon would otherwise surface), and hidden menus;
    - hidden docks.
    """
    path = _path_and_enabled()
    if not path:
        return frozenset()
    if not os.path.isfile(path):
        legacy = os.path.join(os.path.dirname(path), LEGACY_FILE_NAME)
        return _legacy_hidden(win, legacy) if os.path.isfile(legacy) else frozenset()
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError):
        return frozenset()
    if root.tag != "Customization" or root.get("enabled") != "true" or root.get("version") != XML_VERSION:
        return frozenset()

    hidden = set()
    toolbars = root.find("ToolBars")
    if toolbars is not None:
        for tb in toolbars:
            if tb.tag == "ToolBar" and _hidden(tb):
                qtb = win.findChild(QToolBar, tb.get("name", ""))
                if qtb is not None:
                    hidden.update(a.objectName() for a in qtb.actions() if a.objectName())
            hidden.update(a.get("name") for a in tb.iter("Action") if _hidden(a))

    menus = root.find("Menus")
    if menus is not None:
        on_toolbars = set()
        for qtb in win.findChildren(QToolBar):
            if not qtb.objectName().startswith("Cartouche"):
                on_toolbars.update(a.objectName() for a in qtb.actions() if a.objectName())
        hidden.update(a.get("name") for a in menus.iter("Action") if _hidden(a) and a.get("name") not in on_toolbars)
        hidden.update(m.get("name") for m in menus.iter("Menu") if _hidden(m))

    docks = root.find("Docks")
    if docks is not None:
        hidden.update(d.get("name") for d in docks.iter("Dock") if _hidden(d))

    hidden.discard(None)
    hidden.discard("")
    return frozenset(hidden)


def _legacy_hidden(win, path):
    """Same rules for a QGIS 3 customization .ini (keys like Customization/Toolbars/<bar>/<action>=false)."""
    try:
        if not QSettings().value("UI/Customization/enabled", False, type=bool):
            return frozenset()
        ini = QSettings(path, QSettings.Format.IniFormat)
        keys = ini.allKeys()
    except Exception:  # noqa: BLE001 - unreadable legacy file: treat as no customization
        return frozenset()

    def off(key):
        return str(ini.value(key, "true")).lower() == "false"

    hidden = set()
    on_toolbars = set()
    for qtb in win.findChildren(QToolBar):
        if not qtb.objectName().startswith("Cartouche"):
            on_toolbars.update(a.objectName() for a in qtb.actions() if a.objectName())
    for key in keys:
        parts = key.split("/")
        if len(parts) < 3 or parts[0] != "Customization" or not off(key):
            continue
        section, names = parts[1], parts[2:]
        if section == "Toolbars":
            if len(names) == 1:
                qtb = win.findChild(QToolBar, names[0])
                if qtb is not None:
                    hidden.update(a.objectName() for a in qtb.actions() if a.objectName())
            else:
                hidden.add(names[-1])
        elif section == "Menus":
            if names[-1] not in on_toolbars:
                hidden.add(names[-1])
        elif section == "Docks":
            hidden.add(names[-1])
    hidden.discard("")
    return frozenset(hidden)
