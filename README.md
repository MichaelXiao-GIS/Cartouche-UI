# Cartouche-UI
A QGIS 4 plugin for macOS with tabbed ribbons for mapping and print layouts, integrated Locator search, and original small icons in light and dark modes.

**[Download Cartouche UI 0.2.0 for macOS](https://github.com/MichaelXiao-GIS/Cartouche-UI/releases/download/v0.2.0/cartouche_ui-0.2.0.zip)** · [Release notes and checksum](https://github.com/MichaelXiao-GIS/Cartouche-UI/releases/tag/v0.2.0) · [Report an issue](https://github.com/MichaelXiao-GIS/Cartouche-UI/issues)

![The Analysis tab in Cartouche UI, with a world map between the Layers panel and the QGIS Processing Toolbox](docs/images/analysis.png)

*The Analysis tab puts the Processing Toolbox, model designer, calculators and statistics in one place.*

## Install on macOS

This is an **experimental release** tested on Apple silicon with QGIS 4.4.0, Qt 6.11.3 and macOS 27. The plugin declares support for QGIS 4.x and stays inactive on other operating systems. Other QGIS 4 versions are unverified.

1. Download `cartouche_ui-0.2.0.zip` from the link above. Keep the file zipped. GitHub’s automatic **Source code** archives contain the entire repository and cannot be installed directly in QGIS.
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Select the downloaded file and click **Install Plugin**. Under **Installed**, check that **Cartouche UI for macOS** is enabled.

Keep the QGIS application style set to **Fusion**. On the tested build, the macOS widget style can hide the layer visibility checkboxes. You can still follow your Mac’s light or dark appearance.

## Using Cartouche UI

The ribbon groups tools by task and follows the enabled and checked states of the original QGIS commands. QGIS handles map rendering, editing and project files.

- **Find a command** with **⌘K**. The QGIS Locator sits in the title row alongside New, Open, Save, Undo and Redo.
- **Give the map more room** by double-clicking a ribbon tab to collapse it. As the window narrows, groups switch to icons. The native menu bar and QGIS shortcuts remain available.
- **Open a print layout or report** for a separate ribbon with insert, arrange and export tools. The Atlas tab includes a page selector.
- **Keep third-party tools accessible** from the Plugins tab. Toolbars with custom widgets can stay in the main window.
- **Choose what changes** in **Plugins → Cartouche UI → Cartouche UI Settings…**. Adjust appearance, title bar, Locator placement, plugin toolbars, dialog styling, the icon set and the designer ribbon.

## Return to the standard interface

Turn off **Plugins → Cartouche UI → Use Cartouche UI** to restore the usual toolbars and title bar. Hold **Option (⌥)** while QGIS starts to skip Cartouche UI for one session. To remove the plugin, use **Manage and Install Plugins → Installed**.

The [test results](docs/TESTING.md) cover toolbar visibility, keyboard shortcuts and saved layouts. In one restart test the divider between Browser and Layers moved by 25 pixels. Native full screen, multiple displays and VoiceOver still need manual checks.

## Build and test

From the repository root, run these commands with Python 3.

```sh
python3 tools/icon_lint.py
python3 tools/package.py
```

The build checks Python syntax, metadata and icon references, then writes the installable ZIP and its SHA-256 checksum to `dist/`. Use `python3 tools/package.py --check` for validation alone. The [test guide](docs/TESTING.md#first-run) explains how to try the plugin with an isolated QGIS profile.

The [plugin source](plugin/cartouche_ui/) includes the ribbon definitions, window styling, macOS integration and SVGs. See [Architecture](docs/ARCHITECTURE.md) for how the plugin reuses QGIS actions and restores the window, [Design](docs/DESIGN.md) for colours and layout, and [Feasibility](docs/FEASIBILITY.md) for the alternatives and limitations.

## Licence

Cartouche UI is distributed under the [GNU General Public License, version 2 or later](LICENSE). The [SVG icons](plugin/cartouche_ui/icons/) were drawn for this project.
