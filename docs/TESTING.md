# Testing Cartouche UI

The local runs described here used QGIS 4.4.0 on macOS. The launcher defaults to `/Applications/QGIS.app`. Set `QGIS_APP` to use another installation. It creates an isolated profile under `test-profiles/` and writes captures and JSON reports to `screenshots/`. These files stay local. Labels such as `119-cycle` identify individual runs.

## First run

From the repository root, build the ZIP and install it in the default test profile (`cartouche-dev`) before running tests that need the plugin. Use a ZIP built from trusted sources because the automated installer bypasses the file chooser and security prompt.

```sh
mkdir -p screenshots
python3 tools/package.py
tools/run_qgis.sh zip install "$PWD/dist/cartouche_ui-0.2.0.zip"
tools/run_qgis.sh zip restart installed
tools/run_qgis.sh cycle lifecycle
tools/run_qgis.sh behave commands
```

Use the ZIP filename printed by the build if the version differs. Keep QGIS in the foreground during the behaviour test so it can receive the keyboard shortcut. Set `PROFILE` consistently across commands to use a different test profile. Reinstall the ZIP after changing the source.

## Automated (run from the repo root)

| Command | What it does | Output |
|---|---|---|
| `tools/run_qgis.sh snap <label>` | Starts QGIS, waits for Cartouche, captures the window and a JSON report (visible toolbars, docks, Locator position, window flags, safe area, Cartouche log), then quits | `screenshots/<label>.png`, `.json` |
| `tools/run_qgis.sh windows <label>` | **Window tour** (Stage 2): opens and captures Layer Properties (three pages), Options, a Processing algorithm dialog, the attribute table, the Data Source Manager, the expression builder and the Layer menu, with the Processing Toolbox shown. It also reports every QGIS theme icon still visible there that Cartouche has no drawing for (`unmapped`) | `screenshots/<label>-<window>.png`, `<label>.windows.json` |
| `tools/run_qgis.sh designer <label> [fresh] [twice\|cycles=N] [tour] [atlas] [report] [keep]` | **Layout designer probe**: builds a small layout, opens the designer at 1500×950 and records its class, stylesheet, toolbars, panels, view delegates, every QGIS icon it shows (`unmapped` = no Cartouche drawing) and the ribbon (tabs, groups, buttons, quick access, which toolbars it hid), then captures and closes it, recording the designer layout QGIS saved. `fresh` starts from no saved designer layout; `cycles=N` opens and closes it N times; `tour` captures every ribbon tab and presses Pan, Zoom In and Select; `atlas` gives the layout an atlas and drives the ribbon's page selector; `report` opens a report with a section and edits it. With `QGIS_ARGS=--noplugins` it shows stock QGIS | `screenshots/<label>.designer.json`, `<label>-designer*.png` |
| `tools/run_qgis.sh edge <label>` | **Designer edge cases** (`tools/qgis_designer_edge.py`): a panel tab switch plus collapsing and expanding the ribbon before a close (saved layout compared with the same script under `QGIS_ARGS=--noplugins`); a toolbar turned on in one of two designers; Cartouche switched on over a 420 px designer, the ribbon expanded, Cartouche switched off; a page name and rejected text typed into the atlas page box. Puts back the settings it changes | `screenshots/<label>.edge.json` |
| `python3 tools/package.py [--check]` | With `--check`, validates sources only. Otherwise builds the installable `dist/cartouche_ui-<version>.zip` (reproducible: same sources, same bytes) and its SHA-256 after checking metadata, that every Python file compiles and that every mapped icon exists | `dist/` |
| `PROFILE=<fresh> tools/run_qgis.sh zip <label> <zip \| installed>` | **Install test**: installs the ZIP with QGIS's own *Install from ZIP* code into the given profile (or, with `installed`, only starts it), then checks that the plugin is a real folder, started, active, its ribbon on screen and a layout designer's ribbon present | `screenshots/<label>.zip.json`, `<label>-zip*.png` |
| `python3 tools/designer_state_compare.py <stock>.designer.json <cartouche>.designer.json` | Compares the designer layout QGIS saved after each close in two probe runs (both `fresh`), byte for byte, and decodes the toolbar rows. Exit 0 only if every close is identical | console |
| `QGIS_ARGS=--noplugins tools/run_qgis.sh snap <label>` | As `snap`, with extra QGIS options (here: no plugins, to see QGIS as if Cartouche were uninstalled). The report includes where each toolbar and panel sits | — |
| `tools/run_qgis.sh snap <label> tabs` | As above, plus an image of every ribbon tab | `screenshots/<label>-tab-<id>.png` |
| `tools/run_qgis.sh cycle <label>` | **Reversibility test**: stock → on → off → on → unload → reload, comparing full state snapshots between stages. Before unloading it saves the layout the way QGIS does at quit, then checks each toolbar's saved visibility against stock | `screenshots/<label>.cycle.json` (+ stage PNGs) |
| `tools/run_qgis.sh behave <label>` | **Behaviour test** (21 checks, real window): shortcuts, QGIS's split buttons, lazy menus, Map Only, plugin toolbars added, widened, removed and deleted at runtime, user-shown toolbars. Puts back what it changes | `screenshots/<label>.behave.json` |
| `tools/qpy.sh tools/icon_lint.py` | Checks every icon: viewBox, base and status colours, stroke widths | console |
| `tools/qpy.sh tools/icon_sheet.py --out <png>` | Renders the icon set at 16, 20 and 32 px on light and dark backgrounds | PNG |
| `tools/run_qgis.sh open` | Opens QGIS with the test profile for hands-on use | — |

## Local test results for 0.2.0

- **Designer** `117-on` matched the stock layout across five cycles. The edge cases (`118-edge`), reversibility (`119-cycle`) and behaviour (`120-behave`) passed. The window tour (`121-win`) logged no errors.
- **Installation** `122-zip-fresh` installed and activated Cartouche UI in a new profile.

### Additional development runs

- **Designer, five open/close cycles** `111-on` vs `85-stock`: saved designer layout **byte-identical** after every close. Report with section edits `100-report` vs `102-report-stock`: identical.
- **Designer edge cases** `112-edge` vs `97-edge-stock`: a panel tab switch plus collapse and expand, then close: identical to stock. Navigation turned on in designer A, designer B resized: both saves keep Navigation shown. Cartouche switched on over a 420 px designer: the ribbon starts collapsed, the window stays 420 px through expanding and switching off, and the automatic collapse is not saved as a preference. Atlas: typing "France" and leaving the box moves the atlas to France; "xyz" is replaced by QGIS's current page.
- **Missed clean-up recovery** `106-recover`: a saved layout planted with Cartouche's ribbon row and three toolbars saved hidden is cleaned at start-up; after the session `UI/state` has no ribbon row and all three toolbars shown.
- **Main-window clean-up cases** (offscreen, real Qt state blobs): default layout; a hidden toolbar first in row 1; a toolbar moved mid-row and hidden; a dock sharing a toolbar's name; no top toolbars with and without QGIS's empty rows; an unnamed toolbar. All restore to the stock rows and visibility.
- **Package** `dist/cartouche_ui-0.2.0.zip`: 642 files (619 icons), 0.31 MB, reproducible. **Installed with QGIS's own installer** into a new profile `107-zip-install`: a real folder of 642 files, version 0.2.0, started, active, ribbon and designer ribbon present. Reinstalled over the loaded copy `109-zip-upgrade` and `110-zip-narrow`, and started again `108-zip-start`: the same. QGIS's default designer size there (about 550 × 537 pt) shows the full tab names and the expanded ribbon.
- **Cycle** `103-cycle`, `113-cycle`: **PASS**. **Behaviour** `104-behave`: **PASS**. **Window tour** `105-win`: clean.

- **Designer ribbon, saved layout** `85-stock` vs `88-on` (`fresh cycles=5`): the designer layout QGIS saved after each of five open/close cycles is **byte-identical** to stock. Report designer `92-report-stock` vs `91-report` (`fresh twice`): identical. Without the layout keeper the panel splits drifted by 1–3 px (the ribbon's height and the taller panel title bars, shared out again with integer rounding); a leftover ribbon entry or a hidden toolbar would have stayed for every later designer.
- **Cycle with the designer ribbon** `89-cycle`: **PASS**. A designer opened in stock stays open through on, off, re-on, unload and reload: its toolbars, stylesheet, palette, delegates and its full `saveState()` hash equal stock when off and unloaded. Closing it with Cartouche on saves exactly the stock layout (`designerSavedEqualsStock`), with no Cartouche entry. QGIS's saved main-window layout no longer mentions `CartoucheRibbonBar` after unload (`savedStateMentionsCartouche` false): before this fix every session added one empty toolbar row to `UI/state`.
- **Designer ribbon tour** `81-on`, `93-on`: six tabs (Home, Insert, Arrange, Atlas, Output, View), every button with an icon, no Python errors. The ribbon's Pan and Select turn QGIS's tools on; its Zoom In doubles the view scale. All six designer toolbars are hidden; with `designer_ribbon` off they all stay.
- **Atlas page selector** `90-atlas`: disabled until atlas preview is on, like QGIS's own. Picking page 5 in the ribbon moves the atlas to feature 5 and QGIS's box to "5"; QGIS's Next moves both to 6; typing 12 moves the atlas to 12. It shares QGIS's list.
- **Report designer** `91-report`, `96-report`: "Report" pill, Report tab (Report Organizer, Print Report, Export PDF/Images/SVG), no Atlas tab, the Output tab without Print and Export. Editing a section (QGIS re-creates Undo/Redo) rebinds the quick-access Undo/Redo and keeps the Layout toolbar hidden.
- **Behaviour** `94-behave`: **PASS**, with the designer ribbon installed. **Window tour** `95-win`: clean, the same 13 deliberate exclusions.
- **Icons**: 619 (12 new for the designer ribbon), lint clean.

- **Layout designer** `72-on`: restyled, no Python errors; the only QGIS icon in the designer without a Cartouche drawing is the data-defined override button (excluded on purpose). Stock reference: `62-stock`.
- **Cycle with a layout designer** `68-cycle`: **PASS**. A designer stays open through every stage: Cartouche icons in it on 197, off 0, unloaded 0; its stylesheet, palette and delegates equal stock after off and unload.
- **Behaviour** `71-behave`: **PASS**, 21 of 21 (the real key press needs QGIS to be the frontmost app; `69-behave` ran with QGIS in the background and skipped it).
- **Stage 2 cycle** `60-cycle`: **PASS**. Besides everything below, each stage now records Cartouche icons on the main window's actions and buttons, every panel's palette (active and inactive colours), the item-view delegate classes, and the state of a dialog QGIS creates once in C++ and reuses (the Data Source Manager, opened and closed in every stage). Cartouche icons: stock 0, on 559, off 0, re-on 559, unloaded 0, reloaded 559. Off and unloaded match stock exactly, including the dialog's stylesheet and palette. 0 Python errors.
- **Pinned appearance** `56-cycle-pinned`: the same cycle with Cartouche pinned to Dark on a light Mac. Switching off and unloading return every panel to stock, inactive colours included.
- **Window tours** `57-win` (light), `59-dark` (dark): every window is restyled, no Python errors, no tracebacks. The only QGIS icons still classic there are deliberate exclusions (algorithm illustrations, field-type badges, the data-defined override button and the Qt logo) plus nine in the code editor's search bar, a later batch.
- **Behaviour** `58-behave`: **PASS**, 21 of 21, with Stage 2 active.
- **Shutdown**: five window tours in a row exit with code 0 and no traceback, after the fix for the abort described in the review section.
- **Icons**: 541 (194 Stage 1, 341 Stage 2, 6 state variants), lint clean.
- **Cycle** `38-cycle` (Stage 1): **PASS**. These checks report no difference: `off_vs_stock`, `unloaded_vs_stock`, `reon_vs_on`, `reloaded_vs_on`. In the layout saved at quit, all 20 toolbars have their stock visibility (`savedToolbarsVsStock` empty). The cycle also fails on any Python error QGIS logs (exceptions raised inside Qt callbacks never reach the harness otherwise). A self-test message at start proves that capture is live. 0 errors.
- **Behaviour** `37-behave`: **PASS**, 21 of 21 checks, 0 Python errors (details in the review section below).
- **Uninstall** `40-stock` → `41-on` → `42-gone`: a stock start, a real session with Cartouche ended by a normal quit, then a start with no plugins at all (`QGIS_ARGS=--noplugins tools/run_qgis.sh snap …`). All 20 toolbars match stock in visibility, area, row break and position. The only differences: the Web toolbar is empty because `--noplugins` also drops MetaSearch, which widens the Labels toolbar; the Processing results panel is missing for the same reason; and the Browser/Layers split moved by 25 px (see [Compatibility](FEASIBILITY.md#compatibility)).
- **Window geometry** `35-geom1..3`: three real quit-and-restart rounds with Cartouche on (title-bar flags `0x88c0f001`, safe area 32). The saved `UI/geometry` was identical each time (content 1100×600 at y 250, frame at y 218), so there is no drift.
- **QGIS UI themes** `39-blend`, `39-night`: Cartouche picks the light palette under Blend of Gray and the dark one under Night Mapping, and leaves the panels to the theme. Message log clean.
- **Start-up** `25-start`: Cartouche applies on `initializationCompleted`. Visible toolbars are only `CartoucheRibbonBar` and the Browser panel's own toolbar. Window flags `0x88c0f001`, safe area top 32. Message log clean.
- **Larger text** `26-font16`: with QGIS's font size set to 16 pt, Cartouche's text and rows scale to match, groups fold to icon-only from the right, and nothing clips. Message log clean.
- **Interface Customization** `27-custom`: with a customization file hiding Zoom In, the whole Labels toolbar and the Overview panel, the ribbon leaves out exactly those (Home, Style and View tabs checked). Message log clean.
- **Tab tour** `19-tour`: all 10 tabs render with no clipped labels, duplicates or stray dividers.
- **Light appearance** `16-light-fix`: ribbon, panels and status bar are readable. Two places where QGIS freezes colours were fixed.
- **Icons (Stage 1):** 194 icons, lint clean.

## Manual checklist (needs a person at the Mac)

Use `tools/run_qgis.sh open` after the test installation. These checks require physical input or visual judgement. Unchecked items remain unverified.

**Window and title row**

- [ ] Drag the window by an empty part of the title row; it moves smoothly, including onto a second display.
- [ ] Double-click an empty part of the title row; it follows *System Settings ▸ Desktop & Dock ▸ Double-click a window's title bar to* (try Zoom and Minimise).
- [ ] Click the quick-access buttons (New, Open, Save, Undo, Redo); they don't move the window.
- [ ] Traffic lights: close, minimise, and zoom (option-click too); the green button's tile menu.
- [ ] Native full screen in and out (⌃⌘F and the green button); the title row stays aligned and nothing overlaps the traffic lights afterwards.
- [ ] Stage Manager on: switch between QGIS and another app.
- [ ] Move between a Retina and a non-Retina display; the title row height and the traffic-light inset still look right.
- [ ] Mission Control and the Window menu show "Untitled Project — QGIS" or the project name.

**Commands and state**

- [ ] Start editing a vector layer; the Edit tab's tools enable and digitising works. The Advanced Digitizing panel and the snapping toolbar are QGIS's own and unchanged.
- [ ] Selection, Measure and Attribute Table drop-downs: the chosen tool sticks as in stock QGIS.
- [ ] ⌘K focuses the Locator in the title row, and results appear under it.
- [ ] Install or enable a plugin with a toolbar (e.g. QuickMapServices); its buttons appear in Plugins ▸ *(plugin name)*.
- [ ] View ▸ Toolbars still lists every toolbar. Showing one brings it back above the map; that is expected.
- [ ] Settings ▸ Interface Customization: hide a toolbar or action, apply, restart. Cartouche leaves it out of the ribbon (verified automatically with a prepared file; the dialog round trip still needs checking).
- [ ] Settings ▸ Options ▸ General ▸ change the font size and press OK; the ribbon, panel titles and status bar follow straight away (verified automatically at start-up; the live change still needs checking).
- [ ] Open a Print Layout: panels, Item Properties and the status bar follow Cartouche; the page, its items and the rulers look exactly as without Cartouche. Float a panel and re-dock it.
- [ ] In the designer ribbon, try a button from each tab (add a map, align two items, export a PDF, toggle the grid); each does what the QGIS toolbar button does. ⌘Z / ⌘⇧Z and other designer shortcuts work.
- [ ] With an atlas: turn on Preview Atlas, pick a page in the ribbon's page box and type a page number; the layout follows.
- [ ] Close the designer and reopen it with Cartouche switched off: QGIS's toolbars and panels are where they were before Cartouche.
- [ ] Open the 3D map view: it looks the same as without Cartouche.

**Appearance and accessibility**

- [ ] Switch macOS between Light and Dark while QGIS runs (appearance "Follow macOS"); the ribbon, icons, panels and status bar follow within a second.
- [ ] Settings ▸ Accessibility ▸ Display ▸ *Increase contrast*: text remains readable.
- [ ] VoiceOver (⌘F5): ribbon buttons read their labels (icon-only ones too), and the window title is announced.
- [ ] Keyboard only: every command is still reachable from the menu bar (⌃F2) and the Locator (⌘K).

**Off switch**

- [ ] Plugins ▸ Cartouche UI ▸ *Use Cartouche UI* off: the stock QGIS window returns immediately. Quit and restart: still stock, toolbars where they were.
- [ ] Hold ⌥ Option while QGIS starts: Cartouche is skipped for that session.
- [ ] Uninstall the plugin and restart: toolbars and panels are where they were before installation (the split between stacked panels may differ by a few pixels).
- [ ] Double-click the title row while in native full screen: nothing happens (the window stays in full screen).

## Adversarial code review

Four independent reviewers each read the plugin against the QGIS 4.4 source for one kind of risk: macOS window behaviour, functional parity with stock QGIS, lifecycle and compatibility, and styling and accessibility. Most wrote small headless probes to show the problem. A second agent per reviewer then tried to refute each finding. Of 22 findings, 2 were refuted and 20 confirmed. Two confirmed pairs describe the same problem, which leaves 18 distinct issues. 17 are fixed. The last one did not reproduce when measured (see the first row).

| Finding (severity) | Verdict | What changed | Evidence after the fix |
|---|---|---|---|
| Window grows 32 px per restart because QGIS saves `UI/geometry` while the title-bar hint is on (medium) | Confirmed by reading the code; **not reproduced** | Nothing. In Qt 6.11 the saved content rectangle already sits below the title bar | `35-geom1..3`: saved geometry identical across three real restarts with the hint on |
| Quit: `unload()` re-saved `UI/state` after other plugins had already removed their panels, and also when Cartouche had changed nothing (medium) | Confirmed | `unload()` no longer saves the layout. It sets the "shown" flag of exactly the toolbars it hid in the blob QGIS saved (`state.py`), and only if Cartouche was active. The toggle-off save is gone too | `38-cycle`: real quit order imitated; all 20 toolbars saved with stock visibility |
| Shortcuts of actions that only lived on hidden toolbars stopped working unless their tab was showing (medium) | Confirmed (headless probe) | Those actions, including those inside split buttons, are also attached to the always-visible title row | `37-behave`: 41 of 41 shortcuts keep a visible owner; a real ⌃⇧I press activates Identify |
| Widgets on plugin toolbars (Vector, Database, Web, or added later) became unreachable (medium; reported twice) | Confirmed | Toolbars holding widgets are never absorbed. Every toolbar Cartouche hides is watched, and it is shown again when a widget arrives | `37-behave`: a widget added to an absorbed toolbar and one added to the Vector toolbar are both on screen |
| Removed or deleted plugin toolbars left stale buttons, and teardown showed the removed toolbar as a ghost (medium) | Confirmed (probe) | Undo shows a toolbar only if it is still in the window's layout. Mirrors drop a source that was deleted or removed, checked on `destroyed`, the main window's `LayoutRequest` and tab switches | `37-behave`: no stale buttons after `removeToolBar` or delete; the removed toolbar stays hidden after teardown |
| Vertex Tool started as *All Layers* (QGIS's default is *Current Layer*) and could turn into a blank *Show Vertex Editor* button (medium) | Confirmed | Split buttons start from the QGIS button's current choice. `no_default_action` entries never become the default. Picks are passed to QGIS's button, so QGIS saves them. Select and Measure now stand in for QGIS's own buttons too | `37-behave`: Select, Measure and Vertex start from QGIS's choice; a pick changes QGIS's button and its saved setting; *Show Vertex Editor* never becomes the default |
| Digitizing-technique button followed only its own clicks (low) | Confirmed | It follows the QGIS button whenever QGIS changes the technique | `37-behave`: QGIS switches to curves; the ribbon follows |
| Map Only hid the ribbon but kept the transparent title bar, leaving no title and no drag area (medium; reported twice) | Confirmed | The title-bar treatment follows the ribbon's visibility | `37-behave`: Map Only gives the normal title bar back; leaving it restores the ribbon and the treatment, and the replaced toolbars stay hidden |
| Title-row double-click in full screen left full screen (low) | Confirmed | Double-click does nothing in full screen or when minimised, as on a real title bar | Manual checklist |
| *Open Layout* permanently disabled, because QGIS fills that menu only when it opens (low) | Confirmed | Menus QGIS fills lazily are never disabled; other menu buttons re-check when their menu changes | `37-behave`: enabled |
| Toolbars the user turned back on were hidden again on every rebuild or restart (low) | Confirmed | A user's View ▸ Toolbars choice is remembered (`cartouche_ui/shown_toolbars`) and wins over Cartouche | `37-behave`: a re-shown toolbar survives off/on |
| Locator shown even when hidden with Interface Customization (low) | Confirmed | A hidden Locator is left where it is | Code path; customization file test `27-custom` |
| Runtime plugin toolbars were never absorbed: the `ChildAdded` check never saw a `QToolBar` (low) | Confirmed (probe) | Scan on any child widget; the scan filters for toolbars | `37-behave`: a toolbar added at runtime is absorbed |
| Leaked connections and objects across rebuilds and unload (low) | Confirmed | Quick-access buttons keep their icon by themselves (no lambda on QGIS's actions); Cartouche's menu actions and settings dialog are deleted | `38-cycle` clean |
| Panels unreadable under QGIS's *Night Mapping* and *Blend of Gray* themes (high) | Confirmed | With a QGIS theme active, Cartouche styles only its own widgets and picks its palette from the theme's text colour | `29-blend`, `39-blend`, `39-night` |
| Selection in panels was a pale tint, almost the same as hover (medium) | Confirmed | Active selection uses the accent colour with contrasting text; inactive selection uses the soft tint | `28-a11y` |
| macOS *Increase contrast* ignored (low) | Confirmed | High-contrast palette variant, applied live | `28-a11y` |
| Collapse button had no accessible name, and its description didn't change (low) | Confirmed | "Hide Ribbon" or "Show Ribbon", following its state | `28-a11y` |
| Checked map tools look the same as hover (medium) | Refuted (stock QGIS is weaker) | Accent border added anyway | `28-a11y` |
| Fixed point sizes override the QGIS font size (medium) | Refuted (Cartouche already scales) | — | `26-font16` |

The review's probes and the refuters' notes are kept with the session's working files, not in this repository. The behaviour test reproduces every confirmed finding that can be checked automatically.

## Stage 2 adversarial review

Three reviewers read the Stage 2 code (`qss_ui.py`, `glyphs.py`, `iconswap.py`, `windows.py`, the Stage 2 parts of `plugin.py`) for lifecycle and crash safety, QGIS's own visual cues, and compatibility and performance. A refuter per reviewer tried to disprove each finding with its own probes. All 16 findings were confirmed, and all 16 are fixed.

| Finding (severity) | What changed | Evidence after the fix |
|---|---|---|
| Dialogs QGIS creates in C++ were tracked through a short-lived Python wrapper: switch-off and rebuilds never restored them, and the scan restyled them every 1.5 s (high; found twice) | Windows are held strongly and keyed by their C++ address; a rebuild replaces the window block; a final sweep strips any block left on a top-level window | `60-cycle`: the Data Source Manager is exactly stock after off and unload, and styled once while on |
| A minimum size on every push button made the expression builder's operator buttons overlap with no labels, and widened icon-only buttons (high) | No minimum sizes on buttons; the macOS padding only inside button boxes. Progress bars and search fields lost their minimum heights too, since Qt does not restore an original minimum when a rule is removed | `57-win-expression.png`: all ten operators visible |
| Two-state QGIS icons (locked when off, unlocked when on) became one-state (medium) | An icon built from more than one QGIS image is left as QGIS made it | Code path; state pairs elsewhere have their own Cartouche drawings |
| `border: none` on panel tree items erased colours QGIS models carry (medium) | Removed | Relief classes keep their colours (reviewer probe) |
| With Appearance pinned, switching off left panels with the pinned scheme's inactive colours (medium) | The appearance pin is undone first, so every other restore runs under the real scheme | `56-cycle-pinned` |
| If the glyph files cannot be written, check boxes, arrows and panel buttons vanished (medium) | A missing glyph drops its rule, so Fusion draws its own; glyphs fall back to a temporary folder first | Code path |
| A plugin dialog that styles itself after Cartouche styled it was overridden (low) | Cartouche steps back and leaves it alone | Code path |
| Theme and font were read from settings QGIS applies only after a restart (low) | The live theme name and application font are used | Code path |
| The recoloured icon cache ignored Increase Contrast (low; found twice) | The cache folder is named after the colours written; writes are atomic | Code path |
| Right-to-left languages: chevrons and the sidebar hairline were not mirrored (low) | Mirrored | Code path |
| The scroll thumb on Processing's light help pane was invisible in dark mode (low) | Light-mode thumb there | `59-dark-processing.png` |
| Cartouche icons that QGIS copies to another object stayed after switch-off (low) | A reverse map restores them on teardown | Code path |
| Accent strokes vanished on accent-selected rows (low) | Selected rows of the active window draw a white variant of the icon | Code path |
| A plugin's persistent context-menu action kept Cartouche's icon after switch-off (low) | Only actions owned by the menu are swapped in place; others are recorded and restored | Code path |

Found by testing before the review, and fixed:
- An abort at QGIS shutdown: restoring an icon on teardown emitted QAction.changed into a slot that queued a re-swap, which ran after teardown, put the Cartouche icon back and left a slot on a deleted object. The process aborted when QGIS changed that action at quit. The swapper now disconnects before restoring and stops completely, and every slot connected to a QGIS object catches its own exceptions.
- A chevron drawn over the label of every default push button (a `:default::menu-indicator` rule).
- Six QGIS states that two different icons express were mapped to one Cartouche drawing. They now have their own: CRS on/off, stored filter, active feature action, disabled mesh isolines and vectors, bad layer in critical red.

The review also measured the costs:
- the 1.5 s window scan: 0.05 ms per tick;
- recognising a new icon: 17–54 µs;
- the palette and icon pass on a 5,000-widget dialog: 45 ms + 83 ms, once.

Pixmap icons are now skipped before any work, which removes the per-paint cost in the Processing Toolbox's GDAL rows.

## Designer ribbon review

Four reviewers (lifecycle and trace, Qt safety, functional parity, the saved-state parser) read the designer ribbon, the layout keeper and the main-window clean-up, and one verifier per reviewer tried to refute each finding with its own offscreen probes and the QGIS and Qt sources. 23 findings: 21 confirmed, 1 uncertain, 1 refuted. Several were found by more than one reviewer; all confirmed ones and the uncertain one are fixed.

| Finding (severity after verification) | What changed | Evidence after the fix |
|---|---|---|
| A View ▸ Toolbars toggle in one designer kept that toolbar hidden in every other open designer, and QGIS could save it hidden (major; found three times) | The user's choice counts only for the toolbar in the window where it was made | `112-edge` p2 |
| Restoring the last tab expanded a collapsed ribbon, losing the user's choice and the short-window collapse (major; found twice) | Tab first, then the collapsed state | `112-edge` p3 |
| A short designer grew when the ribbon attached, and QGIS saves the geometry on the Close event, before `layoutDesignerWillBeClosed` (minor) | Collapse and toolbar hiding happen before the ribbon shows; the hand-back runs on the Close event; on undo the ribbon goes before QGIS's toolbars return (that order had grown a 420 px window to 494 px in the first edge run) | `112-edge` p3: 420 px throughout |
| The size restore at switch-off was clamped by a stale minimum size, and did not follow a user's expand (minor) | Layout settled before the resize; the noted size follows the user's collapse and expand | `112-edge` p3 |
| The automatic short-window collapse was saved as the user's preference (minor; found twice) | Saved only when the user collapsed or expanded | `112-edge` p3 |
| Atlas page box: a page name typed and left with Tab or a click was not applied; rejected text stayed on screen (minor; found twice) | Commits on `editingFinished` like QGIS's box; resyncs after every hand-over | `112-edge` p4 |
| A plugin split button counted as covered when only its default action was (minor) | Covered only when every action it offers is | Code path |
| The window styler styled a new designer from the focus signal, which macOS delivers inside `show()`, before the keeper noted the stock layout (minor) | Designers are not styled from the focus signal; the styler asks the keeper to note any designer first | `111-on` |
| The exact hand-back was skipped after ordinary use: a panel tab switch or the ribbon's collapse button counted as a layout change (minor; found twice) | Both are put back as they settled before the comparison; the user's front tabs are brought forward again afterwards | `112-edge` p1 |
| Changes made by a script or plugin in the first 800 ms were reverted by the exact hand-back (minor) | "Settled" is noted right after Cartouche's own changes, re-noted later only if macOS resized the window | Code path |
| Unnamed plugin toolbars that Cartouche absorbed were saved hidden and stayed hidden, also after uninstall (major) | Unnamed toolbars are never absorbed | Offscreen case "unnamed toolbar" |
| An absorbed toolbar sharing its name with a dock widget stayed hidden after quit (minor) | Shown flags are set only inside the parsed toolbar section | Offscreen case "dock shares a name" |
| When the ribbon shared a row, the clean-up left a split row (minor; found twice) | The main ribbon is anchored at the first toolbar of the first top row in layout order, so it always has a row of its own | Offscreen cases "hidden first in row 1", "moved mid-row" |
| With no top toolbars the ribbon joined, and the clean-up deleted, one of QGIS's empty top rows per session (minor) | The clean-up keeps that row | Offscreen cases "no top toolbars" |
| A missed quit-time clean-up would leave the replaced toolbars hidden for good (uncertain) | Cartouche notes the toolbars it hides; at start-up it cleans a saved layout that still holds its ribbon, before QGIS restores it | `106-recover` |
| Empty rows left by earlier development builds are never cleaned (refuted: no release wrote them, and current builds add none) | — | — |

## Layout designer review

One reviewer read the designer extension (`qss_ui.toolbars/statusbar/designer`, the designer path in `windows.py`, the `layoutDesignerOpened` hook) and a refuter checked each finding with its own probes. All 6 were confirmed and are fixed.

| Finding (severity) | What changed |
|---|---|
| D1: toolbars lost their visible grip; the drag handle became an invisible 4 px strip (medium) | Fusion's grip is kept, at 8 px |
| D2: the selected dock tab got a 2 px bottom edge from the dialog tab rule (low) | Full-border shorthand on the segment; dialog rules no longer reach dock tab bars (D3) |
| D3: a dialog another plugin parents to the designer, and that styles itself, inherited Cartouche's dialog rules (low) | Dialog rules inside the designer are scoped to its panels and status bar |
| D4: asymmetric toolbar padding grew each toolbar row by 7 px (low) | Uniform padding |
| D5: the token palette never reaches children of a window with a stylesheet, as the docs claimed (low) | Docs corrected: windows get only their own background from the palette, and input fields keep QGIS's palette. The panel-palette step, which had no visible effect, was removed. The inactive-colour copy now runs on the window only |
| D6: docs and a comment still described the designer as untouched (low) | Corrected |

The reviewer also verified several things as fine:
- the canvas surround, page, items, handles, guides and rulers are untouched;
- QGIS's self-painted widgets in Item Properties keep their size and behaviour;
- tab texts, order and QGIS's tab-text lookups are unchanged;
- the designer's saved window state holds only panel pixel sizes;
- rebuilding a 400-widget Item Properties panel costs 66 ms instead of 43 ms.

