# Cartouche-UI
A QGIS 4 plugin for macOS with tabbed ribbons for mapping and print layouts, integrated Locator search, and original small icons in light and dark modes.

**[Download Cartouche UI 0.3.1 for macOS](https://github.com/MichaelXiao-GIS/Cartouche-UI/releases/download/v0.3.1/cartouche_ui-0.3.1-macos.zip)** · [Release notes and checksum](https://github.com/MichaelXiao-GIS/Cartouche-UI/releases/tag/v0.3.1) · [Report an issue](https://github.com/MichaelXiao-GIS/Cartouche-UI/issues)

![Cartouche UI in QGIS on macOS with the Analysis tab selected, a world map and the Processing Toolbox open](assets/analysis.png)

**New in 0.3.1** — Layer Styling and other panels adapt to narrow docks. Long drop-downs shrink and button rows stack when space runs out. Widen the dock to bring the buttons back into a row.

## Install on macOS

This is an **experimental release** tested on Apple silicon with QGIS 4.4.0, Qt 6.11.3 and macOS 27.3. The plugin declares support for QGIS 4.x and stays inactive on other operating systems. Other QGIS 4 versions are unverified.

1. Download `cartouche_ui-0.3.1-macos.zip` from the link above. Keep the file zipped. GitHub’s automatic **Source code** archives contain the entire repository and cannot be installed directly in QGIS.
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Select the downloaded file and click **Install Plugin**. Under **Installed**, check that **Cartouche UI for macOS** is enabled.

Keep the QGIS application style set to **Fusion**. On the tested build, the macOS widget style can hide the layer visibility checkboxes. You can still follow your Mac’s light or dark appearance.

![Cartouche UI in dark mode on macOS, with the Analysis ribbon, Layers panel and Processing Toolbox around the world map](assets/analysis-dark.png)

## Using Cartouche UI

The ribbon groups tools by task and follows the enabled and checked states of the original QGIS commands. QGIS handles map rendering, editing and project files.

- **Find a command** with **⌘K**. The QGIS Locator sits in the title row alongside New, Open, Save, Undo and Redo.
- **Give the map more room** by double-clicking a ribbon tab to collapse it. As the window narrows, groups switch to icons. The native menu bar and QGIS shortcuts remain available.
- **Open a print layout or report** for a separate ribbon with insert, arrange and export tools. The Atlas tab includes a page selector.
- **Keep third-party tools accessible** from the Plugins tab. Toolbars with custom widgets can stay in the main window.
- **Keep the original panel layout** by clearing **Fit Layer Styling and other panels to a narrow dock** in Cartouche UI Settings. This leaves the panel styling in place.
- **Choose what changes** in **Plugins → Cartouche UI → Cartouche UI Settings…**. Adjust appearance, title bar, Locator placement, plugin toolbars, dialog styling, the icon set and the designer ribbon.

![Cartouche UI ribbons for print layouts and reports, showing the Home, View, Output, Atlas and Report tabs](assets/layout-ribbons.png)

## Return to the standard interface

Turn off **Plugins → Cartouche UI → Use Cartouche UI** to restore the usual toolbars and title bar. Hold **Option (⌥)** while QGIS starts to skip Cartouche UI for one session. To remove the plugin, use **Manage and Install Plugins → Installed**.

## Build and test

From the repository root, run these commands with Python 3.

```sh
python3 tools/icon_lint.py
python3 tools/package.py
```

The build checks Python syntax, metadata and icon references, then writes the installable ZIP and its SHA-256 checksum to `dist/`. Use `python3 tools/package.py --check` for validation alone.

The [plugin source](plugin/cartouche_ui/) includes the ribbon definitions, window styling, macOS integration and SVGs.

## Licence

Cartouche UI is distributed under the [GNU General Public License, version 2 or later](LICENSE). The [SVG icons](plugin/cartouche_ui/icons/) were drawn for this project.
