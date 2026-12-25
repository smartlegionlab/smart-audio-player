# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from PyQt5.QtCore import QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget
)

from .buttons import IconButton, make_button
from .track_table import FILTERS, TrackTable

SEARCH_DELAY_MS = 150


class PlaylistPanel(QWidget):
    play_requested = pyqtSignal(list, int)
    remove_requested = pyqtSignal(list)
    move_requested = pyqtSignal(int, int)
    clear_requested = pyqtSignal()
    save_requested = pyqtSignal()
    open_requested = pyqtSignal()
    add_folder_requested = pyqtSignal()
    add_files_requested = pyqtSignal()
    new_playlist_requested = pyqtSignal()
    rename_playlist_requested = pyqtSignal()
    delete_playlist_requested = pyqtSignal()
    playlist_selected = pyqtSignal(str)
    details_requested = pyqtSignal(object)
    reveal_requested = pyqtSignal(list)
    selection_changed = pyqtSignal(object, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build()

    def _card(self, title: str):
        frame = QFrame()
        frame.setObjectName("card")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(10)
        label = QLabel(title)
        label.setObjectName("panelTitle")
        layout.addWidget(label)
        return frame, layout

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        layout.addWidget(self._build_playlist_card())
        layout.addWidget(self._build_search_card())

        tracks_card, tracks_layout = self._card("TRACKS")
        self.table = TrackTable()
        self.table.play_requested.connect(self.play_requested.emit)
        self.table.remove_requested.connect(self.remove_requested.emit)
        self.table.move_requested.connect(self.move_requested.emit)
        self.table.details_requested.connect(self.details_requested.emit)
        self.table.reveal_requested.connect(self.reveal_requested.emit)
        self.table.selection_changed.connect(self.selection_changed.emit)
        tracks_layout.addWidget(self.table, 1)
        layout.addWidget(tracks_card, 1)

    def _build_playlist_card(self):
        card, layout = self._card("PLAYLIST")

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(8)

        self.playlist_combo = QComboBox()
        self.playlist_combo.setMinimumWidth(200)
        self.playlist_combo.setToolTip("Switch the playlist")
        self.playlist_combo.activated.connect(self._on_playlist_selected)
        header_layout.addWidget(self.playlist_combo, 1)

        self.new_button = IconButton("plus", "New playlist", size=30, icon_size=15)
        self.new_button.clicked.connect(self.new_playlist_requested.emit)
        header_layout.addWidget(self.new_button)

        self.rename_button = IconButton("edit", "Rename playlist", size=30, icon_size=15)
        self.rename_button.clicked.connect(self.rename_playlist_requested.emit)
        header_layout.addWidget(self.rename_button)

        self.delete_button = IconButton("trash", "Delete playlist", size=30, icon_size=15)
        self.delete_button.clicked.connect(self.delete_playlist_requested.emit)
        header_layout.addWidget(self.delete_button)

        layout.addWidget(header)

        actions = QWidget()
        actions_layout = QHBoxLayout(actions)
        actions_layout.setContentsMargins(0, 0, 0, 0)
        actions_layout.setSpacing(8)

        self.add_folder_button = make_button(
            "Add Folder", "primary", min_height=30, min_width=110,
            tooltip="Scan a folder and append the tracks to this playlist")
        self.add_folder_button.clicked.connect(self.add_folder_requested.emit)
        actions_layout.addWidget(self.add_folder_button)

        self.add_files_button = make_button(
            "Add Files", "ghost", min_height=30, min_width=92,
            tooltip="Append audio files to this playlist")
        self.add_files_button.clicked.connect(self.add_files_requested.emit)
        actions_layout.addWidget(self.add_files_button)

        actions_layout.addStretch()

        self.save_button = make_button("Save", "ghost", min_height=30, min_width=70,
                                       tooltip="Save the playlist as an M3U8 file")
        self.save_button.clicked.connect(self.save_requested.emit)
        actions_layout.addWidget(self.save_button)

        self.open_button = make_button("Open", "ghost", min_height=30, min_width=70,
                                       tooltip="Load a playlist from an M3U8 file")
        self.open_button.clicked.connect(self.open_requested.emit)
        actions_layout.addWidget(self.open_button)

        layout.addWidget(actions)

        edit = QWidget()
        edit_layout = QHBoxLayout(edit)
        edit_layout.setContentsMargins(0, 0, 0, 0)
        edit_layout.setSpacing(8)

        self.remove_button = make_button("Remove", "ghost", min_height=28, min_width=84,
                                         tooltip="Remove the selected tracks")
        self.remove_button.clicked.connect(
            lambda: self.remove_requested.emit(self.table.selected_tracks()))
        edit_layout.addWidget(self.remove_button)

        self.up_button = IconButton("previous", "Move selected up", size=28, icon_size=13)
        self.up_button.clicked.connect(lambda: self._move(-1))
        edit_layout.addWidget(self.up_button)

        self.down_button = IconButton("next", "Move selected down", size=28, icon_size=13)
        self.down_button.clicked.connect(lambda: self._move(1))
        edit_layout.addWidget(self.down_button)

        self.clear_button = make_button("Clear", "ghost", min_height=28, min_width=74,
                                        tooltip="Remove every track from the playlist")
        self.clear_button.clicked.connect(self.clear_requested.emit)
        edit_layout.addWidget(self.clear_button)

        edit_layout.addStretch()
        layout.addWidget(edit)

        return card

    def _build_search_card(self):
        card, layout = self._card("SEARCH")

        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(8)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Title, artist, album or file name...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.textChanged.connect(lambda _: self._search_timer.start())
        row_layout.addWidget(self.search_input, 1)

        self.filter_combo = QComboBox()
        self.filter_combo.addItems(FILTERS)
        self.filter_combo.setMinimumWidth(140)
        self.filter_combo.activated.connect(self._on_filter_activated)
        row_layout.addWidget(self.filter_combo)

        layout.addWidget(row)

        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(SEARCH_DELAY_MS)
        self._search_timer.timeout.connect(self._apply_query)

        return card

    def _apply_query(self):
        self.table.set_query(self.search_input.text())

    def _on_filter_activated(self, index: int):
        self.table.set_filter_mode(self.filter_combo.itemText(index))

    def _on_playlist_selected(self, index: int):
        name = self.playlist_combo.itemText(index)
        if name:
            self.playlist_selected.emit(name)

    def _move(self, delta: int):
        rows = self.table.selected_rows()
        if not rows:
            return
        visible = self.table.visible_tracks()
        source = rows[0]
        target = source + delta
        if not (0 <= target < len(visible)):
            return
        source_index = self.table.playlist_index(visible[source])
        target_index = self.table.playlist_index(visible[target])
        if source_index < 0 or target_index < 0:
            return
        self.move_requested.emit(source_index, target_index)

    def set_playlists(self, names, active: str):
        names = list(names)
        self.playlist_combo.blockSignals(True)
        self.playlist_combo.clear()
        self.playlist_combo.addItems(names)
        if active in names:
            self.playlist_combo.setCurrentIndex(names.index(active))
        self.playlist_combo.blockSignals(False)
        self.delete_button.setEnabled(len(names) > 1)

    def set_tracks(self, tracks, current_path: str = ""):
        self.table.set_tracks(tracks, current_path)
        has_tracks = bool(tracks)
        for button in (self.remove_button, self.clear_button, self.save_button):
            button.setEnabled(has_tracks)

    def set_current_path(self, path: str):
        self.table.set_current_path(path)

    def set_busy(self, busy: bool):
        self.table.set_busy(busy)
        for button in (self.add_folder_button, self.add_files_button,
                       self.open_button):
            button.setEnabled(not busy)

    def focus_search(self):
        self.search_input.setFocus(True)
        self.search_input.selectAll()

    def selected_tracks(self):
        return self.table.selected_tracks()

    def visible_tracks(self):
        return self.table.visible_tracks()

    def select_all_rows(self):
        self.table.select_all_rows()

    def clear_selection(self):
        self.table.clear_selection()
