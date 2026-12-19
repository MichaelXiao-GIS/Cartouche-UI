"""Declarative layout of the Cartouche ribbon.

The ribbon never re-implements a QGIS feature: every button points at an
existing QGIS object, found at runtime by objectName. Anything that cannot be
found (a different QGIS version, a build without PostGIS, a customised UI) is
skipped silently, so the ribbon degrades instead of breaking.

Item kinds
----------
("action", objectName [, size])          an existing QAction (mActionPan ...)
("dock", objectName [, size])            toggleViewAction() of a QDockWidget
("menu", ref, label, icon [, size])      a drop-down that opens an existing QMenu.
                                         ref is a QMenu objectName or "iface:<accessor>"
                                         (e.g. "iface:vectorMenu").
("tools", [objectNames], label, icon [, size])
                                         split button: runs the last-used action,
                                         arrow lists all of them (like select tools)
("mirror", toolbarObjectName)            live copy of a toolbar's actions (plugins)

size is "large" (32 px icon, label below) or "small" (16 px icon, label right,
stacked three high). Default: "small".

Icons: the ribbon shows Cartouche's own monochrome icon for an item when
icons/<key>.svg exists (key = objectName, or the explicit icon for menus/tools),
otherwise the action's own QGIS icon.
"""

PROJECT_MENU = "mProjectMenu"  # opened by the "Project" pill at the left of the tab row

QUICK_ACCESS = ["mActionNewProject", "mActionOpenProject", "mActionSaveProject", "mActionUndo", "mActionRedo"]

TABS = [
    {
        "id": "home",
        "title": "Home",
        "groups": [
            {
                "title": "Navigate",
                "items": [
                    ("action", "mActionPan", "large"),
                    ("action", "mActionZoomIn"),
                    ("action", "mActionZoomOut"),
                    ("action", "mActionZoomFullExtent"),
                    ("action", "mActionZoomToLayers"),
                    ("action", "mActionZoomToSelected"),
                    ("action", "mActionPanToSelected"),
                    ("action", "mActionZoomLast"),
                    ("action", "mActionZoomNext"),
                    ("action", "mActionZoomActualSize"),
                ],
            },
            {
                "title": "Layer",
                "items": [
                    ("action", "mActionDataSourceManager", "large"),
                    ("menu", "mAddLayerMenu", "Add Layer", "addLayer", "large"),
                    ("menu", "mNewLayerMenu", "New Layer", "newLayer", "large"),
                ],
            },
            {
                "title": "Selection",
                "items": [
                    # QGIS's own select-tool button: starts from QGIS's saved choice
                    ("toolbutton", "ActionSelect", "large", "Select"),
                    ("action", "mActionSelectByExpression"),
                    ("action", "mActionSelectByForm"),
                    ("action", "mActionSelectAll"),
                    ("action", "mActionInvertSelection"),
                    ("action", "mActionDeselectAll"),
                    # Processing's "Select by Location / within Distance" button
                    ("toolbutton", "selectByToolButton", "small", "By Location"),
                ],
            },
            {
                "title": "Inspect",
                "items": [
                    ("action", "mActionIdentify", "large"),
                    ("toolbutton", "ActionMeasure", "large", "Measure"),
                    ("toolbutton", "ActionOpenTable", "large", "Attribute Table"),
                    ("action", "mActionStatisticalSummary"),
                    ("action", "mActionMapTips"),
                    ("toolbutton", "ActionFeatureAction", "small", "Feature Actions"),
                ],
            },
            {
                "title": "Bookmarks",
                "items": [
                    ("action", "mActionNewBookmark", "large"),
                    ("action", "mActionShowBookmarks"),
                    ("action", "mActionShowBookmarkManager"),
                ],
            },
        ],
    },
    {
        "id": "data",
        "title": "Data",
        "groups": [
            {
                "title": "Add",
                "items": [
                    ("action", "mActionDataSourceManager", "large"),
                    ("action", "mActionAddOgrLayer"),
                    ("action", "mActionAddRasterLayer"),
                    ("action", "mActionAddDelimitedText"),
                    ("action", "mActionAddMeshLayer"),
                    ("action", "mActionAddPointCloudLayer"),
                    ("action", "mActionAddVirtualLayer"),
                ],
            },
            {
                "title": "Databases",
                "items": [
                    ("action", "mActionAddPgLayer"),
                    ("action", "mActionAddSpatiaLiteLayer"),
                    ("action", "mActionAddMssqlLayer"),
                    ("action", "mActionAddOracleLayer"),
                    ("action", "mActionAddHanaLayer"),
                    ("menu", "iface:databaseMenu", "Database", "database", "large"),
                ],
            },
            {
                "title": "Web",
                "items": [
                    ("action", "mActionAddWmsLayer"),
                    ("action", "mActionAddXyzLayer"),
                    ("action", "mActionAddWfsLayer"),
                    ("action", "mActionAddWcsLayer"),
                    ("action", "mActionAddVectorTileLayer"),
                    ("action", "mActionAddAfsLayer"),
                    ("action", "mActionAddStacLayer"),
                    ("menu", "iface:webMenu", "Web", "web", "large"),
                ],
            },
            {
                "title": "Create",
                "items": [
                    ("action", "mActionNewGeoPackageLayer", "large"),
                    ("action", "mActionNewVectorLayer"),
                    ("action", "mActionNewMemoryLayer"),
                    ("action", "mActionNewVirtualLayer"),
                    ("action", "mActionNewSpatiaLiteLayer"),
                    ("action", "mActionNewMeshLayer"),
                ],
            },
            {
                "title": "Layer",
                "items": [
                    ("action", "mActionLayerProperties", "large"),
                    ("action", "mActionLayerSubsetString"),
                    ("action", "mActionDuplicateLayer"),
                    ("action", "mActionRemoveLayer"),
                    ("action", "mActionLayerSaveAs"),
                    ("action", "mActionSetLayerCRS"),
                    ("action", "mActionSetProjectCRSFromLayer"),
                ],
            },
        ],
    },
    {
        "id": "edit",
        "title": "Edit",
        "groups": [
            {
                "title": "Editing",
                "items": [
                    ("action", "mActionToggleEditing", "large"),
                    ("action", "mActionSaveLayerEdits", "large"),
                    ("menu", "mActionAllEdits", "Current Edits", "mActionAllEdits", "large"),
                ],
            },
            {
                "title": "Create",
                "items": [
                    ("action", "mActionAddFeature", "large"),
                    ("toolbutton", "ActionVertexTool", "large", "Vertex Tool", True),
                    ("toolbutton", "mDigitizeModeToolButton", "small", None, True),
                    ("action", "mActionSnappingOptions"),
                ],
            },
            {
                "title": "Modify",
                "items": [
                    ("action", "mActionMoveFeature"),
                    ("action", "mActionRotateFeature"),
                    ("action", "mActionScaleFeature"),
                    ("action", "mActionSimplifyFeature"),
                    ("action", "mActionReshapeFeatures"),
                    ("action", "mActionOffsetCurve"),
                    ("action", "mActionSplitFeatures"),
                    ("action", "mActionMergeFeatures"),
                    ("action", "mActionDeleteSelected"),
                ],
            },
            {
                "title": "Parts",
                "items": [
                    ("action", "mActionAddRing"),
                    ("action", "mActionAddPart"),
                    ("action", "mActionFillRing"),
                    ("action", "mActionDeleteRing"),
                    ("action", "mActionDeletePart"),
                    ("action", "mActionReverseLine"),
                    ("action", "mActionTrimExtendFeature"),
                    ("action", "mActionChamferFillet"),
                    ("action", "mActionSplitParts"),
                ],
            },
            {
                "title": "Clipboard",
                "items": [
                    ("action", "mActionCutFeatures"),
                    ("action", "mActionCopyFeatures"),
                    ("action", "mActionPasteFeatures"),
                ],
            },
            {
                "title": "Attributes",
                "items": [
                    ("action", "mActionOpenFieldCalc", "large"),
                    ("action", "mActionMultiEditAttributes"),
                    ("action", "mActionMergeFeatureAttributes"),
                    ("dock", "VertexEditor"),
                ],
            },
        ],
    },
    {
        "id": "analysis",
        "title": "Analysis",
        "groups": [
            {
                "title": "Geoprocessing",
                "items": [
                    ("action", "mActionShowProcessingToolbox", "large"),
                    ("action", "mActionModelDesigner", "large"),
                    ("action", "mProcessingHistoryAction"),
                    ("dock", "ResultsViewer"),
                    ("action", "mActionEditFeaturesInPlace"),
                ],
            },
            {
                "title": "Tools",
                "items": [
                    ("menu", "iface:vectorMenu", "Vector", "vector", "large"),
                    ("menu", "iface:rasterMenu", "Raster", "raster", "large"),
                    ("menu", "mMeshMenu", "Mesh", "mesh", "large"),
                ],
            },
            {
                "title": "Calculate",
                "items": [
                    ("action", "mActionOpenFieldCalc", "large"),
                    ("action", "mActionShowRasterCalculator"),
                    ("action", "mActionShowMeshCalculator"),
                    ("action", "mActionStatisticalSummary"),
                ],
            },
        ],
    },
    {
        "id": "style",
        "title": "Style",
        "groups": [
            {
                "title": "Symbology",
                "items": [
                    ("dock", "LayerStyling", "large"),
                    ("action", "mActionStyleManager", "large"),
                    ("action", "mActionCopyStyle"),
                    ("action", "mActionPasteStyle"),
                ],
            },
            {
                "title": "Labels",
                "items": [
                    ("action", "mActionLabeling", "large"),
                    ("action", "mActionDiagramProperties"),
                    ("action", "mActionShowPinnedLabels"),
                    ("action", "mActionShowUnplacedLabels"),
                    ("action", "mActionPinLabels"),
                    ("action", "mActionShowHideLabels"),
                    ("action", "mActionMoveLabel"),
                    ("action", "mActionRotateLabel"),
                    ("action", "mActionChangeLabelProperties"),
                ],
            },
            {
                "title": "Raster",
                "items": [
                    ("action", "mActionLocalHistogramStretch"),
                    ("action", "mActionFullHistogramStretch"),
                    ("action", "mActionLocalCumulativeCutStretch"),
                    ("action", "mActionIncreaseBrightness"),
                    ("action", "mActionDecreaseBrightness"),
                    ("action", "mActionIncreaseContrast"),
                    ("action", "mActionDecreaseContrast"),
                    ("action", "mActionIncreaseGamma"),
                    ("action", "mActionDecreaseGamma"),
                ],
            },
        ],
    },
    {
        "id": "view",
        "title": "View",
        "groups": [
            {
                "title": "Map Views",
                "items": [
                    ("action", "mActionNewMapCanvas", "large"),
                    ("menu", "m3DMapViewsMenu", "3D Views", "mActionNew3DMapCanvas", "large"),
                    ("action", "mActionDraw"),
                    ("action", "mActionTemporalController"),
                    ("action", "mActionElevationController"),
                ],
            },
            {
                "title": "Display",
                "items": [
                    ("menu", "mMenuDecorations", "Decorations", "decorations", "large"),
                    ("menu", "mMenuPreviewMode", "Preview", "preview", "large"),
                    ("menu", "mMenuLayerVisibility", "Visibility", "visibility", "large"),
                ],
            },
            {
                "title": "Panels",
                "items": [
                    ("dock", "Layers"),
                    ("dock", "Browser"),
                    ("dock", "LayerOrder"),
                    ("dock", "Overview"),
                    ("dock", "MessageLog"),
                    ("dock", "AdvancedDigitizingTools"),
                    ("menu", "mPanelMenu", "All Panels", "panels", "large"),
                ],
            },
            {
                "title": "Window",
                "items": [
                    ("action", "mActionToggleFullScreen", "large"),
                    ("action", "mActionToggleMapOnly"),
                    ("action", "mActionTogglePanelsVisibility"),
                    ("menu", "mToolbarMenu", "Toolbars", "toolbars"),
                ],
            },
        ],
    },
    {
        "id": "layout",
        "title": "Layout",
        "groups": [
            {
                "title": "Layouts",
                "items": [
                    ("action", "mActionNewPrintLayout", "large"),
                    ("action", "mActionNewReport", "large"),
                    ("action", "mActionShowLayoutManager", "large"),
                    ("menu", "mLayoutsMenu", "Open Layout", "layouts", "large"),
                ],
            },
            {
                "title": "Export",
                "items": [
                    ("action", "mActionSaveMapAsImage", "large"),
                    ("action", "mActionSaveMapAsPdf", "large"),
                    ("action", "mActionDxfExport"),
                    ("action", "mActionDwgImport"),
                ],
            },
        ],
    },
    {
        "id": "plugins",
        "title": "Plugins",
        "groups": [
            {
                "title": "Manage",
                "items": [
                    ("action", "mActionManagePlugins", "large"),
                    ("action", "mActionShowPythonDialog", "large"),
                    ("menu", "iface:pluginMenu", "Plugins", "plugins", "large"),
                ],
            },
            {"title": "Installed", "items": [("mirror", "mPluginToolBar")]},
        ],
    },
    {
        "id": "settings",
        "title": "Settings",
        "groups": [
            {
                "title": "Application",
                "items": [
                    ("action", "mActionOptions", "large"),
                    ("action", "mActionConfigureShortcuts"),
                    ("action", "mActionCustomization"),
                    ("action", "mActionStyleManager"),
                    ("action", "mActionCustomProjection"),
                ],
            },
            {
                "title": "Project",
                "items": [
                    ("action", "mActionProjectProperties", "large"),
                    ("action", "mActionSnappingOptions"),
                ],
            },
        ],
    },
    {
        "id": "help",
        "title": "Help",
        "groups": [
            {
                "title": "Help",
                "items": [
                    ("action", "mActionHelpContents", "large"),
                    ("action", "mActionHelpAPI"),
                    ("action", "mActionHelpPyQgisAPI"),
                    ("action", "mActionReportaBug"),
                    ("action", "mActionNeedSupport"),
                    ("action", "mActionAbout"),
                ],
            },
        ],
    },
]

# Short ribbon labels. The QGIS action keeps its own text everywhere else
# (menus, tooltips, the Locator); this only changes the caption under a button.
LABELS = {
    "mActionPan": "Pan",
    "mActionZoomIn": "Zoom In",
    "mActionZoomOut": "Zoom Out",
    "mActionZoomFullExtent": "Full Extent",
    "mActionZoomToLayers": "Zoom to Layer",
    "mActionZoomToSelected": "Zoom to Selection",
    "mActionPanToSelected": "Pan to Selection",
    "mActionZoomLast": "Previous Extent",
    "mActionZoomNext": "Next Extent",
    "mActionZoomActualSize": "Native Resolution",
    "mActionDataSourceManager": "Data Sources",
    "mActionSelectByExpression": "By Expression",
    "mActionSelectByForm": "By Value",
    "mActionSelectAll": "Select All",
    "mActionInvertSelection": "Invert",
    "mActionDeselectAll": "Clear Selection",
    "mActionIdentify": "Identify",
    "mActionOpenTable": "Attribute Table",
    "mActionStatisticalSummary": "Statistics",
    "mActionMapTips": "Map Tips",
    "mActionShowBookmarks": "Bookmarks",
    "mActionNewBookmark": "New Bookmark",
    "mActionShowBookmarkManager": "Bookmark Manager",
    "mActionAddOgrLayer": "Vector",
    "mActionAddRasterLayer": "Raster",
    "mActionAddDelimitedText": "Delimited Text",
    "mActionAddMeshLayer": "Mesh",
    "mActionAddPointCloudLayer": "Point Cloud",
    "mActionAddVirtualLayer": "Virtual Layer",
    "mActionAddPgLayer": "PostgreSQL",
    "mActionAddSpatiaLiteLayer": "SpatiaLite",
    "mActionAddMssqlLayer": "SQL Server",
    "mActionAddOracleLayer": "Oracle",
    "mActionAddHanaLayer": "SAP HANA",
    "mActionAddWmsLayer": "WMS / WMTS",
    "mActionAddXyzLayer": "XYZ Tiles",
    "mActionAddWfsLayer": "WFS / OGC API",
    "mActionAddWcsLayer": "WCS",
    "mActionAddVectorTileLayer": "Vector Tiles",
    "mActionAddAfsLayer": "ArcGIS REST",
    "mActionAddStacLayer": "STAC",
    "mActionNewGeoPackageLayer": "GeoPackage Layer",
    "mActionNewVectorLayer": "Shapefile Layer",
    "mActionNewMemoryLayer": "Temporary Layer",
    "mActionNewVirtualLayer": "Virtual Layer",
    "mActionNewSpatiaLiteLayer": "SpatiaLite Layer",
    "mActionNewMeshLayer": "Mesh Layer",
    "mActionLayerProperties": "Properties",
    "mActionLayerSubsetString": "Filter",
    "mActionDuplicateLayer": "Duplicate",
    "mActionRemoveLayer": "Remove",
    "mActionLayerSaveAs": "Export…",
    "mActionSetLayerCRS": "Set Layer CRS",
    "mActionSetProjectCRSFromLayer": "Project CRS from Layer",
    "mActionToggleEditing": "Toggle Editing",
    "mActionSaveLayerEdits": "Save Edits",
    "mActionAddFeature": "Add Feature",
    "mActionVertexTool": "Vertex Tool",
    "mActionDigitizeWithCurve": "Curve",
    "mActionSnappingOptions": "Snapping",
    "mActionMoveFeature": "Move",
    "mActionRotateFeature": "Rotate",
    "mActionScaleFeature": "Scale",
    "mActionSimplifyFeature": "Simplify",
    "mActionReshapeFeatures": "Reshape",
    "mActionOffsetCurve": "Offset Curve",
    "mActionSplitFeatures": "Split",
    "mActionMergeFeatures": "Merge",
    "mActionDeleteSelected": "Delete",
    "mActionAddRing": "Add Ring",
    "mActionAddPart": "Add Part",
    "mActionFillRing": "Fill Ring",
    "mActionDeleteRing": "Delete Ring",
    "mActionDeletePart": "Delete Part",
    "mActionReverseLine": "Reverse Line",
    "mActionTrimExtendFeature": "Trim / Extend",
    "mActionChamferFillet": "Chamfer / Fillet",
    "mActionSplitParts": "Split Parts",
    "mActionCutFeatures": "Cut",
    "mActionCopyFeatures": "Copy",
    "mActionPasteFeatures": "Paste",
    "mActionOpenFieldCalc": "Field Calculator",
    "mActionMultiEditAttributes": "Multi-Edit",
    "mActionMergeFeatureAttributes": "Merge Attributes",
    "VertexEditor": "Vertex Editor",
    "mActionShowProcessingToolbox": "Toolbox",
    "mActionModelDesigner": "Model Designer",
    "mProcessingHistoryAction": "History",
    "ResultsViewer": "Results",
    "mActionEditFeaturesInPlace": "Edit in Place",
    "mActionShowRasterCalculator": "Raster Calculator",
    "mActionShowMeshCalculator": "Mesh Calculator",
    "LayerStyling": "Layer Styling",
    "mActionStyleManager": "Style Manager",
    "mActionCopyStyle": "Copy Style",
    "mActionPasteStyle": "Paste Style",
    "mActionLabeling": "Labeling",
    "mActionDiagramProperties": "Diagrams",
    "mActionShowPinnedLabels": "Highlight Pinned",
    "mActionShowUnplacedLabels": "Unplaced Labels",
    "mActionPinLabels": "Pin / Unpin",
    "mActionShowHideLabels": "Show / Hide",
    "mActionMoveLabel": "Move Label",
    "mActionRotateLabel": "Rotate Label",
    "mActionChangeLabelProperties": "Label Properties",
    "mActionLocalHistogramStretch": "Local Stretch",
    "mActionFullHistogramStretch": "Full Stretch",
    "mActionLocalCumulativeCutStretch": "Cumulative Cut",
    "mActionIncreaseBrightness": "Brighter",
    "mActionDecreaseBrightness": "Darker",
    "mActionIncreaseContrast": "More Contrast",
    "mActionDecreaseContrast": "Less Contrast",
    "mActionIncreaseGamma": "Gamma +",
    "mActionDecreaseGamma": "Gamma −",
    "mActionNewMapCanvas": "New Map View",
    "mActionDraw": "Refresh",
    "mActionTemporalController": "Time",
    "mActionElevationController": "Elevation",
    "Layers": "Layers",
    "Browser": "Browser",
    "LayerOrder": "Layer Order",
    "Overview": "Overview",
    "MessageLog": "Log",
    "AdvancedDigitizingTools": "Adv. Digitizing",
    "mActionToggleFullScreen": "Full Screen",
    "mActionToggleMapOnly": "Map Only",
    "mActionTogglePanelsVisibility": "Hide Panels",
    "mActionNewPrintLayout": "New Layout",
    "mActionNewReport": "New Report",
    "mActionShowLayoutManager": "Layout Manager",
    "mActionSaveMapAsImage": "Export Image",
    "mActionSaveMapAsPdf": "Export PDF",
    "mActionDxfExport": "Export DXF",
    "mActionDwgImport": "Import DWG",
    "mActionManagePlugins": "Manage Plugins",
    "mActionShowPythonDialog": "Python Console",
    "mActionOptions": "Options",
    "mActionConfigureShortcuts": "Shortcuts",
    "mActionCustomization": "Customization",
    "mActionCustomProjection": "Custom CRS",
    "mActionProjectProperties": "Project Properties",
    "mActionHelpContents": "Help",
    "mActionHelpAPI": "C++ API",
    "mActionHelpPyQgisAPI": "PyQGIS API",
    "mActionReportaBug": "Report a Bug",
    "mActionNeedSupport": "Get Support",
    "mActionAbout": "About QGIS",
}

# Built-in toolbars whose every action is reachable from the ribbon. Only these
# are hidden while the ribbon is on; any other toolbar (plugins, snapping,
# GPS, ...) keeps its current visibility.
REPLACED_TOOLBARS = [
    "mFileToolBar",
    "mLayerToolBar",
    "mDataSourceManagerToolBar",
    "mDigitizeToolBar",
    "mAdvancedDigitizeToolBar",
    "mMapNavToolBar",
    "mAttributesToolBar",
    "mSelectionToolBar",
    "mLabelToolBar",
    "mRasterToolBar",
    "mHelpToolBar",
    "mPluginToolBar",
]

# QGIS menus that are empty until they open (QGIS fills them on aboutToShow):
# their ribbon buttons must never look disabled.
LAZY_MENUS = {
    "mLayoutsMenu",
    "m3DMapViewsMenu",
    "mMenuElevationProfiles",
    "mProjectFromStorageMenu",
    "mProjectToStorageMenu",
    "mFeatureActionMenu",
    "mPanelMenu",
    "mToolbarMenu",
}
