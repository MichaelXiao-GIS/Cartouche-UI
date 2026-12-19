# Cartouche UI design notes

## Direction

Cartouche borrows the *task-grouped ribbon* idea from ArcGIS Pro and RustGIS, so commands are grouped by what you're doing (navigate, add data, select, inspect, edit, analyse, style, lay out). It expresses that idea in macOS terms: the title bar is unified with the app, materials are calm and flat, the system light/dark appearance is followed, and the native menu bar stays the complete command index. It copies no product's trade dress, colours or icons.

The principles are:

- **Content first.** The map and panels are the work. The chrome is quiet: there are no gradients, and accent colour appears only where it carries meaning (selected tab, checked tool, focus).
- **One command, one place.** Each ribbon command appears once. Rarely used items stay in QGIS's own menus, reached from the ribbon's menu buttons and from the menu bar.
- **Labels on what you hunt for, icons on what you repeat.** Large buttons are labelled, and small buttons are labelled until space runs out. When the window narrows, groups collapse to icon-only from the right, then the page scrolls. Labels are never cut off mid-word.
- **Native where it counts.** The menu bar and window title bars stay native. QGIS runs its dialogs and Qt menus in Qt's Fusion style on the tested Mac. Cartouche restyles them on top of Fusion, never by replacing the style, and keeps QGIS's own data colours and state cues.

## Layout

| Area | Default height | Contents |
|---|---|---|
| Title row | 38 px | Window controls, New, Open, Save, Undo, Redo, centred project title and Locator (⌘K) |
| Tab row | 30 px | Project, Home, Data, Edit, Analysis, Style, View, Layout, Plugins, Settings, Help and the collapse control |
| Ribbon page | 92 px | Commands grouped by task. Home includes Navigate, Layer and Selection. |
| Workspace | Flexible | Map canvas and dock panels |
| Status bar | Set by QGIS | Coordinates, scale, magnifier, rotation, rendering, CRS and messages |

- **Project** (the green pill) opens QGIS's Project menu. It plays the role of the backstage or File menu.
- **The collapse control** at the right of the tab row hides the ribbon pages and keeps the tab row (the setting is remembered). Double-clicking a tab also toggles it. With the ribbon collapsed, clicking a tab shows its page again.

## Tokens (`plugin/cartouche_ui/tokens.py`)

| Token | Light | Dark | Use |
|---|---|---|---|
| chrome | `#E9ECF0` | `#1B1E23` | title row, tab row |
| ribbon | `#F5F6F8` | `#23272D` | ribbon page |
| panel | `#FAFBFC` | `#1E2126` | dock panels |
| hairline | `#D6DAE0` | `#343A42` | 1 px separators |
| text | `#1F2328` | `#E6E8EB` | primary text |
| text2 | `#5B6270` | `#A0A7B2` | captions, secondary |
| text3 | `#A3A9B3` | `#5E6672` | disabled only |
| accent | `#2F6FED` | `#5B9BFF` | selected tab underline, focus ring, selection |
| checked | `#DCE6FB` | `#243A60` | checked tool background |
| brand | `#0E7C6B` | `#0F8370` | Project pill |

Measured contrast (WCAG 2.2):

- **text:** 12.2–15.3:1.
- **text2:** 5.2–6.9:1.
- **icons:** 11.2–12.8:1.
- **Project pill**, white on brand: 5.1:1 (light), 4.67:1 (dark).
- **accent:** used only for non-text indicators, which need at least 3:1. It measures 3.8–6.0:1.
- **text3:** used only for disabled controls, which WCAG exempts. It sits near macOS's own disabled-label contrast.

Type follows the macOS system font: 13 pt base, 11 pt ribbon labels, 10 pt group captions and status bar. Spacing is on a 4 px grid, with a 6 px radius for buttons and 4 px for small controls.

## Icons (`plugin/cartouche_ui/icons/`)

The plugin includes 619 original icons.

- 24×24 grid with 2 px padding, 1.6 or 1.4 px round-capped strokes.
- The base colours are ink `#1F2328` and accent `#2F6FED`. Status icons can also use danger, warning and success colours. At runtime `icons.py` swaps them for the active palette's icon colours, and for a single grey in the disabled state.
- Accent marks only meaning: a badge for add, remove, edit or save, the active element, or a modifying arrow.
- Shared metaphors are kept consistent across the set: a plate means a layer, a stack of plates means layers, a cylinder means a database, a globe means a web service, a dashed rectangle plus cursor means selection, and a magnifier means zoom. Text is shown as short strokes, never letters.
- Large and small ribbon buttons use the same SVG, checked at 16, 24 and 32 px.

Known weak spots, for a later polish pass:

- Mesh icons at 16 px @1x.
- The WFS and WCS icons are busy.
- The XYZ tiles icon looks too much like the panels icon.
- The MSSQL and Oracle icons differ only by a small glyph.
- The "New … layer" icons use a sparkle badge rather than the plus badge the rest of the set uses for add.

Third-party plugin buttons keep their own icons. QGIS also supplies icons for unmapped commands, algorithm illustrations, field-type badges and data-defined overrides.

## Panels, menus and dialogs

The [design tokens](../plugin/cartouche_ui/tokens.py) supply the colours and dimensions used by the [window styles](../plugin/cartouche_ui/qss_ui.py).

- **Panel header:** the title at the QGIS font size − 2 pt, semibold, secondary colour. Float and close buttons are 12 px line glyphs in 20 px boxes; they turn darker with a soft background on hover. The header and the panel toolbar read as one block, closed by a hairline.
- **Panel trees:**
  - text at the QGIS font size − 1 pt, rows of at least 24 px, 8 px chevrons;
  - 14 px check boxes, inverted on a selected row;
  - a full-width accent band for the selection (a soft tint when the panel is not focused);
  - QGIS's bold layers, underlined current layer and faded hidden layers are kept.
- **Tabbed panels:** a segmented control at the bottom, where QGIS keeps the tabs.
- **Menus:** 24 px rows, accent highlight with a 5 px radius, inset separators, and a check or dot for checkable items. The pop-up itself stays square: rounded pop-ups would need a change to each menu window.
- **Dialogs:**
  - options-style sidebars become a source list with rounded selection;
  - push buttons are pills, with the default button in accent;
  - tabs use the ribbon's underline, and group boxes are cards;
  - text fields, spin boxes and combo boxes keep QGIS's own look and colours: no stylesheet touches them, so QGIS's yellow and red validity cues stay.
- **Print Layout designer:** flat toolbars (grips kept), the panel treatment with segmented tabs, the dialog look inside Item Properties, a slim status bar and Cartouche icons throughout, including item-type glyphs in the Items list. The layout page, its items and the rulers are never styled.
- **Print Layout designer ribbon:** the main window's ribbon language in the designer, without the title row (the designer keeps its native title bar): a "Layout" or "Report" pill opening QGIS's Layout/Report menu, then the tabs Home (clipboard, navigate, selection, modify), Insert (layout, maps, map elements, text, graphics, data), Arrange (group, lock, order, align, distribute, resize), Atlas for print layouts or Report for reports, Output (page, print, export, template) and View (preview, show, snap, guides, panels, window, options). Save Project, Undo and Redo sit at the right end of the tab row with the collapse button. Twelve icons were drawn for it (rulers, guides, snapping, page properties, printer setup, paste in place, dynamic text, report organizer, item properties). In a narrow designer the quick-access buttons give way before any tab name is shortened, small buttons fold to icons from the right, and a thin band under the page carries the scroll bar so the group captions stay readable; a designer under 480 px opens with the ribbon collapsed.
- **Icons:** Browser items are told apart by silhouette family (places, server databases, file databases, packages, web services, tiles). Database and service emblems are abstract accent marks, never brand logos. Status icons use the warning, error and success colours, and states QGIS draws with two icons have two Cartouche drawings. On an accent-selected row an icon turns white.

## The title row

- The macOS window title text is hidden. Cartouche draws the same title centred in its own row, elided in the middle if space is short. The window title itself is unchanged, so Mission Control, the Window menu and VoiceOver still read it.
- **Dragging the window:** press anywhere empty in the title row and move.
- **Double-click** follows *System Settings ▸ Desktop & Dock ▸ Double-click a window's title bar to* (Zoom, Fill, Minimise or nothing).
