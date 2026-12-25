# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from PyQt5.QtCore import QSize, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen
from PyQt5.QtWidgets import (
    QApplication, QAbstractButton, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
    QSlider, QVBoxLayout, QWidget
)

from ...icons import glyph
from ...theme import ModernDarkTheme


def make_button(text: str, variant: str = "default", parent=None,
                tooltip: str = None, min_width: int = 0,
                min_height: int = 32) -> QPushButton:
    button = QPushButton(text, parent)
    button.setProperty("variant", variant)
    button.setCursor(Qt.PointingHandCursor)
    if tooltip:
        button.setToolTip(tooltip)
    if min_width:
        button.setMinimumWidth(min_width)
    if min_height:
        button.setMinimumHeight(min_height)
    return button


def set_variant(button: QPushButton, variant: str):
    if button.property("variant") == variant:
        return
    button.setProperty("variant", variant)
    button.style().unpolish(button)
    button.style().polish(button)
    button.update()


class IconButton(QPushButton):
    def __init__(self, name: str, tooltip: str = "", size: int = 28,
                 icon_size: int = 18, parent=None, variant_object: str = "transportButton"):
        super().__init__(parent)
        self._name = name
        self._icon_size = icon_size
        self._checked_color = ModernDarkTheme.ACCENT_GREEN
        self._color = "#c8ccd4"
        self.setObjectName(variant_object)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedSize(QSize(size, size))
        self.setMinimumSize(QSize(size, size))
        self.setMaximumSize(QSize(size, size))
        self.setIconSize(QSize(icon_size, icon_size))
        if tooltip:
            self.setToolTip(tooltip)
        self._apply_icon()

    def sizeHint(self) -> QSize:
        return QSize(self.maximumWidth(), self.maximumHeight())

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def _apply_icon(self):
        if not self.isEnabled():
            color = "#4a4f58"
        elif self.isChecked():
            color = self._checked_color
        else:
            color = self._color
        self.setIcon(glyph(self._name, color, self._icon_size))

    def set_color(self, color: str):
        self._color = color
        self._apply_icon()

    def set_glyph(self, name: str):
        self._name = name
        self._apply_icon()

    def setChecked(self, checked: bool):
        super().setChecked(checked)
        self._apply_icon()

    def setEnabled(self, enabled: bool):
        super().setEnabled(enabled)
        self._apply_icon()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (event.EnabledChange, event.StyleChange):
            self._apply_icon()


class PlayButton(QPushButton):
    def __init__(self, size: int = 44, icon_size: int = 20, parent=None):
        super().__init__(parent)
        self._name = "play"
        self._icon_size = icon_size
        self.setObjectName("playButton")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFixedSize(QSize(size, size))
        self.setMinimumSize(QSize(size, size))
        self.setMaximumSize(QSize(size, size))
        self.setIconSize(QSize(icon_size, icon_size))
        self._apply_icon()

    def sizeHint(self) -> QSize:
        return QSize(self.maximumWidth(), self.maximumHeight())

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def _apply_icon(self):
        color = "#ffffff" if self.isEnabled() else ModernDarkTheme.DISABLED_TEXT
        self.setIcon(glyph(self._name, color, self._icon_size))

    def set_playing(self, playing: bool):
        self._name = "pause" if playing else "play"
        self._apply_icon()
        self.setToolTip("Pause (Space)" if playing else "Play (Space)")

    def setEnabled(self, enabled: bool):
        super().setEnabled(enabled)
        self._apply_icon()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (event.EnabledChange, event.StyleChange):
            self._apply_icon()


class SeekSlider(QSlider):
    seek_requested = pyqtSignal(float)
    seek_started = pyqtSignal()
    seek_finished = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self.setObjectName("seekSlider")
        self.setRange(0, 1000)
        self.setValue(0)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(20)
        self._duration = 0.0
        self._dragging = False
        self._updating = False
        self._last_emit = 0.0
        self._emit_interval = 0.08
        self.setEnabled(False)

    def set_duration(self, seconds: float):
        self._duration = max(0.0, float(seconds))
        self.setEnabled(self._duration > 0)

    def set_position(self, seconds: float):
        if self._dragging or self._duration <= 0:
            return
        ratio = max(0.0, min(1.0, float(seconds) / self._duration))
        self._updating = True
        self.blockSignals(True)
        self.setValue(int(ratio * 1000))
        self.blockSignals(False)
        self._updating = False

    def seconds(self) -> float:
        return self._duration * (self.value() / 1000.0)

    def _emit_if_due(self, force: bool = False):
        import time

        now = time.monotonic()
        if not force and now - self._last_emit < self._emit_interval:
            return
        self._last_emit = now
        self.seek_requested.emit(self.seconds())

    def mousePressEvent(self, event):
        if not self.isEnabled() or event.button() != Qt.LeftButton:
            return
        self._dragging = True
        self._last_emit = 0.0
        self.seek_started.emit()
        self._seek_to_position(event.pos().x())
        self._emit_if_due(force=True)

    def mouseMoveEvent(self, event):
        if not self.isEnabled() or not self._dragging:
            return
        self._seek_to_position(event.pos().x())
        self._emit_if_due()

    def mouseReleaseEvent(self, event):
        if not self.isEnabled() or not self._dragging:
            return
        self._dragging = False
        self._seek_to_position(event.pos().x())
        self.seek_finished.emit(self.seconds())

    def _seek_to_position(self, x: int):
        groove = self.width() - 16
        if groove <= 0:
            return
        ratio = max(0.0, min(1.0, (x - 8) / groove))
        self.blockSignals(True)
        self.setValue(int(ratio * 1000))
        self.blockSignals(False)

    def wheelEvent(self, event):
        if not self.isEnabled():
            return
        step = 5.0 if event.angleDelta().y() > 0 else -5.0
        self.seek_requested.emit(max(0.0, min(self._duration, self.seconds() + step)))


class VolumeControl(QWidget):
    volume_changed = pyqtSignal(int)
    mute_toggled = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.mute_button = IconButton("volume", "Mute (Ctrl+M)", size=26, icon_size=18)
        self.mute_button.clicked.connect(self.mute_toggled.emit)
        layout.addWidget(self.mute_button)

        self.slider = QSlider(Qt.Horizontal, self)
        self.slider.setObjectName("volumeSlider")
        self.slider.setRange(0, 100)
        self.slider.setValue(80)
        self.slider.setFixedWidth(110)
        self.slider.setCursor(Qt.PointingHandCursor)
        self.slider.setToolTip("Volume")
        self.slider.valueChanged.connect(self._on_value_changed)
        layout.addWidget(self.slider)

        self.value_label = QLabel("80%")
        self.value_label.setObjectName("timeLabel")
        self.value_label.setFixedWidth(34)
        self.value_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        layout.addWidget(self.value_label)

    def _on_value_changed(self, value: int):
        self.value_label.setText(f"{value}%")
        self._update_icon(value)
        self.volume_changed.emit(int(value))

    def _update_icon(self, value: int, muted: bool = False):
        if muted or value == 0:
            name = "mute"
        elif value < 45:
            name = "volume_low"
        else:
            name = "volume"
        self.mute_button.set_glyph(name)

    def set_volume(self, value: int, muted: bool = False):
        self.slider.blockSignals(True)
        self.slider.setValue(max(0, min(100, int(value))))
        self.slider.blockSignals(False)
        self.value_label.setText(f"{value}%")
        self._update_icon(int(value), muted)

    def set_muted(self, muted: bool):
        self._update_icon(self.slider.value(), muted)
        self.slider.setEnabled(not muted)

    def value(self) -> int:
        return self.slider.value()


class CoverArt(QWidget):
    clicked = pyqtSignal()

    def __init__(self, size: int = 64, parent=None):
        super().__init__(parent)
        self._size = size
        self._pixmap = None
        self._radius = max(4, int(size * 0.09))
        self.setFixedSize(QSize(size, size))
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Show playlist")

    def set_pixmap(self, pixmap):
        self._pixmap = pixmap
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = self.rect()
        path_size = rect.size()
        if self._pixmap is None or self._pixmap.isNull():
            painter.setPen(QPen(QColor(ModernDarkTheme.BORDER_COLOR)))
            painter.setBrush(QColor(ModernDarkTheme.COVER_BG))
            painter.drawRoundedRect(rect.adjusted(0, 0, -1, -1), self._radius, self._radius)
            side = int(min(path_size.width(), path_size.height()) * 0.55)
            glyph_pixmap = glyph("music", ModernDarkTheme.BORDER_STRONG, side).pixmap(side, side)
            offset_x = (path_size.width() - side) // 2
            offset_y = (path_size.height() - side) // 2
            painter.drawPixmap(offset_x, offset_y, glyph_pixmap)
            painter.end()
            return
        scaled = self._pixmap.scaled(
            path_size, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
        )
        source_x = max(0, (scaled.width() - path_size.width()) // 2)
        source_y = max(0, (scaled.height() - path_size.height()) // 2)
        cropped = scaled.copy(source_x, source_y, path_size.width(), path_size.height())
        from PyQt5.QtGui import QPainterPath
        path = QPainterPath()
        path.addRoundedRect(0.0, 0.0, float(path_size.width()), float(path_size.height()),
                            self._radius, self._radius)
        painter.setClipPath(path)
        painter.drawPixmap(0, 0, cropped)
        painter.end()


class TextScroller(QLabel):
    def __init__(self, text: str = "", parent=None):
        super().__init__(parent)
        self.setText(text)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)

    def setText(self, text: str):
        self.setToolTip(text)
        super().setText(_elide(text, self))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        super().setText(_elide(self.toolTip(), self))


def _elide(text: str, widget: QWidget) -> str:
    metrics = widget.fontMetrics()
    available = max(20, widget.width() - 4)
    return metrics.elidedText(text or "", Qt.ElideRight, available)


def elide_label(label: QLabel, text: str):
    metrics = label.fontMetrics()
    available = max(20, label.width() - 4)
    label.setText(metrics.elidedText(text or "", Qt.ElideRight, available))


def copy_to_clipboard(text: str) -> bool:
    clipboard = QApplication.clipboard()
    if clipboard is None:
        return False
    clipboard.setText(text)
    return True
