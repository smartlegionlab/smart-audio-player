# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QSlider, QVBoxLayout, QWidget
)

from ...core.storage import (
    EQUALIZER_BANDS, EQUALIZER_PRESETS, GAIN_MAX, GAIN_MIN, Settings, apply_preset
)
from ..widgets.buttons import make_button

TICK_LINES = (-12, -6, 0, 6, 12)


class EqualizerDialog(QDialog):
    settings_applied = pyqtSignal(dict, bool)
    preview_changed = pyqtSignal(str, float)

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self._sliders = {}
        self._value_labels = {}
        self._loading = False

        self.setWindowTitle("Equalizer")
        self.resize(760, 460)
        self.setMinimumSize(660, 420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(10)

        card = QFrame()
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 14, 18, 16)
        card_layout.setSpacing(12)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(10)

        title = QLabel("GRAPHIC EQUALIZER")
        title.setObjectName("panelTitle")
        header.addWidget(title)
        header.addStretch()

        self.enabled_check = QCheckBox("Enabled")
        self.enabled_check.setChecked(settings.equalizer_enabled)
        self.enabled_check.setCursor(Qt.PointingHandCursor)
        self.enabled_check.stateChanged.connect(self._on_enabled_changed)
        header.addWidget(self.enabled_check)

        preset_label = QLabel("Preset")
        preset_label.setObjectName("fieldLabel")
        header.addWidget(preset_label)

        self.preset_combo = QComboBox()
        self.preset_combo.setMinimumWidth(170)
        self.preset_combo.addItems(list(EQUALIZER_PRESETS.keys()) + ["Custom"])
        self.preset_combo.setCurrentText(settings.equalizer_preset)
        self.preset_combo.currentTextChanged.connect(self._on_preset_changed)
        header.addWidget(self.preset_combo)
        card_layout.addLayout(header)

        bands = QWidget()
        bands_layout = QHBoxLayout(bands)
        bands_layout.setContentsMargins(0, 0, 0, 0)
        bands_layout.setSpacing(6)

        ticks = QVBoxLayout()
        ticks.setContentsMargins(0, 0, 0, 0)
        ticks.setSpacing(0)
        ticks.addSpacing(16)
        for value in TICK_LINES:
            label = QLabel(f"{value:+d}")
            label.setObjectName("hintLabel")
            label.setFixedWidth(30)
            label.setAlignment(Qt.AlignRight | Qt.AlignTop)
            ticks.addWidget(label)
        ticks.addStretch()
        bands_layout.addLayout(ticks)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(6)
        for column, (band, caption) in enumerate(EQUALIZER_BANDS):
            slider = QSlider(Qt.Vertical)
            slider.setObjectName("bandSlider")
            slider.setRange(int(GAIN_MIN), int(GAIN_MAX))
            slider.setValue(int(round(settings.equalizer_gains.get(band, 0.0))))
            slider.setMinimumHeight(190)
            slider.setTickPosition(QSlider.NoTicks)
            slider.setCursor(Qt.PointingHandCursor)
            slider.setToolTip(f"{caption}: {slider.value():+d} dB")
            slider.valueChanged.connect(
                lambda value, name=band: self._on_band_changed(name, value))
            grid.addWidget(slider, 0, column, Qt.AlignHCenter)

            value_label = QLabel(f"{slider.value():+d}")
            value_label.setObjectName("fieldValue")
            value_label.setAlignment(Qt.AlignHCenter)
            grid.addWidget(value_label, 1, column)

            caption_label = QLabel(caption)
            caption_label.setObjectName("hintLabel")
            caption_label.setAlignment(Qt.AlignHCenter)
            grid.addWidget(caption_label, 2, column)

            self._sliders[band] = slider
            self._value_labels[band] = value_label

        bands_layout.addLayout(grid, 1)
        card_layout.addWidget(bands, 1)

        legend = QLabel(
            "Band gain range -12 dB to +12 dB. The filter is applied to the audio "
            "pipeline, changes take effect during playback."
        )
        legend.setObjectName("hintLabel")
        legend.setWordWrap(True)
        card_layout.addWidget(legend)

        layout.addWidget(card, 1)

        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.setSpacing(8)

        self.reset_button = make_button("Reset", "ghost", tooltip="Set every band to 0 dB")
        self.reset_button.clicked.connect(self._reset)
        buttons.addWidget(self.reset_button)

        self.flat_button = make_button("Flat", tooltip="Apply the Flat preset")
        self.flat_button.clicked.connect(lambda: self.preset_combo.setCurrentText("Flat"))
        buttons.addWidget(self.flat_button)

        buttons.addStretch()

        cancel_button = make_button("Cancel", "ghost", min_width=100)
        cancel_button.clicked.connect(self.reject)
        buttons.addWidget(cancel_button)

        apply_button = make_button("Apply", "primary", min_width=110)
        apply_button.clicked.connect(self._apply)
        buttons.addWidget(apply_button)

        layout.addLayout(buttons)

    def _on_enabled_changed(self, state):
        enabled = state == Qt.Checked
        for slider in self._sliders.values():
            slider.setEnabled(enabled)

    def _on_preset_changed(self, name: str):
        if self._loading or name not in EQUALIZER_PRESETS:
            return
        preset = EQUALIZER_PRESETS[name]
        self._loading = True
        for index, (band, _caption) in enumerate(EQUALIZER_BANDS):
            slider = self._sliders[band]
            slider.setValue(int(preset[index]))
            self._value_labels[band].setText(f"{int(preset[index]):+d}")
            slider.setToolTip(f"{_caption}: {int(preset[index]):+d} dB")
        self._loading = False
        if not self.enabled_check.isChecked():
            self.enabled_check.setChecked(True)

    def _on_band_changed(self, band: str, value: int):
        self._value_labels[band].setText(f"{value:+d}")
        self._sliders[band].setToolTip(f"{value:+d} dB")
        if self._loading:
            return
        self._loading = True
        self.preset_combo.setCurrentText("Custom")
        self._loading = False
        if not self.enabled_check.isChecked():
            self.enabled_check.setChecked(True)
        self.preview_changed.emit(band, float(value))

    def gains(self) -> dict:
        return {band: float(slider.value()) for band, slider in self._sliders.items()}

    def _reset(self):
        self._loading = True
        for band, slider in self._sliders.items():
            slider.setValue(0)
            self._value_labels[band].setText("+0")
        self._loading = False
        self.preset_combo.setCurrentText("Flat")

    def _apply(self):
        self.settings.equalizer_enabled = self.enabled_check.isChecked()
        self.settings.equalizer_preset = self.preset_combo.currentText()
        self.settings.equalizer_gains = self.gains()
        self.settings_applied.emit(self.gains(), self.settings.equalizer_enabled)
        self.accept()
