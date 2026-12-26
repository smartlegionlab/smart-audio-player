# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from typing import List, Optional

from PyQt5.QtCore import QAbstractTableModel, QModelIndex, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont
from PyQt5.QtWidgets import (
    QAbstractItemView, QHeaderView, QLabel, QMenu, QTableView, QVBoxLayout, QWidget
)

from ...core.track import Track, format_duration
from ...theme import ModernDarkTheme

COLUMN_HEADERS = ["#", "Title", "Artist", "Album", "Year", "Genre", "Time", "Format"]
COLUMN_WIDTHS = [46, 300, 180, 200, 60, 120, 70, 70]

FILTER_ALL = "All tracks"
FILTER_MISSING = "Missing files"
FILTERS = [FILTER_ALL, FILTER_MISSING]


class TrackTableModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._tracks: List[Track] = []
        self._current_row = -1
        self._selected_rows = set()
        self._color_current = QColor(ModernDarkTheme.ACCENT_GREEN)
        self._color_current_bg = QColor(ModernDarkTheme.ELEVATED_BG)
        self._color_missing = QColor(ModernDarkTheme.ERROR_COLOR)
        self._color_muted = QColor(ModernDarkTheme.TEXT_MUTED)
        self._color_secondary = QColor(ModernDarkTheme.TEXT_SECONDARY)

    def set_tracks(self, tracks):
        self.beginResetModel()
        self._tracks = list(tracks)
        if self._current_row >= len(self._tracks):
            self._current_row = -1
        self.endResetModel()

    def set_current_row(self, row: int):
        previous = self._current_row
        self._current_row = row
        for value in (previous, row):
            if 0 <= value < len(self._tracks):
                self.dataChanged.emit(self.index(value, 0),
                                      self.index(value, len(COLUMN_HEADERS) - 1))

    def set_selected_rows(self, rows):
        self._selected_rows = set(rows)

    def current_row(self) -> int:
        return self._current_row

    def track_at(self, row: int) -> Optional[Track]:
        if 0 <= row < len(self._tracks):
            return self._tracks[row]
        return None

    def row_of(self, path) -> int:
        for index, track in enumerate(self._tracks):
            if track.path == str(path):
                return index
        return -1

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._tracks)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(COLUMN_HEADERS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return COLUMN_HEADERS[section]
        return str(section + 1)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        track = self._tracks[index.row()]
        column = index.column()
        current = index.row() == self._current_row
        missing = track.missing

        if role == Qt.DisplayRole:
            if column == 0:
                return ">" if current else str(index.row() + 1)
            if column == 1:
                return track.display_title
            if column == 2:
                return track.display_artist
            if column == 3:
                return track.album
            if column == 4:
                return track.year
            if column == 5:
                return track.genre
            if column == 6:
                return format_duration(track.duration)
            if column == 7:
                return track.container
        elif role == Qt.TextAlignmentRole:
            if column in (0, 4, 6, 7):
                return Qt.AlignCenter | Qt.AlignVCenter
            return Qt.AlignLeft | Qt.AlignVCenter
        elif role == Qt.BackgroundRole:
            if current and not self._selected_rows:
                return QBrush(self._color_current_bg)
        elif role == Qt.ForegroundRole:
            if current:
                return QBrush(self._color_current)
            if missing:
                return QBrush(self._color_missing)
            if column in (1, 2):
                return QBrush(self._color_muted)
            if column in (0, 6, 7):
                return QBrush(self._color_secondary)
        elif role == Qt.FontRole:
            if current:
                font = QFont()
                font.setBold(True)
                return font
            return None
        elif role == Qt.ToolTipRole:
            return f"{track.path}\n{track.display_artist} - {track.display_title}"
        return None


class TrackTable(QWidget):
    play_requested = pyqtSignal(list, int)
    remove_requested = pyqtSignal(list)
    move_requested = pyqtSignal(int, int)
    details_requested = pyqtSignal(object)
    reveal_requested = pyqtSignal(list)
    selection_changed = pyqtSignal(object, int)
    double_clicked_track = pyqtSignal(object)
    empty_area_clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._all_tracks: List[Track] = []
        self._visible: List[Track] = []
        self._current_path = ""
        self._filter_mode = FILTER_ALL
        self._query = ""
        self._checked_missing = set()
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.model = TrackTableModel(self)
        self.view = QTableView()
        self.view.setModel(self.model)
        self.view.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.view.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.view.setAlternatingRowColors(True)
        self.view.setSortingEnabled(False)
        self.view.setShowGrid(False)
        self.view.setWordWrap(False)
        self.view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._show_context_menu)
        self.view.doubleClicked.connect(self._on_double_click)
        self.view.verticalHeader().setVisible(False)
        self.view.verticalHeader().setDefaultSectionSize(26)
        header = self.view.horizontalHeader()
        header.setStretchLastSection(False)
        header.setHighlightSections(False)
        for column, width in enumerate(COLUMN_WIDTHS):
            self.view.setColumnWidth(column, width)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Interactive)
        self.view.selectionModel().selectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self.view, 1)

        self.empty_label = QLabel("The playlist is empty. Add a folder or files.")
        self.empty_label.setObjectName("hintLabel")
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setVisible(False)
        layout.addWidget(self.empty_label, 1)

        self.counter_label = QLabel("0 tracks")
        self.counter_label.setObjectName("hintLabel")
        layout.addWidget(self.counter_label)

    def set_query(self, text: str):
        self._query = str(text or "")
        self.apply_filters()

    def set_filter_mode(self, mode: str):
        if mode not in FILTERS:
            return
        self._filter_mode = mode
        if mode == FILTER_MISSING:
            self._refresh_missing_state()
        self.apply_filters()

    def _refresh_missing_state(self):
        self._checked_missing.clear()
        for track in self._all_tracks:
            self._checked_missing.add(track.path)
            track.missing = not track.exists()

    def _update_missing_state(self):
        for track in self._all_tracks:
            if track.path in self._checked_missing:
                continue
            self._checked_missing.add(track.path)
            track.missing = not track.exists()

    def all_tracks(self) -> List[Track]:
        return list(self._all_tracks)

    def playlist_index(self, track) -> int:
        if track is None:
            return -1
        for index, item in enumerate(self._all_tracks):
            if item.path == track.path:
                return index
        return -1

    def set_tracks(self, tracks, current_path: str = ""):
        self._all_tracks = list(tracks)
        self._current_path = str(current_path or "")
        self._checked_missing.clear()
        self._update_missing_state()
        self.apply_filters()

    def set_current_path(self, path: str):
        self._current_path = str(path or "")
        row = self.model.row_of(self._current_path) if self._current_path else -1
        self.model.set_current_row(row)
        if row >= 0:
            self.view.scrollTo(self.model.index(row, 0),
                               QAbstractItemView.EnsureVisible)

    def set_busy(self, busy: bool):
        self.view.setEnabled(not busy)

    def apply_filters(self):
        query = self._query.strip()
        tracks = [track for track in self._all_tracks if track.matches(query)]
        if self._filter_mode == FILTER_MISSING:
            tracks = [track for track in tracks if not track.exists()]
        self._visible = tracks
        self.model.set_tracks(tracks)
        row = self.model.row_of(self._current_path) if self._current_path else -1
        self.model.set_current_row(row)
        self.empty_label.setVisible(not tracks)
        self.view.setVisible(bool(tracks))
        total = sum(track.duration for track in tracks)
        self.counter_label.setText(
            f"{len(tracks)} tracks  |  {format_duration(total)} total"
            if tracks else "0 tracks"
        )

    def selected_tracks(self) -> List[Track]:
        rows = sorted({index.row() for index in self.view.selectionModel().selectedRows()})
        result = []
        for row in rows:
            track = self.model.track_at(row)
            if track is not None:
                result.append(track)
        return result

    def selected_rows(self) -> List[int]:
        return sorted({index.row() for index in self.view.selectionModel().selectedRows()})

    def current_track(self) -> Optional[Track]:
        rows = self.view.selectionModel().selectedRows()
        if not rows:
            return None
        return self.model.track_at(rows[0].row())

    def visible_tracks(self) -> List[Track]:
        return list(self._visible)

    def select_path(self, path: str) -> bool:
        row = self.model.row_of(path)
        if row < 0:
            return False
        self.view.selectRow(row)
        self.view.scrollTo(self.model.index(row, 0), QAbstractItemView.PositionAtCenter)
        return True

    def select_all_rows(self):
        self.view.selectAll()

    def clear_selection(self):
        self.view.clearSelection()

    def _on_selection_changed(self, *_args):
        self.model.set_selected_rows(self.selected_rows())
        self.selection_changed.emit(self.current_track(), self.model.current_row())

    def _on_double_click(self, index: QModelIndex):
        track = self.model.track_at(index.row())
        if track is None:
            return
        self._emit_play_track(track)
        self.double_clicked_track.emit(track)

    def _emit_play_track(self, track: Track):
        tracks = self._visible or self._all_tracks
        position = tracks.index(track) if track in tracks else 0
        self.play_requested.emit(list(tracks), position)

    def _emit_play(self, *_args):
        selection = self.selected_tracks()
        if not selection:
            return
        self._emit_play_track(selection[0])

    def _show_context_menu(self, position):
        selection = self.selected_tracks()
        menu = QMenu(self)
        menu.setToolTipsVisible(True)

        play_action = menu.addAction("Play")
        play_action.setEnabled(bool(selection))
        play_action.triggered.connect(self._emit_play)

        menu.addSeparator()

        remove_action = menu.addAction("Remove from Playlist")
        remove_action.setEnabled(bool(selection))
        remove_action.triggered.connect(lambda: self.remove_requested.emit(selection))

        menu.addSeparator()

        top_action = menu.addAction("Move to Top")
        top_index = self.playlist_index(selection[0]) if selection else -1
        top_action.setEnabled(top_index > 0)
        top_action.triggered.connect(
            lambda: self.move_requested.emit(top_index, 0) if top_index >= 0 else None)

        bottom_action = menu.addAction("Move to Bottom")
        bottom_track = selection[-1] if selection else None
        bottom_index = self.playlist_index(bottom_track)
        bottom_action.setEnabled(
            0 <= bottom_index < len(self._all_tracks) - 1)
        bottom_action.triggered.connect(
            lambda: self.move_requested.emit(
                bottom_index, len(self._all_tracks) - 1)
            if bottom_index >= 0 else None)

        menu.addSeparator()

        details_action = menu.addAction("Track Details")
        details_action.setEnabled(len(selection) == 1)
        details_action.triggered.connect(
            lambda: self.details_requested.emit(selection[0] if selection else None))

        reveal_action = menu.addAction("Show in File Manager")
        reveal_action.setEnabled(bool(selection))
        reveal_action.triggered.connect(
            lambda: self.reveal_requested.emit(selection))

        menu.exec_(self.view.viewport().mapToGlobal(position))
