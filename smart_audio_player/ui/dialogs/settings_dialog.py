# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDialog, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QMessageBox, QScrollArea, QSlider, QVBoxLayout,
    QWidget
)

from ...backends import BACKEND_AVAILABLE, BACKEND_NAME, backend_error
from ...core.storage import (
    EQUALIZER_BANDS, EQUALIZER_PRESETS, SPEED_MAX, SPEED_MIN, Settings,
    export_settings, import_settings
)
from ...paths import cache_dir, config_dir
from ..widgets.buttons import make_button
from .file_dialogs import ask_open_file, ask_save_file

SPEED_STEPS = [0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0]


class SettingsDialog(QDialog):
    settings_applied = pyqtSignal(object)

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.settings = settings

        self.setWindowTitle("Settings")
        self.resize(720, 620)
        self.setMinimumSize(620, 520)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(18, 16, 18, 16)
        body_layout.setSpacing(16)

        body_layout.addWidget(self._build_audio())
        body_layout.addWidget(self._build_window())
        body_layout.addWidget(self._build_environment())
        body_layout.addStretch()

        scroll.setWidget(body)
        card_layout.addWidget(scroll)
        layout.addWidget(card, 1)

        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.setSpacing(8)

        self.export_button = make_button("Export", "ghost",
                                         tooltip="Write the settings to a JSON file")
        self.export_button.clicked.connect(self._export)
        buttons.addWidget(self.export_button)

        self.import_button = make_button("Import", "ghost",
                                         tooltip="Read the settings from a JSON file")
        self.import_button.clicked.connect(self._import)
        buttons.addWidget(self.import_button)

        buttons.addStretch()

        cancel_button = make_button("Cancel", "ghost", min_width=100)
        cancel_button.clicked.connect(self.reject)
        buttons.addWidget(cancel_button)

        save_button = make_button("Save", "primary", min_width=110)
        save_button.clicked.connect(self._save)
        buttons.addWidget(save_button)

        layout.addLayout(buttons)

    def _section(self, caption: str) -> tuple:
        frame = QFrame()
        frame.setObjectName("card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)

        label = QLabel(caption)
        label.setObjectName("panelTitle")
        layout.addWidget(label)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)
        return frame, grid

    def _build_playback(self) -> QWidget:
        frame, grid = self._section("PLAYBACK")

        repeat_label = QLabel("Repeat mode")
        repeat_label.setObjectName("fieldLabel")
        grid.addWidget(repeat_label, 0, 0)
        self.repeat_combo = QComboBox()
        self.repeat_combo.addItems(["off", "all", "one"])
        self.repeat_combo.setCurrentText(self.settings.repeat_mode)
        grid.addWidget(self.repeat_combo, 0, 1)

        speed_label = QLabel("Playback speed")
        speed_label.setObjectName("fieldLabel")
        grid.addWidget(speed_label, 1, 0)
        self.speed_combo = QComboBox()
        self.speed_combo.addItems([f"{value:.2f}x" for value in SPEED_STEPS])
        closest = min(SPEED_STEPS, key=lambda item: abs(item - self.settings.speed))
        self.speed_combo.setCurrentText(f"{closest:.2f}x")
        grid.addWidget(self.speed_combo, 1, 1)

        shuffle_label = QLabel("Shuffle")
        shuffle_label.setObjectName("fieldLabel")
        grid.addWidget(shuffle_label, 2, 0)
        self.shuffle_check = QCheckBox("Play the playlist in random order")
        self.shuffle_check.setChecked(self.settings.shuffle)
        grid.addWidget(self.shuffle_check, 2, 1)
        return frame

    def _build_audio(self) -> QWidget:
        frame, grid = self._section("AUDIO")

        volume_label = QLabel("Default volume")
        volume_label.setObjectName("fieldLabel")
        grid.addWidget(volume_label, 0, 0)

        volume_row = QWidget()
        volume_layout = QHBoxLayout(volume_row)
        volume_layout.setContentsMargins(0, 0, 0, 0)
        volume_layout.setSpacing(8)
        self.volume_slider = QSlider(Qt.Horizontal)
        self.volume_slider.setObjectName("volumeSlider")
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(self.settings.volume)
        self.volume_value = QLabel(f"{self.settings.volume}%")
        self.volume_value.setObjectName("timeLabel")
        self.volume_value.setFixedWidth(40)
        self.volume_slider.valueChanged.connect(
            lambda value: self.volume_value.setText(f"{value}%"))
        volume_layout.addWidget(self.volume_slider, 1)
        volume_layout.addWidget(self.volume_value)
        grid.addWidget(volume_row, 0, 1)

        equalizer_label = QLabel("Equalizer")
        equalizer_label.setObjectName("fieldLabel")
        grid.addWidget(equalizer_label, 1, 0)
        self.equalizer_check = QCheckBox(
            f"Enable the 10-band equalizer ({len(EQUALIZER_BANDS)} bands, "
            f"{len(EQUALIZER_PRESETS)} presets)"
        )
        self.equalizer_check.setChecked(self.settings.equalizer_enabled)
        grid.addWidget(self.equalizer_check, 1, 1)

        muted_label = QLabel("Mute")
        muted_label.setObjectName("fieldLabel")
        grid.addWidget(muted_label, 2, 0)
        self.muted_check = QCheckBox("Start muted")
        self.muted_check.setChecked(self.settings.muted)
        grid.addWidget(self.muted_check, 2, 1)

        cover_label = QLabel("Cover art")
        cover_label.setObjectName("fieldLabel")
        grid.addWidget(cover_label, 3, 0)
        self.cover_check = QCheckBox("Read embedded cover art from the files")
        self.cover_check.setChecked(self.settings.show_cover_art)
        grid.addWidget(self.cover_check, 3, 1)

        scanning_label = QLabel("Scanning")
        scanning_label.setObjectName("fieldLabel")
        grid.addWidget(scanning_label, 4, 0)
        self.recursive_check = QCheckBox(
            "Scan subfolders recursively when a folder is added")
        self.recursive_check.setChecked(self.settings.library_recursive)
        grid.addWidget(self.recursive_check, 4, 1)

        backend_label = QLabel("Backend")
        backend_label.setObjectName("fieldLabel")
        grid.addWidget(backend_label, 5, 0)
        backend_text = BACKEND_NAME if BACKEND_AVAILABLE else backend_error()
        backend_value = QLabel(backend_text)
        backend_value.setObjectName("fieldValue")
        backend_value.setWordWrap(True)
        grid.addWidget(backend_value, 5, 1)
        return frame

    def _build_window(self) -> QWidget:
        frame, grid = self._section("WINDOW AND TRAY")

        close_label = QLabel("Closing the window")
        close_label.setObjectName("fieldLabel")
        grid.addWidget(close_label, 0, 0)
        self.close_tray_check = QCheckBox("Hide to the system tray and keep playing")
        self.close_tray_check.setChecked(self.settings.close_to_tray)
        grid.addWidget(self.close_tray_check, 0, 1)

        start_label = QLabel("Startup")
        start_label.setObjectName("fieldLabel")
        grid.addWidget(start_label, 1, 0)
        self.start_minimized_check = QCheckBox("Start hidden in the tray")
        self.start_minimized_check.setChecked(self.settings.start_minimized)
        grid.addWidget(self.start_minimized_check, 1, 1)

        notifications_label = QLabel("Notifications")
        notifications_label.setObjectName("fieldLabel")
        grid.addWidget(notifications_label, 2, 0)
        self.notifications_check = QCheckBox(
            "Show a tray notification when the track changes")
        self.notifications_check.setChecked(self.settings.tray_notifications)
        grid.addWidget(self.notifications_check, 2, 1)

        icon_label = QLabel("Tray icon")
        icon_label.setObjectName("fieldLabel")
        grid.addWidget(icon_label, 3, 0)
        self.tray_state_check = QCheckBox("Reflect the playback state on the tray icon")
        self.tray_state_check.setChecked(self.settings.tray_icon_state)
        grid.addWidget(self.tray_state_check, 3, 1)
        return frame

    def _build_environment(self) -> QWidget:
        frame, grid = self._section("ENVIRONMENT")

        rows = (
            ("Settings file", str(config_dir() / "settings.json")),
            ("Cache directory", str(cache_dir())),
            ("Qt platform", QApplication.platformName()),
        )
        for index, (caption, value) in enumerate(rows):
            label = QLabel(caption)
            label.setObjectName("fieldLabel")
            grid.addWidget(label, index, 0)
            value_label = QLabel(value)
            value_label.setObjectName("fieldValue")
            value_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            value_label.setWordWrap(True)
            grid.addWidget(value_label, index, 1)
        return frame

    def _save(self):
        self.settings.start_minimized = self.start_minimized_check.isChecked()
        self.settings.repeat_mode = self.repeat_combo.currentText()
        try:
            self.settings.speed = float(self.speed_combo.currentText().rstrip("x"))
        except ValueError:
            self.settings.speed = 1.0
        self.settings.speed = max(SPEED_MIN, min(SPEED_MAX, self.settings.speed))
        self.settings.shuffle = self.shuffle_check.isChecked()
        self.settings.volume = self.volume_slider.value()
        self.settings.muted = self.muted_check.isChecked()
        self.settings.equalizer_enabled = self.equalizer_check.isChecked()
        self.settings.show_cover_art = self.cover_check.isChecked()
        self.settings.library_recursive = self.recursive_check.isChecked()
        self.settings.close_to_tray = self.close_tray_check.isChecked()
        self.settings.start_minimized = self.start_minimized_check.isChecked()
        self.settings.tray_notifications = self.notifications_check.isChecked()
        self.settings.tray_icon_state = self.tray_state_check.isChecked()
        self.settings_applied.emit(self.settings)
        self.accept()

    def _export(self):
        path = ask_save_file(
            self, "Export Settings", "smart-audio-player-settings.json",
            "JSON files (*.json)"
        )
        if not path:
            return
        if export_settings(self.settings, path):
            QMessageBox.information(self, "Export", f"Settings written to:\n{path}")
        else:
            QMessageBox.warning(self, "Export", "The settings file could not be written.")

    def _import(self):
        path = ask_open_file(self, "Import Settings", "", "JSON files (*.json)")
        if not path:
            return
        imported = import_settings(path)
        if imported is None:
            QMessageBox.warning(self, "Import", "The settings file could not be read.")
            return
        self.settings = imported
        self.repeat_combo.setCurrentText(imported.repeat_mode)
        closest = min(SPEED_STEPS, key=lambda item: abs(item - imported.speed))
        self.speed_combo.setCurrentText(f"{closest:.2f}x")
        self.shuffle_check.setChecked(imported.shuffle)
        self.volume_slider.setValue(imported.volume)
        self.muted_check.setChecked(imported.muted)
        self.equalizer_check.setChecked(imported.equalizer_enabled)
        self.cover_check.setChecked(imported.show_cover_art)
        self.recursive_check.setChecked(imported.library_recursive)
        self.close_tray_check.setChecked(imported.close_to_tray)
        self.start_minimized_check.setChecked(imported.start_minimized)
        self.notifications_check.setChecked(imported.tray_notifications)
        self.tray_state_check.setChecked(imported.tray_icon_state)
        QMessageBox.information(self, "Import", "Settings loaded. Press Save to apply.")
