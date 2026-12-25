# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget
)

from ...core.playlist import REPEAT_ALL, REPEAT_OFF, REPEAT_ONE
from ...core.track import UNKNOWN, format_duration
from ...theme import ModernDarkTheme
from .buttons import CoverArt, IconButton, PlayButton, SeekSlider, VolumeControl

SLOT_WIDTH = 32


class TrackInfo(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._title = "Nothing is playing"
        self._subtitle = "Add a folder or files to start"
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(1)

        self.title_label = QLabel("Nothing is playing")
        self.title_label.setObjectName("trackTitle")
        self.title_label.setTextInteractionFlags(Qt.NoTextInteraction)

        self.artist_label = QLabel("Add a folder or files to start")
        self.artist_label.setObjectName("trackArtist")

        for label in (self.title_label, self.artist_label):
            label.setMinimumWidth(0)
            label.setMaximumHeight(20)

        layout.addWidget(self.title_label)
        layout.addWidget(self.artist_label)

    def set_track(self, track):
        if track is None:
            self._title = "Nothing is playing"
            self._subtitle = "Add a folder or files to start"
            self._render()
            return
        title = track.display_title
        artist = track.artist or UNKNOWN
        album = track.album
        if album and track.year:
            secondary = f"{artist}  |  {album} ({track.year})"
        elif album:
            secondary = f"{artist}  |  {album}"
        else:
            secondary = artist
        self._title = title
        self._subtitle = secondary
        self._render()

    def _render(self):
        self.title_label.setText(_fit(self.title_label, self._title))
        self.title_label.setToolTip(self._title)
        self.artist_label.setText(_fit(self.artist_label, self._subtitle))
        self.artist_label.setToolTip(self._subtitle)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._render()

    def showEvent(self, event):
        super().showEvent(event)
        self._render()


def _fit(label: QLabel, text: str) -> str:
    metrics = label.fontMetrics()
    available = label.width() - 2
    if available < 40:
        available = label.sizeHint().width()
    return metrics.elidedText(text or "", Qt.ElideRight, available)


class TransportBar(QFrame):
    play_pause_requested = pyqtSignal()
    previous_requested = pyqtSignal()
    next_requested = pyqtSignal()
    stop_requested = pyqtSignal()
    seek_requested = pyqtSignal(float)
    seek_finished = pyqtSignal(float)
    volume_changed = pyqtSignal(int)
    mute_toggled = pyqtSignal()
    shuffle_toggled = pyqtSignal()
    repeat_requested = pyqtSignal()
    cover_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("transportBar")
        self._duration = 0.0
        self._pending_position = None
        self._volume_value = 80
        self._volume_muted = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 14, 20, 16)
        layout.setSpacing(4)

        progress = QHBoxLayout()
        progress.setContentsMargins(0, 0, 0, 0)
        progress.setSpacing(14)

        self.position_label = QLabel("00:00")
        self.position_label.setObjectName("timeLabel")
        self.position_label.setFixedWidth(48)
        self.position_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.seek = SeekSlider()
        self.seek.seek_requested.connect(self._on_seek_requested)
        self.seek.seek_finished.connect(self._on_seek_finished)

        self.duration_label = QLabel("00:00")
        self.duration_label.setObjectName("timeLabel")
        self.duration_label.setFixedWidth(48)
        self.duration_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        progress.addWidget(self.position_label)
        progress.addWidget(self.seek, 1)
        progress.addWidget(self.duration_label)
        layout.addLayout(progress)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(16)

        left = QHBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(12)
        self.cover = CoverArt(72)
        self.cover.clicked.connect(self.cover_clicked.emit)
        left.addWidget(self.cover, 0, Qt.AlignVCenter)
        self.info = TrackInfo()
        self.info.setMinimumWidth(150)
        left.addWidget(self.info, 1)
        left.setAlignment(Qt.AlignVCenter)
        controls.addLayout(left, 1)

        center = QHBoxLayout()
        center.setContentsMargins(12, 0, 12, 0)
        center.setSpacing(4)
        self.shuffle_button = IconButton("shuffle", "Shuffle (S)", size=42, icon_size=21)
        self.shuffle_button.setCheckable(True)
        self.shuffle_button.clicked.connect(self.shuffle_toggled.emit)
        center.addWidget(self.shuffle_button, 0, Qt.AlignVCenter)

        self.previous_button = IconButton("previous", "Previous (Ctrl+Left)", size=44, icon_size=22)
        self.previous_button.clicked.connect(self.previous_requested.emit)
        center.addWidget(self.previous_button, 0, Qt.AlignVCenter)

        self.play_button = PlayButton(58, 24)
        self.play_button.clicked.connect(self.play_pause_requested.emit)
        center.addWidget(self.play_button, 0, Qt.AlignVCenter)

        self.next_button = IconButton("next", "Next (Ctrl+Right)", size=44, icon_size=22)
        self.next_button.clicked.connect(self.next_requested.emit)
        center.addWidget(self.next_button, 0, Qt.AlignVCenter)

        self.stop_button = IconButton("stop", "Stop (Ctrl+S)", size=42, icon_size=17)
        self.stop_button.clicked.connect(self.stop_requested.emit)
        center.addWidget(self.stop_button, 0, Qt.AlignVCenter)

        self.repeat_button = IconButton("repeat", "Repeat (R)", size=42, icon_size=21)
        self.repeat_button.setCheckable(True)
        self.repeat_button.clicked.connect(self.repeat_requested.emit)
        center.addWidget(self.repeat_button, 0, Qt.AlignVCenter)

        chain = QWidget()
        chain.setObjectName("transportChain")
        chain.setLayout(center)
        chain.setFixedHeight(64)
        controls.addWidget(chain, 0, Qt.AlignVCenter)

        right = QHBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(8)
        right.addStretch(1)
        self.volume = VolumeControl()
        self.volume.setMinimumWidth(170)
        self.volume.volume_changed.connect(self.volume_changed.emit)
        self.volume.mute_toggled.connect(self.mute_toggled.emit)
        right.addWidget(self.volume, 0, Qt.AlignVCenter)
        controls.addLayout(right, 1)

        layout.addLayout(controls)

        self._seek_hold = QTimer(self)
        self._seek_hold.setSingleShot(True)
        self._seek_hold.setInterval(600)
        self._seek_hold.timeout.connect(self._release_hold)

        self.set_state("stopped")
        self.setEnabledPlayback(False)

    def _on_seek_requested(self, seconds: float):
        self._pending_position = seconds
        self._seek_hold.start()
        self.position_label.setText(
            format_duration(seconds, with_hours=False, unknown="00:00"))
        self.seek_requested.emit(seconds)

    def _on_seek_finished(self, seconds: float):
        self._pending_position = None
        self._seek_hold.stop()
        self.position_label.setText(
            format_duration(seconds, with_hours=False, unknown="00:00"))
        self.seek.set_position(seconds)
        self.seek_finished.emit(seconds)

    def _release_hold(self):
        self._pending_position = None
        self.seek.set_position(self.seek.seconds())

    def set_duration(self, seconds: float):
        self._duration = max(0.0, float(seconds))
        self.seek.set_duration(self._duration)
        self.seek.setEnabled(self.stop_button.isEnabled())
        self.duration_label.setText(
            format_duration(self._duration, with_hours=False, unknown="00:00"))

    def set_position(self, position: float, duration: float = None):
        if duration is not None and duration > 0 and abs(duration - self._duration) > 0.5:
            self.set_duration(duration)
        if self._pending_position is not None:
            return
        self.seek.set_position(position)
        self.position_label.setText(
            format_duration(position, with_hours=False, unknown="00:00"))

    def clear_position(self):
        self._pending_position = None
        self.seek.setEnabled(False)
        self.seek.set_duration(0.0)
        self.seek.set_position(0.0)
        self.position_label.setText("00:00")
        self.duration_label.setText("00:00")

    def set_track(self, track):
        self.info.set_track(track)
        self.set_duration(track.duration if track is not None else 0.0)
        if track is None:
            self.clear_position()

    def set_cover(self, pixmap):
        self.cover.set_pixmap(pixmap)

    def set_state(self, state: str):
        self.play_button.set_playing(state == "playing")

    def set_playlist_controls(self, has_tracks: bool):
        for button in (self.play_button, self.previous_button, self.next_button):
            button.setEnabled(has_tracks)

    def set_navigation(self, has_previous: bool, has_next: bool):
        self.previous_button.setEnabled(has_previous)
        self.next_button.setEnabled(has_next)

    def set_playback_active(self, active: bool):
        self.stop_button.setEnabled(active)
        self.seek.setEnabled(active)

    def setEnabledPlayback(self, enabled: bool):
        for button in (self.play_button, self.previous_button, self.next_button,
                       self.stop_button):
            button.setEnabled(enabled)
        self.seek.setEnabled(enabled and self._duration > 0)

    def set_volume(self, value: int, muted: bool = False):
        self._volume_value = int(value)
        self._volume_muted = bool(muted)
        self.volume.set_volume(value, muted)
        self.volume.set_muted(muted)

    def set_shuffle(self, enabled: bool):
        enabled = bool(enabled)
        self.shuffle_button.setChecked(enabled)
        self.shuffle_button.setToolTip(
            "Shuffle on (S)" if enabled else "Shuffle off (S)"
        )

    def set_repeat(self, mode: str):
        name = "repeat_one" if mode == REPEAT_ONE else "repeat"
        self.repeat_button.set_glyph(name)
        self.repeat_button.setChecked(mode != REPEAT_OFF)
        labels = {
            REPEAT_OFF: "Repeat off (R)",
            REPEAT_ALL: "Repeat all (R)",
            REPEAT_ONE: "Repeat one (R)",
        }
        self.repeat_button.setToolTip(labels.get(mode, "Repeat (R)"))

    def set_speed(self, value: float):
        pass

    def tooltip_duration(self) -> str:
        return format_duration(self._duration, with_hours=False)
