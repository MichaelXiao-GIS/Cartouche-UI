"""Declarative layout of the Cartouche ribbon in the Print Layout / report designer.

Verified spec: research/15-designer-ribbon-spec.md (names checked against a stock
QGIS 4.4 designer and its live item registry). Same format as ribbon_spec.py, plus
the kinds and keys documented below.

Same format as ribbon_spec.py (Stage 1), plus:
  tab / group key "only": "print" | "report"   shown only for that master-layout type
  ("action", "@undo" | "@redo" | "@cut" | "@copy" | "@paste", size)
                                         QGIS actions created in C++ without an objectName,
                                         resolved by DESIGNER_DYNAMIC rules
  ("additem", key, size)                 an add-item tool (QgsLayoutItemGuiRegistry), see DESIGNER_ITEM_TOOLS
  ("itemgroup", groupId, label, icon, size)
                                         split button over every add-item tool of a registry group
                                         ("shapes", "nodes"); follows QGIS's group QToolButton
  ("combo", "@atlasPage", size, label)   stand-in for QGIS's atlas page QComboBox (shares its model)
  ("menu", "@dynamicText", ...)          QGIS's "Add Dynamic Text" menu (no objectName)
"""

DESIGNER_PILL = {"menu": "mLayoutMenu", "label": {"print": "Layout", "report": "Report"}}

DESIGNER_QUICK_ACCESS = ["mActionSaveProject", "@undo", "@redo"]

DESIGNER_TABS = [
    {
        "id": "home",
        "title": "Home",
        "groups": [
            {
                "title": "Clipboard",
                "items": [
                    ("action", "@paste", "large"),
                    ("action", "@cut"),
                    ("action", "@copy"),
                    ("action", "mActionPasteInPlace"),
                    ("action", "mActionDeleteSelection"),
                ],
            },
            {
                "title": "Navigate",
                "items": [
                    ("action", "mActionPan", "large"),
                    ("action", "mActionZoomTool"),
                    ("action", "mActionZoomIn"),
                    ("action", "mActionZoomOut"),
                    ("action", "mActionZoomAll"),
                    ("action", "mActionZoomActual"),
                    ("action", "mActionZoomToWidth"),
                    ("action", "mActionRefreshView"),
                ],
            },
            {
                "title": "Selection",
                "items": [
                    ("action", "mActionSelectMoveItem", "large"),
                    ("action", "mActionSelectAll"),
                    ("action", "mActionDeselectAll"),
                    ("action", "mActionInvertSelection"),
                    ("action", "mActionSelectNextAbove"),
                    ("action", "mActionSelectNextBelow"),
                ],
            },
            {
                "title": "Modify",
                "items": [
                    ("action", "mActionMoveItemContent", "large"),
                    ("action", "mActionEditNodesItem", "large"),
                ],
            },
        ],
    },
    {
        "id": "insert",
        "title": "Insert",
        "groups": [
            {
                "title": "Layout",
                "items": [
                    ("action", "mActionNewLayout", "large"),
                    ("action", "mActionAddPages", "large"),
                    ("action", "mActionLoadFromTemplate"),
                    ("action", "mActionDuplicateLayout"),
                    ("action", "mActionLayoutManager"),
                ],
            },
            {
                "title": "Maps",
                "items": [
                    ("additem", "map", "large"),
                    ("additem", "3dmap"),
                    ("additem", "profile"),
                ],
            },
            {
                "title": "Map Elements",
                "items": [
                    ("additem", "legend", "large"),
                    ("additem", "scalebar"),
                    ("additem", "northarrow"),
                ],
            },
            {
                "title": "Text",
                "items": [
                    ("additem", "label", "large"),
                    ("menu", "@dynamicText", "Dynamic Text", "dynamicText"),
                    ("additem", "html"),
                ],
            },
            {
                "title": "Graphics",
                "items": [
                    ("additem", "picture", "large"),
                    ("itemgroup", "shapes", "Shape", "shapes"),
                    ("itemgroup", "nodes", "Node Item", "layoutAddPolyline"),
                    ("additem", "arrow"),
                    ("additem", "marker"),
                ],
            },
            {
                "title": "Data",
                "items": [
                    ("additem", "table", "large"),
                    ("additem", "fixedtable"),
                    ("additem", "chart"),
                ],
            },
            {
                "title": "More",
                "items": [
                    ("menu", "mItemMenu", "All Items", "ui-plus", "large"),
                ],
            },
        ],
    },
    {
        "id": "arrange",
        "title": "Arrange",
        "groups": [
            {
                "title": "Group",
                "items": [
                    ("action", "mActionGroupItems", "large"),
                    ("action", "mActionUngroupItems", "large"),
                ],
            },
            {
                "title": "Lock",
                "items": [
                    ("action", "mActionLockItems", "large"),
                    ("action", "mActionUnlockAll", "large"),
                ],
            },
            {
                "title": "Order",
                "items": [
                    ("action", "mActionMoveItemsToTop", "large"),
                    ("action", "mActionMoveItemsToBottom", "large"),
                    ("action", "mActionRaiseItems"),
                    ("action", "mActionLowerItems"),
                ],
            },
            {
                "title": "Align",
                "items": [
                    ("action", "mActionAlignLeft"),
                    ("action", "mActionAlignHCenter"),
                    ("action", "mActionAlignRight"),
                    ("action", "mActionAlignTop"),
                    ("action", "mActionAlignVCenter"),
                    ("action", "mActionAlignBottom"),
                ],
            },
            {
                "title": "Distribute",
                "items": [
                    ("action", "mActionDistributeLeft"),
                    ("action", "mActionDistributeHCenter"),
                    ("action", "mActionDistributeRight"),
                    ("action", "mActionDistributeTop"),
                    ("action", "mActionDistributeVCenter"),
                    ("action", "mActionDistributeBottom"),
                    ("action", "mActionDistributeHSpace"),
                    ("action", "mActionDistributeVSpace"),
                ],
            },
            {
                "title": "Resize",
                "items": [
                    ("action", "mActionResizeNarrowest"),
                    ("action", "mActionResizeWidest"),
                    ("action", "mActionResizeToSquare"),
                    ("action", "mActionResizeShortest"),
                    ("action", "mActionResizeTallest"),
                ],
            },
        ],
    },
    {
        "id": "atlas",
        "title": "Atlas",
        "only": "print",
        "groups": [
            {
                "title": "Atlas",
                "items": [
                    ("action", "mActionAtlasSettings", "large"),
                    ("action", "mActionAtlasPreview", "large"),
                ],
            },
            {
                "title": "Feature",
                "items": [
                    ("action", "mActionAtlasPrev", "large"),
                    ("action", "mActionAtlasNext", "large"),
                    ("action", "mActionAtlasFirst"),
                    ("action", "mActionAtlasLast"),
                    ("combo", "@atlasPage", "small", "Page"),
                ],
            },
            {
                "title": "Output",
                "items": [
                    ("action", "mActionPrintAtlas", "large"),
                    # QGIS's own split button (QWidgetAction "AtlasExport"): starts from QGIS's saved choice
                    ("toolbutton", "AtlasExport", "large", "Export Atlas", True),
                ],
            },
        ],
    },
    {
        "id": "report",
        "title": "Report",
        "only": "report",
        "groups": [
            {
                "title": "Report",
                "items": [
                    ("action", "mActionReportSettings", "large"),
                ],
            },
            {
                "title": "Output",
                "items": [
                    ("action", "mActionPrintReport", "large"),
                    ("action", "mActionExportReportAsPDF", "large"),
                    ("action", "mActionExportReportAsImage"),
                    ("action", "mActionExportReportAsSVG"),
                ],
            },
        ],
    },
    {
        "id": "output",
        "title": "Output",
        "groups": [
            {
                "title": "Page",
                "items": [
                    ("action", "mActionPageProperties", "large"),
                    ("action", "mActionLayoutProperties"),
                    ("action", "mActionPageSetup"),
                ],
            },
            {
                "title": "Print",
                "only": "print",
                "items": [
                    ("action", "mActionPrint", "large"),
                ],
            },
            {
                "title": "Export",
                "only": "print",
                "items": [
                    ("action", "mActionExportAsPDF", "large"),
                    ("action", "mActionExportAsImage", "large"),
                    ("action", "mActionExportAsSVG", "large"),
                ],
            },
            {
                "title": "Template",
                "items": [
                    ("action", "mActionSaveAsTemplate", "large"),
                ],
            },
        ],
    },
    {
        "id": "view",
        "title": "View",
        "groups": [
            {
                "title": "Preview",
                "items": [
                    ("menu", "menuPreview", "Preview", "preview", "large"),
                ],
            },
            {
                "title": "Show",
                "items": [
                    ("action", "mActionShowRulers"),
                    ("action", "mActionShowGrid"),
                    ("action", "mActionShowGuides"),
                    ("action", "mActionShowBoxes"),
                    ("action", "mActionShowPage"),
                ],
            },
            {
                "title": "Snap",
                "items": [
                    ("action", "mActionSnapGrid"),
                    ("action", "mActionSnapGuides"),
                    ("action", "mActionSmartGuides"),
                ],
            },
            {
                "title": "Guides",
                "items": [
                    ("action", "mActionManageGuides"),
                    ("action", "mActionClearGuides"),
                ],
            },
            {
                "title": "Panels",
                "items": [
                    ("menu", "mPanelsMenu", "All Panels", "panels", "large"),
                    ("dock", "ItemDock"),
                    ("dock", "LayoutDock"),
                    ("dock", "ItemsDock"),
                    ("dock", "GuideDock"),
                    ("dock", "UndoDock"),
                ],
            },
            {
                "title": "Window",
                "items": [
                    ("action", "mActionToggleFullScreen", "large"),
                    ("action", "mActionHidePanels"),
                    ("menu", "mToolbarMenu", "Toolbars", "toolbars"),
                ],
            },
            {
                "title": "Options",
                "items": [
                    ("action", "mActionOptions", "large"),
                    ("action", "mActionKeyboardShortcuts"),
                ],
            },
        ],
    },
]

# Short ribbon labels (the QGIS action keeps its own text in menus, tooltips and
# the shortcut editor). Not listed on purpose: mActionNewLayout and
# mActionDuplicateLayout, so the button shows QGIS's own text, which QGIS
# switches to "New Report…" / "Duplicate Report…" in a report designer.
DESIGNER_LABELS = {
    "@paste": "Paste",
    "@cut": "Cut",
    "@copy": "Copy",
    "@undo": "Undo",
    "@redo": "Redo",
    "mActionPasteInPlace": "Paste in Place",
    "mActionDeleteSelection": "Delete",
    "mActionPan": "Pan",
    "mActionZoomTool": "Zoom",
    "mActionZoomIn": "Zoom In",
    "mActionZoomOut": "Zoom Out",
    "mActionZoomAll": "Zoom Full",
    "mActionZoomActual": "Zoom 100%",
    "mActionZoomToWidth": "Zoom to Width",
    "mActionRefreshView": "Refresh",
    "mActionSelectMoveItem": "Select",
    "mActionSelectAll": "Select All",
    "mActionDeselectAll": "Clear Selection",
    "mActionInvertSelection": "Invert",
    "mActionSelectNextAbove": "Next Above",
    "mActionSelectNextBelow": "Next Below",
    "mActionMoveItemContent": "Move Content",
    "mActionEditNodesItem": "Edit Nodes",
    "mActionAddPages": "Add Pages",
    "mActionLoadFromTemplate": "From Template",
    "mActionLayoutManager": "Layout Manager",
    "item:map": "Map",
    "item:3dmap": "3D Map",
    "item:profile": "Elevation Profile",
    "item:legend": "Legend",
    "item:scalebar": "Scale Bar",
    "item:northarrow": "North Arrow",
    "item:label": "Label",
    "item:html": "HTML",
    "item:picture": "Picture",
    "item:arrow": "Arrow",
    "item:marker": "Marker",
    "item:rectangle": "Rectangle",
    "item:ellipse": "Ellipse",
    "item:triangle": "Triangle",
    "item:polygon": "Polygon",
    "item:polyline": "Polyline",
    "item:table": "Attribute Table",
    "item:fixedtable": "Fixed Table",
    "item:chart": "Chart",
    "mActionGroupItems": "Group",
    "mActionUngroupItems": "Ungroup",
    "mActionLockItems": "Lock",
    "mActionUnlockAll": "Unlock All",
    "mActionMoveItemsToTop": "Bring to Front",
    "mActionMoveItemsToBottom": "Send to Back",
    "mActionRaiseItems": "Raise",
    "mActionLowerItems": "Lower",
    "mActionAlignLeft": "Left",
    "mActionAlignHCenter": "Center",
    "mActionAlignRight": "Right",
    "mActionAlignTop": "Top",
    "mActionAlignVCenter": "Middle",
    "mActionAlignBottom": "Bottom",
    "mActionDistributeLeft": "Left Edges",
    "mActionDistributeHCenter": "H. Centers",
    "mActionDistributeRight": "Right Edges",
    "mActionDistributeTop": "Top Edges",
    "mActionDistributeVCenter": "V. Centers",
    "mActionDistributeBottom": "Bottom Edges",
    "mActionDistributeHSpace": "H. Spacing",
    "mActionDistributeVSpace": "V. Spacing",
    "mActionResizeNarrowest": "Narrowest",
    "mActionResizeWidest": "Widest",
    "mActionResizeToSquare": "Square",
    "mActionResizeShortest": "Shortest",
    "mActionResizeTallest": "Tallest",
    "mActionAtlasSettings": "Atlas Settings",
    "mActionAtlasPreview": "Preview Atlas",
    "mActionAtlasPrev": "Previous",
    "mActionAtlasNext": "Next",
    "mActionAtlasFirst": "First",
    "mActionAtlasLast": "Last",
    "mActionPrintAtlas": "Print Atlas",
    "mActionExportAtlasAsImage": "Export Atlas as Images",
    "mActionExportAtlasAsSVG": "Export Atlas as SVG",
    "mActionExportAtlasAsPDF": "Export Atlas as PDF",
    "mActionReportSettings": "Report Organizer",
    "mActionPrintReport": "Print Report",
    "mActionExportReportAsPDF": "Export PDF",
    "mActionExportReportAsImage": "Export Images",
    "mActionExportReportAsSVG": "Export SVG",
    "mActionPageProperties": "Page Properties",
    "mActionLayoutProperties": "Layout Properties",
    "mActionPageSetup": "Printer Setup",
    "mActionPrint": "Print",
    "mActionExportAsPDF": "Export PDF",
    "mActionExportAsImage": "Export Image",
    "mActionExportAsSVG": "Export SVG",
    "mActionSaveAsTemplate": "Save as Template",
    "mActionShowRulers": "Rulers",
    "mActionShowGrid": "Grid",
    "mActionShowGuides": "Guides",
    "mActionShowBoxes": "Bounding Boxes",
    "mActionShowPage": "Pages",
    "mActionSnapGrid": "Snap to Grid",
    "mActionSnapGuides": "Snap to Guides",
    "mActionSmartGuides": "Smart Guides",
    "mActionManageGuides": "Manage Guides",
    "mActionClearGuides": "Clear Guides",
    "ItemDock": "Item Properties",
    "LayoutDock": "Layout",
    "ItemsDock": "Items",
    "GuideDock": "Guides Panel",
    "UndoDock": "Undo History",
    "mActionToggleFullScreen": "Full Screen",
    "mActionHidePanels": "Hide Panels",
    "mActionOptions": "Layout Options",
    "mActionKeyboardShortcuts": "Shortcuts",
    "mActionSaveProject": "Save Project",
}

# Cartouche icon key per ribbon item (icons/<key>.svg). None = no Cartouche key:
# the button keeps the QGIS action's own icon, which Stage 2 already swaps on
# the designer through icon_map.json (used where QGIS changes the icon per
# layout type). Keys marked NEW in the report have no drawing yet; the value
# given here is the closest existing drawing, to use until one is drawn.
DESIGNER_ICONS = {
    "mActionSaveProject": "mActionSaveProject",
    "@undo": "mActionUndo",
    "@redo": "mActionRedo",
    "@paste": "mActionPasteFeatures",
    "@cut": "mActionCutFeatures",
    "@copy": "mActionCopyFeatures",
    "mActionPasteInPlace": "pasteInPlace",
    "mActionDeleteSelection": "ui-trash",
    "mActionPan": "mActionPan",
    "mActionZoomTool": "zoomToArea",
    "mActionZoomIn": "mActionZoomIn",
    "mActionZoomOut": "mActionZoomOut",
    "mActionZoomAll": "mActionZoomFullExtent",
    "mActionZoomActual": "mActionZoomActualSize",
    "mActionZoomToWidth": "zoomXAxis",
    "mActionRefreshView": "mActionDraw",
    "mActionSelectMoveItem": "mActionSelectFeatures",
    "mActionSelectAll": "mActionSelectAll",
    "mActionDeselectAll": "mActionDeselectAll",
    "mActionInvertSelection": "mActionInvertSelection",
    "mActionSelectNextAbove": "arrowUp",
    "mActionSelectNextBelow": "arrowDown",
    "mActionMoveItemContent": "moveItemContent",
    "mActionEditNodesItem": "mActionVertexTool",
    "mActionNewLayout": None,  # QGIS swaps mActionNewLayout.svg / mActionNewReport.svg per type
    "mActionAddPages": "layoutNewPage",
    "mActionLoadFromTemplate": "layoutTemplateFile",
    "mActionDuplicateLayout": "duplicate",
    "mActionLayoutManager": "mActionShowLayoutManager",
    "item:map": "layoutMap",
    "item:3dmap": "layoutAdd3DMap",
    "item:profile": "layoutAddProfile",
    "item:legend": "layoutAddLegend",
    "item:scalebar": "scaleBar",
    "item:northarrow": "northArrow",
    "item:label": "layoutAddLabel",
    "@dynamicText": "dynamicText",
    "item:html": "layoutAddHtml",
    "item:picture": "image",
    "group:shapes": "shapes",
    "item:rectangle": "annotationRectangle",
    "item:ellipse": "layoutAddEllipse",
    "item:triangle": "layoutAddTriangle",
    "group:nodes": "layoutAddPolyline",
    "item:polygon": "annotationPolygon",
    "item:polyline": "annotationLine",
    "item:arrow": "layoutAddArrow",
    "item:marker": "annotationMarker",
    "item:table": "tableLoad",
    "item:fixedtable": "layoutAddTable",
    "item:chart": "layoutAddChart",
    "mItemMenu": "ui-plus",
    "mActionGroupItems": "groupItems",
    "mActionUngroupItems": "ungroupItems",
    "mActionLockItems": "lockItems",
    "mActionUnlockAll": "unlockAll",
    "mActionMoveItemsToTop": "bringToFront",
    "mActionMoveItemsToBottom": "sendToBack",
    "mActionRaiseItems": "raiseItems",
    "mActionLowerItems": "lowerItems",
    "mActionAlignLeft": "alignLeft",
    "mActionAlignHCenter": "alignHCenter",
    "mActionAlignRight": "alignRight",
    "mActionAlignTop": "alignTop",
    "mActionAlignVCenter": "alignVCenter",
    "mActionAlignBottom": "alignBottom",
    "mActionDistributeLeft": "distributeLeft",
    "mActionDistributeHCenter": "distributeHCenter",
    "mActionDistributeRight": "distributeRight",
    "mActionDistributeTop": "distributeTop",
    "mActionDistributeVCenter": "distributeVCenter",
    "mActionDistributeBottom": "distributeBottom",
    "mActionDistributeHSpace": "distributeHSpace",
    "mActionDistributeVSpace": "distributeVSpace",
    "mActionResizeNarrowest": "resizeNarrowest",
    "mActionResizeWidest": "resizeWidest",
    "mActionResizeToSquare": "resizeSquare",
    "mActionResizeShortest": "resizeShortest",
    "mActionResizeTallest": "resizeTallest",
    "mActionAtlasSettings": "atlasSettings",
    "mActionAtlasPreview": "atlas",
    "mActionAtlasPrev": "atlasPrev",
    "mActionAtlasNext": "atlasNext",
    "mActionAtlasFirst": "atlasFirst",
    "mActionAtlasLast": "atlasLast",
    "mActionPrintAtlas": "print",
    "AtlasExport": "export",
    "mActionExportAtlasAsImage": "mActionSaveMapAsImage",
    "mActionExportAtlasAsSVG": "exportSvg",
    "mActionExportAtlasAsPDF": "mActionSaveMapAsPdf",
    "mActionReportSettings": "reportOrganizer",
    "mActionPrintReport": "print",
    "mActionExportReportAsPDF": "mActionSaveMapAsPdf",
    "mActionExportReportAsImage": "mActionSaveMapAsImage",
    "mActionExportReportAsSVG": "exportSvg",
    "mActionPageProperties": "layoutPageProperties",
    "mActionLayoutProperties": "properties",
    "mActionPageSetup": "printSetup",
    "mActionPrint": "print",
    "mActionExportAsPDF": "mActionSaveMapAsPdf",
    "mActionExportAsImage": "mActionSaveMapAsImage",
    "mActionExportAsSVG": "exportSvg",
    "mActionSaveAsTemplate": "saveAs",
    "menuPreview": "preview",
    "mActionShowRulers": "layoutRulers",
    "mActionShowGrid": "vectorGrid",
    "mActionShowGuides": "layoutGuides",
    "mActionShowBoxes": "extents",
    "mActionShowPage": "file",
    "mActionSnapGrid": "layoutSnapGrid",
    "mActionSnapGuides": "layoutSnapGuides",
    "mActionSmartGuides": "layoutSmartGuides",
    "mActionManageGuides": "layoutManageGuides",
    "mActionClearGuides": "clear",
    "mPanelsMenu": "panels",
    "ItemDock": "itemProperties",
    "LayoutDock": "layoutPageProperties",
    "ItemsDock": "ui-layers",
    "GuideDock": "layoutGuides",
    "UndoDock": "mProcessingHistoryAction",
    "mActionToggleFullScreen": "mActionToggleFullScreen",
    "mActionHidePanels": "mActionTogglePanelsVisibility",
    "mToolbarMenu": "toolbars",
    "mActionOptions": "mActionOptions",
    "mActionKeyboardShortcuts": "mActionConfigureShortcuts",
}

# Add-item tools. QGIS creates them in itemTypeAdded() with no objectName and
# data() = the registry's metadata id (an index that depends on registration
# order). Match a designer QAction whose data() is an int id with
# metadata = QgsGui.layoutItemGuiRegistry().itemMetadata(id):
#   metadata.type() == QgsLayoutItemRegistry.ItemType.<type>
#   and metadata.groupId() == group
#   and the theme-icon name of metadata.creationIcon() == icon
# (icon names read like iconswap.qgis_names). If the icon cannot be read,
# fall back to the n-th (type, group) match in registry order ("nth").
DESIGNER_ITEM_TOOLS = {
    "map": {"type": "LayoutMap", "group": "", "icon": "mActionAddMap.svg", "nth": 0},
    "3dmap": {"type": "Layout3DMap", "group": "", "icon": "mActionAdd3DMap.svg", "nth": 0},
    "picture": {"type": "LayoutPicture", "group": "", "icon": "mActionAddImage.svg", "nth": 0},
    "label": {"type": "LayoutLabel", "group": "", "icon": "mActionLabel.svg", "nth": 0},
    "legend": {"type": "LayoutLegend", "group": "", "icon": "mActionAddLegend.svg", "nth": 0},
    "scalebar": {"type": "LayoutScaleBar", "group": "", "icon": "mActionScaleBar.svg", "nth": 0},
    "northarrow": {"type": "LayoutPicture", "group": "", "icon": "north_arrow.svg", "nth": 1},
    "rectangle": {"type": "LayoutShape", "group": "shapes", "icon": "mActionAddBasicRectangle.svg", "nth": 0},
    "ellipse": {"type": "LayoutShape", "group": "shapes", "icon": "mActionAddBasicCircle.svg", "nth": 1},
    "triangle": {"type": "LayoutShape", "group": "shapes", "icon": "mActionAddBasicTriangle.svg", "nth": 2},
    "marker": {"type": "LayoutMarker", "group": "", "icon": "mActionAddMarker.svg", "nth": 0},
    "arrow": {"type": "LayoutPolyline", "group": "", "icon": "mActionAddArrow.svg", "nth": 0},
    "polygon": {"type": "LayoutPolygon", "group": "nodes", "icon": "mActionAddPolygon.svg", "nth": 0},
    "polyline": {"type": "LayoutPolyline", "group": "nodes", "icon": "mActionAddPolyline.svg", "nth": 0},
    "html": {"type": "LayoutHtml", "group": "", "icon": "mActionAddHtml.svg", "nth": 0},
    "table": {"type": "LayoutAttributeTable", "group": "", "icon": "mActionAddTable.svg", "nth": 0},
    "fixedtable": {"type": "LayoutManualTable", "group": "", "icon": "mActionAddManualTable.svg", "nth": 0},
    "profile": {"type": "LayoutElevationProfile", "group": "", "icon": "mActionElevationProfile.svg", "nth": 0},
    "chart": {"type": "LayoutChart", "group": "", "icon": "mActionAddChart.svg", "nth": 0},
}

# Objects QGIS creates without an objectName, and how to find them each time.
# All are re-resolved when the designer's mLayoutToolbar reports ActionAdded /
# ActionRemoved (undo/redo are deleted and re-created by setCurrentLayout()).
DESIGNER_DYNAMIC = {
    "@undo": "the action in iface.editMenu() (menuEdit) with no objectName whose shortcuts() equal QKeySequence.keyBindings(StandardKey.Undo); absent while a report has no section selected",
    "@redo": "same, StandardKey.Redo",
    "@cut": "same, StandardKey.Cut",
    "@copy": "same, StandardKey.Copy",
    "@paste": "same, StandardKey.Paste",
    "@dynamicText": "the QMenu child of mItemMenu's menuActions placed right after the add-item action of type LayoutLabel (QGIS inserts it there); it is empty until aboutToShow",
    "@atlasPage": "the only QComboBox child of mAtlasToolbar (QGIS inserts it before mActionAtlasNext)",
    "group:<id>": "the QToolButton (via mToolsToolbar.widgetForAction) whose actions() are all add-item actions of registry group <id>",
}

# QGIS's six designer toolbars. The ribbon hides each one that it fully covers
# and that is visible when Cartouche applies (see the report for conditions).
DESIGNER_REPLACED_TOOLBARS = [
    "mLayoutToolbar",
    "mToolsToolbar",
    "mNavigationToolbar",
    "mActionsToolbar",
    "mAtlasToolbar",  # only if the @atlasPage stand-in was built
    "mReportToolbar",
]

# Where anything a plugin adds to a hidden designer toolbar is mirrored.
DESIGNER_MIRROR_TARGETS = {
    "mLayoutToolbar": "output",
    "mToolsToolbar": "insert",
    "mNavigationToolbar": "home",
    "mActionsToolbar": "arrange",
    "mAtlasToolbar": "atlas",
    "mReportToolbar": "report",
}

# Menus QGIS fills only when they open: their buttons must never look disabled.
DESIGNER_LAZY_MENUS = {"mLayoutsMenu", "@dynamicText"}

# Drawings to use while a key above has no SVG yet (icons drawn for the designer
# ribbon are added over time; the button never goes blank).
DESIGNER_ICON_FALLBACKS = {
    "pasteInPlace": "mActionPasteFeatures",
    "dynamicText": "expression",
    "reportOrganizer": "atlasSettings",
    "layoutPageProperties": "general",
    "printSetup": "print",
    "layoutRulers": "mActionMeasure",
    "layoutGuides": "cadConstruction",
    "layoutSnapGrid": "snapIntersection",
    "layoutSnapGuides": "snapSegment",
    "layoutSmartGuides": "snapAdvanced",
    "layoutManageGuides": "cadParallel",
    "itemProperties": "properties",
}

