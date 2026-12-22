# Cartouche UI

Cartouche UI organises QGIS 4 tools into tabbed ribbons for mapping, print layouts and reports. It uses the original QGIS commands, so buttons follow the selection and editing state of your project.

## Download 0.3.3

**New in 0.3.3** — The ribbon stays in place when you scroll. In narrow windows, you can still scroll sideways without covering the group names. Large buttons in Print Layout now have room for their full labels.

| Platform | Installable ZIP | Test status |
| --- | --- | --- |
| macOS | **[Download for macOS](https://github.com/MichaelXiao-GIS/Cartouche-UI/releases/download/v0.3.3/cartouche_ui-0.3.3-macos.zip)** | Beta tested with QGIS 4.4.0 and Qt 6.11.3 on Apple silicon, macOS 27.3 |
| Windows 10 and 11 | **[Download for Windows](https://github.com/MichaelXiao-GIS/Cartouche-UI/releases/download/v0.3.3/cartouche_ui-0.3.3-windows.zip)** | Experimental preview for QGIS 4.4. Tested with Windows settings and APIs simulated on macOS. Native Windows testing is still pending. |

[Release notes and SHA-256 checksums](https://github.com/MichaelXiao-GIS/Cartouche-UI/releases/tag/v0.3.3) · [Report an issue](https://github.com/MichaelXiao-GIS/Cartouche-UI/issues)

![Cartouche UI in QGIS on macOS with the Analysis tab selected, a world map and the Processing Toolbox open](assets/analysis.png)

## Install or update

1. Download the ZIP for your operating system and keep it zipped. Both editions use the same plugin ID, so install only one. GitHub’s automatic **Source code** archives contain the entire repository.
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Select the file and click **Install Plugin**. Under **Installed**, enable **Cartouche UI for macOS** or **Cartouche UI for Windows**.

On macOS, keep the QGIS application style set to **Fusion**. The macOS widget style can hide layer visibility checkboxes on the tested build. You can still follow your Mac’s light or dark appearance.

![Cartouche UI in dark mode on macOS, with the Analysis ribbon, Layers panel and Processing Toolbox around the world map](assets/analysis-dark.png)

## Find tools on each platform

- **macOS** puts New, Open, Save, Undo and Redo in the title row alongside the QGIS Locator (⌘K).
- **Windows** keeps the native window frame and menu bar. Quick-access buttons sit beside the ribbon tabs. The Locator (Ctrl+K) stays in the status bar by default and can move to the tab row in Settings. Scroll the mouse wheel over a wide ribbon to reach more tools. On Windows 11, the title bar can match the ribbon colour when the window controls remain legible. Windows 10 keeps the system title bar.

## Using Cartouche UI

- **Give the map more room** by double-clicking a ribbon tab to collapse it. As the window narrows, groups switch to icons. The native menu bar and QGIS shortcuts remain available.
- **Open a print layout or report** for a separate ribbon with insert, arrange and export tools. The Atlas tab includes a page selector.
- **Keep third-party tools accessible** from the Plugins tab. Toolbars with custom widgets can stay in the main window.
- **Keep the original panel layout** by clearing **Fit Layer Styling and other panels to a narrow dock** in Cartouche UI Settings. This leaves the panel styling in place.
- **Choose what changes** in **Plugins → Cartouche UI → Cartouche UI Settings…**. Adjust appearance, title bar, Locator placement, plugin toolbars, dialog styling, the icon set and the designer ribbon.

![Cartouche UI ribbons for print layouts and reports on macOS, showing the Home, View, Output, Atlas and Report tabs](assets/layout-ribbons.png)

## Return to the standard interface

Turn off **Plugins → Cartouche UI → Use Cartouche UI** to restore the usual toolbars and title bar. To skip Cartouche UI for one session, hold **Option (⌥)** on macOS or **Shift** or **Alt** on Windows while QGIS starts. Cartouche UI also pauses when a Windows contrast theme is active.

To remove the plugin, use **Manage and Install Plugins → Installed**.

## Build and test

From the repository root, run these commands with Python 3.

```sh
python3 tools/icon_lint.py
python3 tools/package.py --edition macos
python3 tools/package.py --edition windows
```

The build checks Python syntax, metadata and icon references, then writes each ZIP and its SHA-256 checksum to `dist/`. Add `--check` to validate without writing a ZIP. Both packages use the same [plugin source](plugin/cartouche_ui/) and differ only in their platform metadata.

On macOS with QGIS installed, run `tools/qpy.sh -m unittest -v tools/winemu/test_winbar.py` to test Windows title bar handling with simulated system calls.

To check the ribbon on macOS, install the built ZIP in an isolated QGIS profile and run the following commands from the repository root. Each of the first two commands opens QGIS and closes it when the check finishes.

```sh
PROFILE=cartouche-ribbon-test tools/run_qgis.sh zip install "$PWD/dist/cartouche_ui-0.3.3-macos.zip"
PROFILE=cartouche-ribbon-test tools/run_qgis.sh ribbon scroll
python3 tools/ribbon_summary.py screenshots/scroll.ribbon.json
```

## Licence

Cartouche UI is distributed under the [GNU General Public License, version 2 or later](LICENSE). The [SVG icons](plugin/cartouche_ui/icons/) were drawn for this project.
