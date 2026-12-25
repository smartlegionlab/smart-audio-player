# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from typing import Optional

from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QScrollArea,
    QStackedWidget, QVBoxLayout, QWidget
)

from ...core.track import (
    MISSING, format_bitrate, format_channels, format_duration, format_sample_rate,
    format_size
)
from .buttons import CoverArt, copy_to_clipboard, make_button

PANEL_MIN_WIDTH = 330
PANEL_SPACING = 10
SECTION_SPACING = 4
ROW_SPACING = 8
COVER_SIZE = 132


class Section(QWidget):
    def __init__(self, caption: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(SECTION_SPACING)

        header = QLabel(caption)
        header.setObjectName("panelTitle")
        header.setContentsMargins(0, 0, 0, 2)
        layout.addWidget(header)

        self.grid = QGridLayout()
        self.grid.setContentsMargins(0, 6, 0, 2)
        self.grid.setHorizontalSpacing(14)
        self.grid.setVerticalSpacing(ROW_SPACING)
        self.grid.setColumnMinimumWidth(0, 92)
        self.grid.setColumnStretch(1, 1)
        layout.addLayout(self.grid)

        self._row = 0
        self.values = {}

    def add(self, key: str, caption: str) -> QLabel:
        label = QLabel(caption)
        label.setObjectName("fieldLabel")
        label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        label.setContentsMargins(0, 1, 0, 0)
        value = QLabel(MISSING)
        value.setObjectName("fieldValue")
        value.setWordWrap(True)
        value.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        value.setContentsMargins(2, 1, 0, 0)
        value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.grid.addWidget(label, self._row, 0)
        self.grid.addWidget(value, self._row, 1)
        self._row += 1
        self.values[key] = value
        return value

    def set(self, key: str, text: str):
        widget = self.values.get(key)
        if widget is not None:
            widget.setText(text)
            widget.setToolTip(text)


def separator() -> QFrame:
    line = QFrame()
    line.setObjectName("separator")
    line.setFixedHeight(1)
    return line


class DetailsPanel(QFrame):
    play_requested = pyqtSignal(object)
    play_pause_requested = pyqtSignal()
    play_next_requested = pyqtSignal(object)
    enqueue_requested = pyqtSignal(object)
    reveal_requested = pyqtSignal(object)
    remove_requested = pyqtSignal(object)
    copy_path_requested = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setMinimumWidth(PANEL_MIN_WIDTH)
        self.track = None
        self._playing = False
        self._current_path = ""
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(PANEL_SPACING + 2)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        title = QLabel("TRACK DETAILS")
        title.setObjectName("panelTitle")
        header.addWidget(title)
        header.addStretch()
        layout.addLayout(header)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_placeholder())
        self.stack.addWidget(self._build_body())
        layout.addWidget(self.stack, 1)

        layout.addWidget(separator())
        layout.addWidget(self._build_actions())

    def _build_placeholder(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 16, 0, 0)
        layout.setSpacing(8)
        label = QLabel("Select a track in the playlist to inspect its metadata.")
        label.setObjectName("hintLabel")
        label.setWordWrap(True)
        label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        layout.addWidget(label)
        layout.addStretch()
        return widget

    def _build_body(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
            "QWidget#detailsBody { background: transparent; }"
            "QWidget#detailsBody QLabel { background: transparent; }"
        )
        scroll.viewport().setAutoFillBackground(False)

        body = QWidget()
        body.setObjectName("detailsBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(6, 6, 12, 10)
        body_layout.setSpacing(PANEL_SPACING + 4)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(16)

        self.cover = CoverArt(COVER_SIZE)
        self.cover.setToolTip("")
        top.addWidget(self.cover, 0, Qt.AlignTop)

        titles = QVBoxLayout()
        titles.setContentsMargins(0, 2, 0, 0)
        titles.setSpacing(8)

        self.name_label = QLabel(MISSING)
        self.name_label.setObjectName("titleLabel")
        self.name_label.setWordWrap(True)
        self.name_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        titles.addWidget(self.name_label)

        self.artist_label = QLabel("")
        self.artist_label.setObjectName("trackArtist")
        self.artist_label.setWordWrap(True)
        self.artist_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        titles.addWidget(self.artist_label)

        self.album_label = QLabel("")
        self.album_label.setObjectName("hintLabel")
        self.album_label.setWordWrap(True)
        self.album_label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        titles.addWidget(self.album_label)
        titles.addStretch()

        self.state_label = QLabel("")
        self.state_label.setObjectName("fieldLabel")
        titles.addWidget(self.state_label)

        top.addLayout(titles, 1)
        body_layout.addLayout(top)

        body_layout.addWidget(separator())

        self.album_section = Section("ALBUM")
        self.album_section.add("album", "Name")
        self.album_section.add("artist", "Artist")
        self.album_section.add("year", "Year")
        self.album_section.add("genre", "Genre")
        self.album_section.add("number", "Track")
        body_layout.addWidget(self.album_section)

        body_layout.addWidget(separator())

        self.audio_section = Section("AUDIO")
        self.audio_section.add("duration", "Duration")
        self.audio_section.add("container", "Container")
        self.audio_section.add("bitrate", "Bitrate")
        self.audio_section.add("sample_rate", "Sample rate")
        self.audio_section.add("channels", "Channels")
        self.audio_section.add("size", "File size")
        body_layout.addWidget(self.audio_section)

        body_layout.addWidget(separator())

        self.file_section = Section("FILE")
        self.file_section.add("name", "File name")
        self.file_section.add("folder", "Folder")
        body_layout.addWidget(self.file_section)

        body_layout.addStretch()
        scroll.setWidget(body)
        self._scroll = scroll
        return scroll

    def _build_actions(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)

        self.play_button = make_button("Play", "primary", min_height=32, min_width=96,
                                       tooltip="Play this track, or pause the current one")
        self.play_button.clicked.connect(self._on_play_clicked)
        layout.addWidget(self.play_button)

        second = QHBoxLayout()
        second.setContentsMargins(0, 0, 0, 0)
        second.setSpacing(8)
        self.next_button = make_button("Play Next", min_height=30,
                                       tooltip="Insert after the current track")
        self.next_button.clicked.connect(
            lambda: self.play_next_requested.emit(self.track) if self.track else None)
        self.enqueue_button = make_button("To Playlist", min_height=30,
                                          tooltip="Append the track to the playlist")
        self.enqueue_button.clicked.connect(
            lambda: self.enqueue_requested.emit(self.track) if self.track else None)
        self.enqueue_button.hide()
        second.addWidget(self.next_button, 1)
        second.addWidget(self.enqueue_button, 1)
        layout.addLayout(second)

        third = QHBoxLayout()
        third.setContentsMargins(0, 0, 0, 0)
        third.setSpacing(8)
        self.reveal_button = make_button("Show File", min_height=30,
                                         tooltip="Open the containing folder")
        self.reveal_button.clicked.connect(
            lambda: self.reveal_requested.emit(self.track) if self.track else None)
        self.copy_button = make_button("Copy Path", "ghost", min_height=30,
                                       tooltip="Copy the absolute file path")
        self.copy_button.clicked.connect(lambda: self.copy_path_requested.emit(
            self.track.path if self.track else ""))
        third.addWidget(self.reveal_button, 1)
        third.addWidget(self.copy_button, 1)
        layout.addLayout(third)

        self.remove_button = make_button("Remove from Playlist", "danger", min_height=30,
                                         tooltip="Remove this track from the playlist")
        self.remove_button.clicked.connect(
            lambda: self.remove_requested.emit(self.track) if self.track else None)
        layout.addWidget(self.remove_button)

        self.set_actions_enabled(False)
        return widget

    def _on_play_clicked(self):
        if self.track is None:
            return
        if self._playing and self._current_path == self.track.path:
            self.play_pause_requested.emit()
            return
        self.play_requested.emit(self.track)

    def set_actions_enabled(self, enabled: bool):
        buttons = (self.play_button, self.next_button, self.enqueue_button,
                   self.reveal_button, self.copy_button, self.remove_button)
        for button in buttons:
            button.setEnabled(enabled)
        if not enabled:
            self.set_playback_state(False, "")

    def set_playback_state(self, playing: bool, current_path: Optional[str] = None):
        self._playing = bool(playing)
        if current_path is not None:
            self._current_path = str(current_path)
        is_current = bool(self.track) and self.track.path == self._current_path
        if is_current and self._playing:
            self.play_button.setText("Pause")
            self.play_button.setToolTip("Pause playback")
            self.state_label.setText("Now playing")
        elif is_current:
            self.play_button.setText("Resume")
            self.play_button.setToolTip("Resume playback")
            self.state_label.setText("Paused")
        else:
            self.play_button.setText("Play")
            self.play_button.setToolTip("Play this track")
            self.state_label.setText("")

    def clear(self):
        self.track = None
        self.stack.setCurrentIndex(0)
        self.set_actions_enabled(False)

    def set_track(self, track, cover=None):
        if track is None:
            self.clear()
            return
        self.track = track
        self.stack.setCurrentIndex(1)
        self.set_actions_enabled(True)
        self.name_label.setText(track.display_title)
        self.name_label.setToolTip(track.display_title)
        self.artist_label.setText(track.display_artist)
        self.artist_label.setToolTip(track.display_artist)
        album_text = track.album or ""
        if track.year:
            album_text = f"{album_text} ({track.year})" if album_text else track.year
        self.album_label.setText(album_text)
        self.album_label.setVisible(bool(album_text))
        self.album_section.set("album", track.album or MISSING)
        self.album_section.set("artist", track.display_artist)
        self.album_section.set("year", track.year or MISSING)
        self.album_section.set("genre", track.genre or MISSING)
        self.album_section.set("number", track.track_number or MISSING)
        self.audio_section.set("duration", format_duration(track.duration))
        self.audio_section.set("container", track.container or MISSING)
        self.audio_section.set("bitrate", format_bitrate(track.bitrate))
        self.audio_section.set("sample_rate", format_sample_rate(track.sample_rate))
        self.audio_section.set("channels", format_channels(track.channels))
        self.audio_section.set("size", format_size(track.size))
        self.file_section.set("name", track.file_name)
        self.file_section.set("folder", track.folder)
        self.cover.set_pixmap(cover)
        self.set_playback_state(self._playing, self._current_path)


class StatsBar(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.tracks_label = QLabel("Tracks: 0")
        self.albums_label = QLabel("Albums: 0")
        self.artists_label = QLabel("Artists: 0")
        self.duration_label = QLabel("Duration: 00:00")
        self.queue_label = QLabel("Playlist: 0")

        for label in (self.tracks_label, self.albums_label, self.artists_label,
                      self.duration_label):
            label.setObjectName("hintLabel")
            layout.addWidget(label)
            layout.addWidget(self._separator())

        self.queue_label.setObjectName("hintLabel")
        self.queue_label.setStyleSheet("QLabel { color: #4dabf7; font-size: 11px;"
                                       " font-weight: bold; }")
        layout.addWidget(self.queue_label)

    @staticmethod
    def _separator() -> QLabel:
        separator = QLabel("|")
        separator.setObjectName("hintLabel")
        return separator

    def set_stats(self, tracks: int, albums: int, artists: int, duration: float,
                  queue: int):
        self.tracks_label.setText(f"Tracks: {tracks}")
        self.albums_label.setText(f"Albums: {albums}")
        self.artists_label.setText(f"Artists: {artists}")
        self.duration_label.setText(
            f"Duration: {format_duration(duration, unknown='00:00')}")
        self.queue_label.setText(f"Playlist: {queue}")


def copy_path(path: str) -> bool:
    if not path:
        return False
    return copy_to_clipboard(path)
