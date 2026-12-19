# Cartouche UI architecture

[Cartouche UI](../plugin/cartouche_ui/) is a Python plugin for QGIS on macOS. It rearranges the main window, styles dialogs and adds ribbons to layout and report designers. QGIS continues to handle commands, projects and map rendering.

## Design rules

1. **Presentation only.** Cartouche replaces or reimplements no QGIS action, menu, panel or setting. The ribbon points at QGIS's own objects.
2. **Everything is journalled.** Every change pushes its own undo onto `_Journal`. Unload, switching "Use Cartouche UI" off, and a failed apply all roll back in reverse order. Each undo step runs in isolation, so one failure doesn't stop the rest.
3. **Fail safe.** Any exception while applying rolls back to stock QGIS for the session and logs to the *Cartouche UI* tab of the Log Messages panel. Holding Option at start-up skips Cartouche once.
4. **Preserve the saved layout.** QGIS saves `UI/state` before unloading plugins at quit. Saving the whole layout again during unload could lose panels and toolbars removed by other plugins. Instead, `state.py` updates the saved toolbar section. It removes the ribbon and its dedicated row, and restores visibility for toolbars shown by rollback. Ambiguous names are skipped. An unrecognised layout is left untouched. Qt may redistribute height between stacked panels on restart.
5. **Never delete or re-parent QGIS objects.** The only exception is the Locator widget, which is moved into the title row and moved back to its exact index in the status bar on undo. QGIS toolbars are hidden, not removed. The menu bar is never touched: `setMenuBar` would delete QGIS's menus.
6. **Scope styling to windows.** Cartouche avoids application-wide stylesheets, style changes and event filters. In local testing, installing an application stylesheet took about 0.65 seconds, interfered with QGIS proxy styles and had to be repeated whenever QGIS applied a theme. Cartouche observes the following events and windows.
   - the QGIS main window's events (one filter, observe-only)
   - one filter on each window Cartouche restyled (style changes and first show)
   - the application's `focusWindowChanged` signal, and a 1.5 s scan of top-level dialogs while Cartouche is on, to find windows that have no parent.

   Python slots connected to QGIS objects catch exceptions locally. An uncaught exception in a slot caused an abort during [shutdown testing](TESTING.md#stage-2-adversarial-review).
7. **Presentation only, also in dialogs.** Text fields, spin boxes, combo boxes and tool buttons in dialogs get no stylesheet rule: one would hide Processing's yellow invalid-value cue and the red text of invalid expressions, lose arrows and break QGIS's swatch buttons. They keep QGIS's own palette: Qt does not pass a window's palette on to the children of a window that has a stylesheet, and every QGIS window has one (designer review D5), so the token palette colours only each window's own background. Model colours (faded hidden layers, conditional formatting) and legend symbols are never overridden.

## Lifecycle

```
initGui()                      (inside QgisApp's constructor; window not shown yet)
 ├─ menu entries: Plugins ▸ Cartouche UI ▸ Use Cartouche UI / Settings…
 ├─ event filter on the main window (observe only)
 └─ wait for iface.initializationCompleted   ── fallback: 5 s after first show
        │   (after show(), restoreState() and Interface Customization)
        ▼
apply()  →  _apply() steps, each journalled:
   1. appearance pin (QStyleHints.setColorScheme) if set to Light/Dark
   2. ribbon:   QToolBar "CartoucheRibbonBar" + insertToolBarBreak before the first toolbar of
               the first top row in layout order (hidden ones count), so it always has a
               row of its own; with no top toolbar it joins QGIS's last top row, which the
               quit-time clean-up then keeps
   3. hide the 12 replaced toolbars (anything they hold that the ribbon lacks is mirrored;
      a toolbar holding a widget the ribbon can't show stays; one the user turned
      back on while Cartouche was on stays on)
   4. mirror plain plugin toolbars into the Plugins tab (live: tracks ActionAdded/Removed);
      never an unnamed one: its saved visibility could not be put back at quit
      keep every hidden action's keyboard shortcut working (see "Shortcuts" below)
   5. Cartouche's own Settings-tab group
   6. title bar: ExpandedClientAreaHint | NoTitleBarBackgroundHint, safe-area sync,
      titleVisibility hidden + centred title label, only while the ribbon is visible
   7. Locator → title row
   8. scoped stylesheet block appended to QGIS's main-window stylesheet (ribbon, panels,
      dock tabs, status bar, pop-up menus), with glyph images written per palette
   9. icons: Cartouche drawings on QGIS's actions and buttons (menus, menu bar, panel
      toolbars), an icon delegate on plain item views (Browser, Processing Toolbox),
      context menus converted as they open                       (skipped under a QGIS UI theme)
   9b. designer keeper: connected to QGIS's designer signals before steps 10 and 11, so it
      notes each designer's own window layout before Cartouche touches it
  10. windows: dialogs, windows with no parent and Print Layout / report designers
      get their window rules, the token palette (the window's own background) and
      their icons, each journalled per window                      (skipped under a QGIS UI theme)
  11. designer ribbon: a ribbon in every open and future layout / report designer
  12. "designer layouts": undone first, it hands every open designer back (below)
teardown()  →  journal.rollback()   (switch off, unload, rebuild, failed apply)
unload()    →  teardown + disconnect + remove menu entries
               + in QGIS's saved UI/state: take out Cartouche's ribbon toolbar and the row
                 only it used, and mark the toolbars Cartouche had hidden as shown
initGui()      checks for a ribbon left in the saved layout after an interrupted shutdown
               and attempts to clean it up before QGIS restores the window
```

Reactions while active:

| Event | Reaction |
|---|---|
| A new toolbar is added (a plugin loaded later) | Mirrored into the Plugins tab (400 ms debounce). The scan runs on any child widget being added, because `iface.addToolBar()` creates the toolbar inside `QWidget`'s constructor, where it is not yet a `QToolBar` |
| A plugin adds a widget (search box, combo box) to a toolbar Cartouche hid | That toolbar is shown again, since the ribbon can't host widgets |
| A plugin removes (`removeToolBar`) or deletes a mirrored toolbar | Its ribbon buttons go. `removeToolBar` sends no event to the toolbar, so the check runs on the main window's `LayoutRequest`, and on every tab switch. Teardown never shows a removed toolbar again |
| The user turns a hidden toolbar back on (View ▸ Toolbars) | It stays on, across rebuilds and restarts (`cartouche_ui/shown_toolbars`) |
| View ▸ Toggle Map Only hides every toolbar, the ribbon too | The normal macOS title bar comes back until the ribbon returns |
| QGIS changes the current tool of one of its split buttons (saved choice, digitizing technique) | The ribbon's button follows |
| macOS *Increase contrast* changes | Rebuild with the high-contrast palette variant |
| QGIS replaces its own main-window stylesheet (options or font change) | Cartouche's block is appended again |
| `WinIdChange` (native window recreated) | Full rebuild, which re-applies the window flags and title visibility |
| macOS light/dark switch (appearance *auto*) | Rebuild with the matching palette and icons, then re-emit `QgsApplication.themeChanged` so QGIS refreshes the colours it froze at start-up |
| Window title changes | Cartouche's centred title follows |
| Safe area changes (full screen, display change) | Title-row inset and height follow |
| A layout or report designer opens | Its ribbon is built and the designer toolbars it fully covers are hidden |
| A designer is about to close (`layoutDesignerWillBeClosed`, inside `closeEvent`, just before QGIS saves the designer layout) | The designer is handed back: ribbon removed, styling removed, and the exact layout from before Cartouche put back if nothing changed meanwhile |
| QGIS re-creates the designer's Undo/Redo actions (every `setCurrentLayout`, every report section edit) | The quick-access buttons rebind to the new actions |
| A plugin adds something to a designer toolbar the ribbon hid | That toolbar is shown again unless the ribbon already offers it |
| The user turns a hidden designer toolbar back on | It stays on in every designer (`cartouche_ui/designer_shown_toolbars`) |

## Modules

| File | Responsibility |
|---|---|
| `plugin.py` | `CartouchePlugin`: lifecycle, journal, apply steps, toolbar coverage (`_covers`), plugin-toolbar absorption and watching, title bar, Locator move, stylesheet install, settings reactions |
| `state.py` | Edits QGIS's saved main-window layout (`QMainWindow.saveState` blob) at quit: sets the "shown" flag of the toolbars Cartouche hid, and, with a strict parser of the toolbar section that must consume the blob exactly, takes out Cartouche's ribbon toolbar and the row only it used. Anything that does not parse is left untouched |
| `ribbon_spec.py` | Declarative ribbon: tabs → groups → items. Items: `action`, `dock` (the dock's toggle action), `menu` (a QGIS `QMenu` by name or `iface:` accessor), `tools` (split button over a family of map tools), `toolbutton` (stands in for one of QGIS's own `QWidgetAction` split buttons and follows it), `mirror`. Also short labels, `REPLACED_TOOLBARS` and `LAZY_MENUS` (menus QGIS fills only when they open, so their buttons are never disabled) |
| `ribbon.py` | Widgets: `Resolver` (finds QGIS objects by `objectName`, returning `None` if missing or hidden by Interface Customization), `RibbonButton`, `MenuButton`, `ToolsButton`, `QuickButton`, `RibbonGroup`, `MirrorGroup`, `RibbonPage` (adaptive fit: compacts groups right-to-left, then scrolls), `TitleRow` (drag via `startSystemMove` on movement, double-click per the macOS preference, centred title), `Chrome` |
| `qss.py` | Builds the scoped stylesheet from tokens. Every selector is anchored at `QgisApp > …` or at a `#Cartouche…` object name |
| `tokens.py` | Light and dark palettes, metrics, system appearance detection |
| `icons.py` | Recolours the monochrome+accent SVGs to the active palette (cached under the profile's `cache/cartouche_ui/`) and builds normal and disabled `QIcon`s |
| `customization.py` | Reads QGIS's Interface Customization file (`<profile>/QGIS/QGISCUSTOMIZATION.xml`, `--customizationfile`, or the QGIS 3 `.ini` QGIS still imports; `--nocustomization` honoured) and returns the commands, menus and panels the ribbon must leave out. Any problem reading it means "no customization" |
| `macos.py` | Guarded ctypes bridge: `set_title_hidden`, `title_hidden`, `title_double_click_action`. Exact prototypes, `respondsToSelector:` before every call, main thread only, `NSWindow` resolved fresh each time |
| `settings.py`, `settings_dialog.py` | `cartouche_ui/*` keys, and the native settings dialog |
| `diag.py` | In-memory ring buffer of diagnostics, read by the test harness |
| `qss_ui.py` | Stage 2 rules from tokens: `panels()` (dock headers, panel toolbars, trees, search capsules, tabbed docks, scroll bars; repeated for floating tab groups), `menus()` (pop-up menus, combo pop-ups, tooltips) and `window()` (the rules set on each dialog's own stylesheet: source-list sidebars, push buttons, underline tabs, card group boxes, headers, check boxes, sliders, progress bars), `toolbars()`/`statusbar()` and `designer()` (the Print Layout designer: the panel, toolbar and status-bar treatment, plus the dialog rules scoped to its panels and status bar, so a dialog another plugin parents to the designer is not reached) |
| `glyphs.py` | Small stylesheet images (panel-header buttons, tree chevrons, check boxes, radio buttons, menu marks) written once per palette into the profile's cache |
| `iconswap.py` | Recognises any QGIS theme icon by the source path Qt records in it (QDataStream), maps it to a Cartouche drawing via `icon_map.json`, and swaps it on actions and buttons (journalled, following QGIS's own re-assignments), in plain item views through an icon delegate, and in context menus |
| `windows.py` | Finds dialogs, windows with no parent and Print Layout / report designers (`iface.layoutDesignerOpened`, the focus signal, a 1.5 s scan), and restyles each one: its rules on its own stylesheet (`qss_ui.window()` for dialogs, `qss_ui.designer()` for designers), the token palette on the window (with QGIS's inactive-colour rule repeated), icons. Undone per window |
| `designer_spec.py` | Declarative designer ribbon: tabs, groups, items, plus the designer kinds `additem`, `itemgroup`, `combo @atlasPage`, the unnamed `@undo/@redo/@cut/@copy/@paste/@dynamicText`, the "only print / only report" filter, labels, icons and fallbacks |
| `designer_ribbon.py` | `DesignerResolver` (finds the designer's unnamed actions: add-item tools by item-registry metadata, clipboard actions by their place in the Edit menu, Undo/Redo by their standard key), `AtlasPageStandIn` (a second view of QGIS's atlas page list that hands every pick to QGIS's own box), `DesignerChrome` (the ribbon of one designer: no title row, a "Layout"/"Report" pill, quick access at the right of the tab row) and `DesignerRibbons` (one ribbon per designer, the toolbars it hides, all undone per designer) |
| `designer_layout.py` | `DesignerLayoutKeeper`: notes each designer's layout before Cartouche, hands it back exactly at close or switch-off (see "The Print Layout designer") |
| `icon_map.json` | QGIS icon name → Cartouche icon key, bundled with the plugin |

## How the ribbon uses QGIS actions

The ribbon is an ordinary `QToolBar` in the top toolbar area, holding one widget (`Chrome`). Because of that, `QMainWindow` keeps managing everything else: docks, the central widget and the status bar. QGIS's own layout save and restore keeps working, and removing the ribbon is a single `removeToolBar`. Buttons use `setDefaultAction()` on QGIS's actions, so state stays in sync with no polling. QGIS's `QWidgetAction` split buttons (selection, measure, attribute table, vertex tool, digitizing mode) can't be shown twice, so the ribbon builds an equivalent from the same underlying actions and menus. That equivalent starts from the QGIS button's current choice and follows it when QGIS changes it. A pick made in the ribbon is passed to QGIS's button as the same `triggered` signal a click there would send, so QGIS saves it (`UI/selectTool`, `UI/measureTool`, `UI/defaultVertexTool`, …) exactly as it does without Cartouche. Entries QGIS marks `no_default_action` (such as *Show Vertex Editor*) run but never become the button's tool.

### Shortcuts

Qt fires a `QAction`'s shortcut only while the action is attached to a visible widget. Actions that sit only on a hidden toolbar, or on a ribbon tab that isn't showing, would lose their keys. Cartouche therefore also attaches every action from the toolbars it hides, including the actions inside their split buttons, to the title row, which is always on screen. Nothing is drawn for them there. The behaviour test checks that all 41 shortcuts of the hidden toolbars keep a visible owner and sends one real key press (⌃⇧I, Identify).

## The title row

The title row uses `Qt.ExpandedClientAreaHint | Qt.NoTitleBarBackgroundHint`, applied with `overrideWindowFlags` + `windowHandle().setFlags`, so the native window is never hidden or recreated. Qt 6.11 maps these hints to `NSWindowStyleMaskFullSizeContentView` and `titlebarAppearsTransparent`, and keeps them through full-screen transitions. `WA_ContentsMarginsRespectsSafeArea` is switched off on the main window so the ribbon can extend under the traffic lights. The title row reserves the traffic-light inset from `safeAreaMargins()`.

## Styling

The scoped stylesheet is appended to QGIS's own main-window stylesheet between `/* cartouche-ui:begin */` and `/* cartouche-ui:end */` markers. QGIS rewrites that stylesheet when options change, so Cartouche re-appends its block on `StyleChange`.

Dialogs and other windows get Cartouche's window rules on **their own** stylesheet, between `/* cartouche-ui:window:begin */` and `/* cartouche-ui:window:end */`. Three reasons:
- that sheet is closer than QGIS's main-window sheet, so it wins where both style the same thing, such as QGIS's dark options sidebar;
- it reaches windows with no parent, such as Processing algorithm dialogs and attribute tables, which carry a copy of QGIS's application stylesheet;
- it never reaches a window Cartouche did not choose. Windows that style themselves (another plugin's) are left alone.

QGIS re-sets the sheet of its dockable windows when its application stylesheet changes; the per-window filter puts Cartouche's block back. If a window instead starts styling itself (another plugin's), Cartouche steps back and leaves it alone.

Windows are tracked by their C++ address and held by a strong reference to their Python wrapper. QGIS creates most dialogs in C++, so the wrapper PyQt hands out for them is temporary; a weak reference or `id()` of it dies at once. A rebuild replaces a window's block instead of keeping the old one, and switch-off ends with a sweep that strips any block still on a top-level window.

QGIS's proxy style copies every widget's active colours into its inactive colours as it polishes it (`QgsAppStyle::polish`). After changing a window's palette Cartouche repeats exactly that step, on apply and on undo. Otherwise background windows would keep their old colours.

### The Print Layout designer

The layout (and report) designer is a QGIS main window of its own, `QgsLayoutDesignerDialog`, with no parent. Cartouche styles it like a dialog, with designer rules:
- flat toolbars that keep their grips;
- the panel treatment for its docks, with segmented tabs;
- the dialog look inside Item Properties and the other panels;
- a slim status bar;
- Cartouche icons on its toolbars, its menus and the Items list.

The layout page, its items, the rulers and the canvas surround are content: no rule reaches them, and QGIS paints them itself.

**The designer ribbon.** Each designer gets its own ribbon toolbar (`CartoucheDesignerRibbon`), inserted with a toolbar break above its first visible top toolbar, with six tabs: Home, Insert, Arrange, Atlas (print layouts) or Report (reports), Output and View. The pill at the left opens QGIS's Layout (or Report) menu; Save Project, Undo and Redo sit at the right of the tab row, because the designer keeps its native macOS title bar. Every control is QGIS's own action or menu. The six designer toolbars are hidden only where the ribbon offers everything they hold; QGIS's own atlas page box is reached through a stand-in that shares QGIS's list and hands every pick to QGIS's box exactly as typing there would. Keyboard shortcuts need nothing: every designer action with a shortcut is also in the designer's menu bar. The ribbon never widens the window (minimum width 1), because QGIS saves the designer's geometry.

**Attaching.** The ribbon's tab and collapsed state are set, and the covered toolbars hidden, *before* the ribbon is shown: showing a toolbar on a visible window lays the window out at once, and an expanded ribbon on top of QGIS's toolbars could grow a short window, whose size QGIS saves. A designer under 480 px starts collapsed (the expanded ribbon fits from about 412 px); that automatic collapse is not saved as the user's preference. Taking the ribbon away runs the other way round: the ribbon goes first, then QGIS's toolbars come back. A user's View ▸ Toolbars choice counts only in the window where it was made. In a narrow designer (QGIS's default for a new profile is about 550 pt wide) the quick-access buttons give way before the tab names are cut, and a band under each page holds the slim horizontal scroll bar, so it never covers the group captions.

**No trace in the saved designer layout.** QGIS keeps one saved layout for all designers (`app/LayoutDesigner/state` and `/geometry`), restores it in the designer's constructor and saves it in `closeEvent`, right after `layoutDesignerWillBeClosed`; its widget-state helper saves the window geometry (`[Windows] QgsLayoutDesignerBase/geometry`) even earlier, on the Close event. Cartouche's changes would otherwise leak into these: a hidden toolbar stays hidden for every later designer, a leftover ribbon entry leaves an empty toolbar row, and the ribbon's height and the taller panel title bars move the panel splits by a few pixels each time. `DesignerLayoutKeeper` therefore:

- notes each designer's `saveState()` before Cartouche touches it (it is connected to `layoutDesignerOpened` before the styler and the ribbon; the styler skips designers on the focus signal, which macOS delivers inside `show()`, and asks the keeper to note any designer it reaches another way);
- notes it again right after Cartouche's changes are in (connected once more, after the styler and the ribbon; re-noted after 800 ms only if macOS resized the new window meanwhile), so a change anyone makes afterwards counts as a change;
- hands the designer back on its Close event (an event filter installed after QGIS's runs first), with `layoutDesignerWillBeClosed` as a fallback, and at switch-off, unload and rebuild: it saves the ribbon preferences, puts the ribbon's collapse and the front tab of each panel group back as they were when it settled (neither is a change to the layout), compares, takes the ribbon away, then the styling, and, if nothing changed, restores the noted layout and brings the user's front tabs forward again.

QGIS then saves exactly what it saves without Cartouche: byte-identical in every test (`tools/designer_state_compare.py`, `tools/qgis_designer_edge.py`). If the user changed the layout (moved or resized a panel, resized the window, turned a toolbar on), their change stands and Qt shares out the ribbon's height as it would for any toolbar row taken away. With `QgsApplication.exit()` QGIS unloads plugins before it saves open designers, so the hand-back at unload runs synchronously for every open designer.

### Icons

QGIS icons reach the screen in several ways: through `getThemeIcon` when a widget is built, from compiled `.ui` resources, from item models, from context menus rebuilt on every right-click, and as Qt style pixmaps for the panel buttons. Theme folders can only reach the first, and only for icons not yet cached. Cartouche caches recoloured icons in the profile without installing a QGIS theme. It recognises an icon by the resource path Qt records in it, and changes only what is shown:
- `QAction.setIcon` and `QAbstractButton.setIcon`, with the original kept and put back unless QGIS has set another icon since;
- a delegate subclass on views that use Qt's plain delegate, which swaps the icon while painting and leaves the model alone. QGIS's own delegates, such as the Layers tree's, are never replaced;
- the `contextMenuAboutToShow` signals of the Layers panel and the map canvas.

Icons that are not QGIS theme icons have no resource path and are never touched: legend symbols, plugin icons, user actions and previews.

A few QGIS widgets bake palette colours into their own stylesheets at creation time, for example the status-bar message field. Cartouche re-emits QGIS's own `themeChanged` signal after changing the colour scheme, which is the path QGIS uses to refresh them.
