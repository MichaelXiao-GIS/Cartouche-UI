"""Cartouche UI settings dialog (a plain native dialog on purpose)."""

from qgis.PyQt.QtWidgets import QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QVBoxLayout

from . import os_support, settings


class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Cartouche UI Settings")
        self.setMinimumWidth(440)
        lay = QVBoxLayout(self)
        intro = QLabel(
            "Cartouche changes how QGIS looks, not what it does: every ribbon button runs QGIS's own command. "
            f"Turning Cartouche off restores the standard QGIS window. Hold {os_support.safe_mode_key()} while QGIS starts to skip Cartouche once."
        )
        intro.setWordWrap(True)
        lay.addWidget(intro)

        form = QFormLayout()
        self.enabled = QCheckBox("Use Cartouche UI")
        self.enabled.setChecked(settings.get("enabled"))
        form.addRow(self.enabled)

        self.appearance = QComboBox()
        for label, value in ((f"Follow {os_support.name()}", "auto"), ("Light", "light"), ("Dark", "dark")):
            self.appearance.addItem(label, value)
        self.appearance.setCurrentIndex(max(0, self.appearance.findData(settings.get("appearance"))))
        form.addRow("Appearance:", self.appearance)

        self.titlebar = QCheckBox("Blend the title bar into the ribbon (macOS unified title bar)")
        self.titlebar.setChecked(settings.get("seamless_titlebar"))
        if os_support.is_mac():  # Windows keeps its own title bar, coloured like the ribbon
            form.addRow(self.titlebar)
        else:
            self.titlebar.hide()
        self.search = QCheckBox("Show the QGIS Locator search in the ribbon's tab row" if os_support.is_windows()
                                else "Show the QGIS Locator search in the title row")
        self.search.setChecked(settings.get("search_in_titlebar"))
        form.addRow(self.search)
        self.absorb = QCheckBox("Move plugin toolbars into the ribbon's Plugins tab")
        self.absorb.setChecked(settings.get("absorb_plugin_toolbars"))
        form.addRow(self.absorb)
        self.icons = QCheckBox("Use Cartouche's icons in menus, panels and dialogs")
        self.icons.setChecked(settings.get("modern_icons"))
        form.addRow(self.icons)
        self.windows = QCheckBox("Restyle dialogs and other QGIS windows")
        self.windows.setChecked(settings.get("style_windows"))
        form.addRow(self.windows)
        self.fit = QCheckBox("Fit Layer Styling and other panels to a narrow dock")
        self.fit.setChecked(settings.get("fit_docks"))
        self.fit.setEnabled(self.windows.isChecked())
        self.windows.toggled.connect(self.fit.setEnabled)
        form.addRow(self.fit)
        self.designer = QCheckBox("Show a ribbon in the Print Layout and report designer")
        self.designer.setChecked(settings.get("designer_ribbon"))
        form.addRow(self.designer)
        lay.addLayout(form)

        note = QLabel("“Light” and “Dark” also switch the appearance of QGIS dialogs for as long as Cartouche is on. "
                      "Item views and menus keep QGIS's own data colours and symbols.")
        note.setWordWrap(True)
        note.setEnabled(False)
        lay.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    def accept(self):
        settings.set("enabled", self.enabled.isChecked())
        settings.set("appearance", self.appearance.currentData())
        settings.set("seamless_titlebar", self.titlebar.isChecked())
        settings.set("search_in_titlebar", self.search.isChecked())
        settings.set("absorb_plugin_toolbars", self.absorb.isChecked())
        settings.set("modern_icons", self.icons.isChecked())
        settings.set("style_windows", self.windows.isChecked())
        settings.set("fit_docks", self.fit.isChecked())
        settings.set("designer_ribbon", self.designer.isChecked())
        super().accept()
