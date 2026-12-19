# Cartouche UI design choices and limitations

[Cartouche UI](../plugin/cartouche_ui/) adds a ribbon and unified title row to QGIS on macOS. A Python plugin can do this while keeping QGIS in charge of commands, projects and rendering. The plugin also styles panels, dialogs and layout designers.

The [local test results](#evidence) cover QGIS 4.4.0 on macOS. Toolbar positions and visibility survived removal in the test profile. The divider between the Browser and Layers panels moved by 25 px.

## Options considered

| Option | What it can change | Cost and risk | Verdict |
|---|---|---|---|
| **QGIS UI theme** | Colours, some dimensions and icons | A stylesheet cannot add a ribbon or integrate the title bar. Icon changes need a restart. | Insufficient for the layout changes |
| **Python plugin** | Layout, scoped styling, icons and native title-bar integration through Qt window hints | Must restore the windows on unload and handle differences between QGIS versions | **Chosen** |
| **Custom QGIS build** | Full control over the application | Requires a separate build, signature and update process for each QGIS release | High maintenance cost |
| **A new front end around QGIS libraries** | Everything | A different product | Out of scope |

## How the plugin works

### Commands and content

- **No reimplemented commands.** Ribbon buttons are bound to QGIS's existing `QAction`s (`setDefaultAction`) or open QGIS's existing `QMenu`s. Enabled, checked and disabled state, tooltips, icons on plugin buttons and triggering all come from QGIS.
- **Built-in toolbars are hidden, never deleted or re-parented.** Their actions keep working: the Locator still finds them, View ▸ Toolbars still lists them, and plugins that call `iface.addToolBarIcon()` or `iface.addToolBar()` still work. Cartouche mirrors those plugin toolbars into the ribbon's Plugins tab.
- **QGIS keeps control of the menu bar, map canvas, layout page and items, 3D windows and project data.** Cartouche changes the appearance of dialogs, Processing and the layout designer.
- **One QGIS widget is moved:** the Locator search field, from the status bar to the title row. Moving it back is part of the undo journal.

### Stability

- **Undo journal.** Every change Cartouche makes records how to undo it. Switching off, a failure part-way through start-up, and unloading all roll back in reverse order. If anything raises during start-up, Cartouche rolls back to stock QGIS and logs the error.
- **Scoped styling.** Cartouche appends a marked stylesheet block to the main window. Dialogs and designers receive separate blocks on their own windows. Cartouche avoids application-wide stylesheets and event filters.
- **Minimal native code.** The only direct AppKit call hides the window's title *text* (`NSWindow.titleVisibility`); Qt never touches that property. The call is guarded: every selector is checked first, it runs on the main thread only, and nothing is cached across window re-creation. Cartouche draws the same title itself, and the window title string is unchanged for Mission Control, the Window menu and VoiceOver.
- **Escape hatches.** Hold Option (⌥) at start-up to skip Cartouche for one session. QGIS's own plugin watchdog disables a plugin that crashes during loading.

### Compatibility

- **Version dependencies.** The metadata declares QGIS 4 and Qt 6 support. The ribbon looks up actions by `objectName` and skips missing actions. Changes to QGIS object names, Qt’s saved-state format or macOS window handling can affect behaviour. See [Architecture](ARCHITECTURE.md) for details.
- **Saved layout.** At quit, QGIS saves its window layout before unloading plugins. Cartouche then removes its ribbon and dedicated row from the saved toolbar section and restores visibility for toolbars it hid. If parsing fails, Cartouche leaves the data untouched. Qt can redistribute space between stacked panels when the toolbar height changes.
- **Starts at the right moment.** Cartouche applies after QGIS reports `initializationCompleted`, which comes after QGIS has restored its saved layout and applied Interface Customization. Enabling it at runtime applies immediately.
- **Interface Customization is respected.** Cartouche reads the same customization file QGIS reads, and leaves out of the ribbon any command, toolbar or panel it hides. This was tested with a prepared customization file. User toolbars and Settings ▸ Options keep working, because Cartouche only *hides* toolbars and never takes ownership of them.
- **Platform.** The plugin stays inactive outside macOS.
- **Installation.** Build the ZIP with `python3 tools/package.py` and select it under Plugins ▸ Manage and Install Plugins ▸ Install from ZIP. The local installation tests covered a fresh profile, a reinstall and a restart.

## Panels, menus, dialogs and icons

A profile startup script runs after window construction. Editing the app bundle invalidates its signature, and updates replace the edits. A native C++ style would require Qt headers, signing and notarisation. The Python plugin can already style these areas.

- **Panels:** new title bars (title type, line-icon float and close buttons), panel toolbars with Cartouche icons, trees with 24 px rows, chevrons and accent check boxes, search capsules, segmented tabs for tabbed panels, slim scroll bars.
- **Menus:** every Qt-drawn pop-up menu under the main window, including context menus and the ribbon's menus. Cartouche icons appear there and in the native menu bar.
- **Dialogs and other windows:** dialogs parented to the main window, and windows with no parent such as Processing algorithm dialogs, the attribute table and the Data Source Manager. They get a source-list sidebar, pill buttons, underline tabs, card group boxes, headers, check boxes, sliders, progress bars and token window colours.
- **Print Layout designer:** flat toolbars, the panel treatment, the dialog look inside Item Properties, a slim status bar, and Cartouche icons on its toolbars, menus and Items list (66 more drawings). The layout page, its items and the rulers stay untouched.
- **Designer ribbon:** a ribbon in every layout and report designer (Home, Insert, Arrange, Atlas or Report, Output, View) built from the designer's own actions and menus, replacing its six toolbars where it covers them. QGIS keeps one saved layout for all designers and saves it as a designer closes, so Cartouche hands each designer back (ribbon, styling, then its original layout if the user left it unchanged) in the signal QGIS sends just before that save. The saved designer layout is byte-identical to stock in every test.
- **Icons.** The plugin includes 619 drawings for the ribbon, menus, toolbars, panels, item views, dialog sidebars and designers.

### Styling safeguards

- There is no application-wide stylesheet, style or event filter: an application stylesheet was measured to make QGIS's own proxy styles fall back to the macOS style.
- Input fields are never styled with a stylesheet, which would hide Processing's yellow invalid-value cue and the red text of invalid expressions. They keep QGIS's own look and colours (Qt does not pass a window's palette on to children under a stylesheet).
- QGIS retains its model colours and legend symbols. Distinct state icons keep separate drawings.
- Every change is journalled per window, and the reversibility cycle includes a real dialog.

## Evidence

These results summarise local development runs with QGIS 4.4.0 and an isolated profile. Run identifiers refer to local reports and screenshots. [Testing](TESTING.md) explains how to generate fresh results and lists the outstanding manual checks.

| Test | Result |
|---|---|
| Reversibility cycle (`tools/run_qgis.sh cycle`): stock → on → off → on → unload → reload | **Pass.** After *off* and after *unload*, these match stock exactly: toolbar visibility and areas, dock widgets, Locator position, status-bar contents, window flags, safe area, title visibility, and the main-window stylesheet (hash). Re-enable and reload reproduce the on-state exactly. In the layout saved at quit, every one of 20 toolbars has the visibility it has in stock QGIS. The run also fails on any Python error QGIS logs; there were none |
| Behaviour test (`tools/run_qgis.sh behave`), 21 checks in the real window | **Pass.** Shortcuts of hidden toolbars (41) still work, including a real key press. QGIS's split buttons (Select, Measure, Vertex Tool, digitizing technique) agree with QGIS both ways. *Open Layout* is enabled. Map Only restores the title bar. Plugin toolbars added, widened with a widget, removed and deleted at runtime are handled. A toolbar the user re-shows stays |
| Uninstall after a real session: stock → quit with Cartouche on → start with no plugins | All 20 toolbars match stock in visibility, area, row and position. Panels have the same visibility and areas; the Browser/Layers split moved by 25 px |
| Window size across restarts with Cartouche on | No drift: the saved geometry is identical after three real quit-and-restart rounds |
| QGIS UI themes *Blend of Gray* and *Night Mapping* | Cartouche leaves the panels to the theme and picks the light or dark palette that matches it |
| Startup apply (`tools/run_qgis.sh snap`) | Ribbon in place, all twelve replaced toolbars hidden, message log clean |
| QGIS font size 16 pt (Options ▸ General) | Cartouche's text and rows scale with it; nothing clips |
| Interface Customization file hiding a command, a toolbar and a panel | The ribbon leaves out exactly those |
| Ribbon tour, all ten tabs | No missing groups, clipped labels or duplicates |
| Light appearance | Readable everywhere checked, after fixing two places where QGIS freezes colours at start-up |
| Real window: raw mouse clicks on quick-access buttons inside the title-bar band | Reach Qt; AppKit does not swallow them |
| Saved settings after ~30 quits | Toolbar visibility in `UI/state` as stock; `qgis/style` not changed by Cartouche |
| Stage 2 reversibility cycle, including a dialog QGIS creates in C++ | **Pass.** Cartouche icons on QGIS actions and buttons: on 559, off 0, unloaded 0. Panel palettes, item-view delegates and the dialog's stylesheet and palette return exactly to stock |
| Stage 2 window tours, light and dark | Layer Properties, Options, Processing, attribute table, Data Source Manager and the expression builder are all restyled. No Python errors. Only deliberate exclusions and nine code-editor search icons stay classic |
| Layout designer kept open through the reversibility cycle | **Pass.** Cartouche icons in the designer: on 197, off 0, unloaded 0; its stylesheet, palette and delegates return exactly to stock |
| Layout designer review (1 reviewer, 1 refuter) | 6 findings, all confirmed and fixed (see [Testing](TESTING.md)) |
| Designer ribbon: saved designer layout after five open/close cycles, print and report (`85-stock` vs `88-on`, `92-report-stock` vs `91-report`) | **Byte-identical** to stock after every close |
| Designer ribbon review (4 reviewers, 4 verifiers) | 23 findings: 21 confirmed and fixed, 1 uncertain and hardened, 1 refuted (see [Testing](TESTING.md)) |
| Designer edge cases (`112-edge` vs `97-edge-stock`) | Tab switch + collapse/expand: saved layout identical to stock; toolbar toggles stay per window; a short window keeps its height; atlas page names apply |
| ZIP installed with QGIS's own installer (`107`–`110`) | Installs, reinstalls and starts in a new profile; ribbon and designer ribbon present |
| Designer ribbon in the reversibility cycle (`89-cycle`, `113-cycle`) | **Pass.** Off and unloaded: the open designer's toolbars, stylesheet, palette and full layout equal stock. Closing it with Cartouche on saves exactly the stock layout. `UI/state` no longer mentions the ribbon after unload |
| Stage 2 adversarial review (3 reviewers, each checked by a refuter) | 16 findings, all confirmed, all fixed (see [TESTING.md](TESTING.md#stage-2-adversarial-review)) |
| Independent adversarial code review (4 reviewers, each checked by a refuter) | 22 findings. 18 distinct issues were confirmed; 17 are fixed and re-tested in QGIS, and one (window growth) did not reproduce when measured. 2 were refuted (see [TESTING.md](TESTING.md#adversarial-code-review)) |

## Limitations

- **Use Fusion for the QGIS application style.** On the tested QGIS 4.4.0 and Qt 6.11.3 build, the macOS style hid the Layers panel visibility checkboxes in both appearances. Cartouche leaves `qgis/style` unchanged.
- **The macOS menu bar** stays native.
- **Icons on third-party plugin buttons** are the plugins' own. Cartouche's icon set covers QGIS's built-in commands.
- **3D map windows** are not restyled. The Layout Designer's page, items and rulers are content and stay as QGIS draws them.

## Open items

See [TESTING.md](TESTING.md) for the full list. The important ones are hands-on checks that automated background input cannot perform:

1. Drag the window by the title row with a real mouse or trackpad. Qt has a known issue with this window mode (QTBUG-131367); Cartouche starts the system window drag itself.
2. Double-click the title row: zoom, minimise or nothing, following your macOS setting.
3. Native full screen enter and exit, Stage Manager, and moving the window between displays.
4. VoiceOver pass over the ribbon.
5. Changing Interface Customization through its dialog while Cartouche is on (the file-based path is tested).
6. Panel and dialog checks include dragging dock separators and floating panels, right-clicking in the Layers panel and on the map, and a VoiceOver pass over a restyled dialog.
7. Later icon batch: the code editor's search bar (9 icons). Left as QGIS draws them on purpose: algorithm illustrations, field-type badges ("123", "abc"), the data-defined override button (QGIS re-sets its icon on every state change) and the Qt logo.

The independent code review's results are summarised in [TESTING.md § Review](TESTING.md#adversarial-code-review).
