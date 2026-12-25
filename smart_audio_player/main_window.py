# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional

from PyQt5.QtCore import QByteArray, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QIcon, QKeySequence, QPixmap
from PyQt5.QtWidgets import (
    QAction, QApplication, QDialog, QFrame, QHBoxLayout, QInputDialog, QLabel,
    QMainWindow, QMessageBox, QSplitter, QStatusBar, QVBoxLayout, QWidget
)

from .backends import BACKEND_AVAILABLE, BACKEND_NAME, backend_error
from .core.m3u import export_playlist, parse_playlist
from .core.playlist import REPEAT_ALL, REPEAT_OFF, REPEAT_ONE
from .core.storage import (
    SessionStore, Settings, SettingsStore, Settings as SettingsModel, apply_preset
)
from .core.track import AUDIO_FILTER, SUPPORTED_EXTENSIONS, Track, format_duration
from .icons import app_icon, glyph
from .meta import __app_name__, __version__
from .paths import cache_dir
from .player import PlayerService
from .theme import ModernDarkTheme
from .tray import TrayIcon
from .ui.dialogs.about_dialog import AboutDialog
from .ui.dialogs.document_dialog import DocumentDialog
from .ui.dialogs.equalizer_dialog import EqualizerDialog
from .ui.dialogs.file_dialogs import (
    ask_directory, ask_open_file, ask_open_files, ask_save_file
)
from .ui.dialogs.help_dialog import HelpDialog
from .ui.dialogs.settings_dialog import SettingsDialog
from .ui.dialogs.shortcuts_dialog import ShortcutsDialog
from .ui.dialogs.track_dialog import TrackDetailsDialog
from .ui.widgets.buttons import IconButton, make_button
from .ui.widgets.details_panel import DetailsPanel, StatsBar
from .ui.widgets.playlist_panel import PlaylistPanel
from .ui.widgets.transport import TransportBar
from .ui.workers.cover_loader import CoverLoader
from .ui.workers.scan_thread import LibraryScanThread

DEFAULT_SPLITTER_SIZES = [820, 340]
DEFAULT_SIZE = (1180, 760)
MINIMUM_SIZE = (900, 600)
POSITION_SAVE_INTERVAL_MS = 5000
COVER_CACHE_LIMIT = 64
STATUS_TIMEOUT_MS = 4000


class MainWindow(QMainWindow):
    hidden_to_tray = pyqtSignal()

    def __init__(self, start_hidden: bool = False):
        super().__init__()
        self.settings_store = SettingsStore()
        self.settings = self.settings_store.load()
        self.session_store = SessionStore()
        self.controller = PlayerService(self.settings, self)
        self._scan_replace = False
        self.scan_thread: Optional[LibraryScanThread] = None
        self._cover_path = ""
        self._quitting = False
        self._tray_hint_shown = False
        self._shortcut_groups = {}
        self._data_actions = []
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(POSITION_SAVE_INTERVAL_MS)
        self._save_timer.timeout.connect(self.save_session)
        self._watchdog = None
        self.cover_loader = CoverLoader(self)
        self.cover_loader.set_enabled(self.settings.show_cover_art)
        self.cover_loader.cover_ready.connect(self._on_cover_ready)
        self._build_window()
        self._build_tray()
        self._build_menu()
        self._connect_controller()
        self._restore_session()
        self._refresh_playlists()
        self._restore_layout()
        self._update_actions()
        self._start_hidden = start_hidden

    def start_watchdog(self, timeout: float = 5.0):
        from . import diagnostics

        if self._watchdog is not None:
            return self._watchdog
        self._watchdog = diagnostics.start(timeout=timeout)
        self._watchdog_timer = QTimer(self)
        self._watchdog_timer.setInterval(250)
        self._watchdog_timer.timeout.connect(self._watchdog.beat)
        self._watchdog_timer.start()
        return self._watchdog

    def _build_window(self):
        self.setWindowTitle(__app_name__)
        self.setWindowIcon(app_icon())
        self.setMinimumSize(QSize(*MINIMUM_SIZE))
        self.resize(QSize(*DEFAULT_SIZE))

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 12, 12, 8)
        layout.setSpacing(10)

        self.header = self._create_header()
        layout.addWidget(self.header)

        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(10)

        self.playlist_panel = PlaylistPanel()
        self.playlist_panel.play_requested.connect(self._on_play_requested)
        self.playlist_panel.remove_requested.connect(self._on_remove_from_playlist)
        self.playlist_panel.move_requested.connect(self.controller.move_entry)
        self.playlist_panel.clear_requested.connect(self._clear_playlist)
        self.playlist_panel.save_requested.connect(self.save_playlist)
        self.playlist_panel.open_requested.connect(self.load_playlist)
        self.playlist_panel.add_folder_requested.connect(self.add_folder)
        self.playlist_panel.add_files_requested.connect(self.add_files)
        self.playlist_panel.new_playlist_requested.connect(self.new_playlist)
        self.playlist_panel.rename_playlist_requested.connect(self.rename_playlist)
        self.playlist_panel.delete_playlist_requested.connect(self.delete_playlist)
        self.playlist_panel.playlist_selected.connect(self._on_playlist_selected)
        self.playlist_panel.details_requested.connect(self.show_track_details)
        self.playlist_panel.reveal_requested.connect(self._on_reveal_tracks)
        self.playlist_panel.selection_changed.connect(self._on_selection_changed)
        self.splitter.addWidget(self.playlist_panel)

        self.details_panel = DetailsPanel()
        self.details_panel.play_requested.connect(self._play_single)
        self.details_panel.play_pause_requested.connect(self.toggle_playback)
        self.details_panel.play_next_requested.connect(
            lambda track: self._on_play_next([track]) if track else None)
        self.details_panel.enqueue_requested.connect(
            lambda track: self._on_play_next([track]) if track else None)
        self.details_panel.reveal_requested.connect(
            lambda track: self._on_reveal_tracks([track]) if track else None)
        self.details_panel.remove_requested.connect(
            lambda track: self._on_remove_from_playlist([track]) if track else None)
        self.details_panel.copy_path_requested.connect(self._copy_path)
        self.splitter.addWidget(self.details_panel)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.setSizes(DEFAULT_SPLITTER_SIZES)
        layout.addWidget(self.splitter, 1)

        self.transport = TransportBar()
        self.transport.play_pause_requested.connect(self.toggle_playback)
        self.transport.previous_requested.connect(self.previous_track)
        self.transport.next_requested.connect(self.next_track)
        self.transport.stop_requested.connect(self.stop_playback)
        self.transport.seek_requested.connect(self._on_seek)
        self.transport.seek_finished.connect(self._on_seek_finished)
        self.transport.volume_changed.connect(self.set_volume)
        self.transport.mute_toggled.connect(self.toggle_mute)
        self.transport.shuffle_toggled.connect(self.controller.toggle_shuffle)
        self.transport.repeat_requested.connect(self.controller.cycle_repeat_mode)
        
        layout.addWidget(self.transport)

        self._create_status_bar()

    def _create_header(self) -> QWidget:
        frame = QFrame()
        frame.setObjectName("card")

        layout = QHBoxLayout(frame)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(12)

        titles = QVBoxLayout()
        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(2)

        title = QLabel(__app_name__)
        title.setObjectName("titleLabel")
        subtitle = QLabel(f"Version {__version__}  |  Playlist player")
        subtitle.setObjectName("subtitleLabel")
        titles.addWidget(title)
        titles.addWidget(subtitle)

        layout.addLayout(titles)
        layout.addStretch()


        self.backend_label = QLabel(
            f"Backend: {BACKEND_NAME}" if BACKEND_AVAILABLE
            else "Audio backend unavailable"
        )
        self.backend_label.setObjectName("hintLabel")
        self.backend_label.setToolTip(
            BACKEND_NAME if BACKEND_AVAILABLE else backend_error()
        )
        layout.addWidget(self.backend_label)

        return frame

    def _create_status_bar(self):
        self.status_bar = QStatusBar()
        self.status_bar.setSizeGripEnabled(True)
        self.setStatusBar(self.status_bar)

        self.status_message = QLabel("Ready")
        self.status_bar.addWidget(self.status_message, 1)

        self.progress_label = QLabel("")
        self.progress_label.setObjectName("hintLabel")
        self.status_bar.addPermanentWidget(self.progress_label)

        self.stats_bar = StatsBar()
        self.status_bar.addPermanentWidget(self.stats_bar)

    def _build_tray(self):
        self.tray = TrayIcon(self.settings, self)
        self.tray.show_requested.connect(self.show_and_raise)
        self.tray.play_pause_requested.connect(self.toggle_playback)
        self.tray.stop_requested.connect(self.stop_playback)
        self.tray.previous_requested.connect(self.previous_track)
        self.tray.next_requested.connect(self.next_track)
        self.tray.shuffle_requested.connect(self.controller.toggle_shuffle)
        self.tray.repeat_requested.connect(self.controller.cycle_repeat_mode)
        self.tray.mute_requested.connect(self.toggle_mute)
        self.tray.volume_changed.connect(self.set_volume)
        self.tray.library_requested.connect(self.open_current_folder)
        self.tray.settings_requested.connect(self.open_settings)
        self.tray.equalizer_requested.connect(self.open_equalizer)
        self.tray.about_requested.connect(self.show_about)
        self.tray.quit_requested.connect(self.quit_application)

    def _build_menu(self):
        menubar = self.menuBar()

        file_menu = menubar.addMenu("&File")
        self._add_action(file_menu, "File", "&Add Folder...", "Ctrl+O", self.add_folder)
        self._add_action(file_menu, "File", "Add &Files...", "Ctrl+Shift+O",
                         self.add_files)
        file_menu.addSeparator()
        self._add_action(file_menu, "File", "&New Playlist", "Ctrl+N",
                         self.new_playlist)
        self._add_action(file_menu, "File", "&Clear Playlist", "Ctrl+Shift+C",
                         self._clear_playlist)
        self._add_action(file_menu, "File", "Remove &Missing Tracks", None,
                         self.remove_missing)
        file_menu.addSeparator()
        self._add_action(file_menu, "File", "&Save Playlist...", "Ctrl+Shift+S",
                         self.save_playlist)
        self._add_action(file_menu, "File", "&Load Playlist...", "Ctrl+Shift+L",
                         self.load_playlist)
        file_menu.addSeparator()
        self._add_action(file_menu, "File", "&Reset Application...", None,
                         self.reset_application)
        self._add_action(file_menu, "File", "&Settings", "Ctrl+,", self.open_settings)
        file_menu.addSeparator()
        self._add_action(file_menu, "File", "E&xit", "Ctrl+Q", self.quit_application)

        edit_menu = menubar.addMenu("&Edit")
        self._add_action(edit_menu, "Edit", "&Focus Search", "Ctrl+F",
                         lambda: self.playlist_panel.focus_search())
        self._add_action(edit_menu, "Edit", "Select &All Tracks", "Ctrl+A",
                         lambda: self.playlist_panel.select_all_rows())
        self._add_action(edit_menu, "Edit", "&Clear Selection", "Ctrl+Shift+A",
                         lambda: self.playlist_panel.clear_selection())
        edit_menu.addSeparator()
        self._add_action(edit_menu, "Edit", "Remove Selected from Playlist",
                         "Delete", lambda: self._on_remove_from_playlist(
                             self.playlist_panel.selected_tracks()))

        playback_menu = menubar.addMenu("&Playback")
        self._add_action(playback_menu, "Playback", "&Play / Pause", "Space",
                         self.toggle_playback)
        self._add_action(playback_menu, "Playback", "&Stop", "Ctrl+S",
                         self.stop_playback)
        self._add_action(playback_menu, "Playback", "P&revious", "Ctrl+Left",
                         self.previous_track)
        self._add_action(playback_menu, "Playback", "&Next", "Ctrl+Right",
                         self.next_track)
        playback_menu.addSeparator()
        self._add_action(playback_menu, "Playback", "Seek &Backward 5 s", "Left",
                         lambda: self.controller.seek_relative(-5.0))
        self._add_action(playback_menu, "Playback", "Seek &Forward 5 s", "Right",
                         lambda: self.controller.seek_relative(5.0))
        self._add_action(playback_menu, "Playback", "Seek Backward 30 s", "Shift+Left",
                         lambda: self.controller.seek_relative(-30.0))
        self._add_action(playback_menu, "Playback", "Seek Forward 30 s", "Shift+Right",
                         lambda: self.controller.seek_relative(30.0))
        playback_menu.addSeparator()
        self._add_action(playback_menu, "Playback", "&Shuffle", "S",
                         self.controller.toggle_shuffle)
        self._add_action(playback_menu, "Playback", "&Repeat", "R",
                         self.controller.cycle_repeat_mode)
        playback_menu.addSeparator()
        self._add_action(playback_menu, "Playback", "&Mute", "Ctrl+M", self.toggle_mute)
        self._add_action(playback_menu, "Playback", "Volume &Up", "Ctrl+Up",
                         lambda: self.controller.change_volume(5))
        self._add_action(playback_menu, "Playback", "Volume &Down", "Ctrl+Down",
                         lambda: self.controller.change_volume(-5))
        playback_menu.addSeparator()
        self._add_action(playback_menu, "Playback", "&Equalizer", "Ctrl+E",
                         self.open_equalizer)
        self._add_action(playback_menu, "Playback", "Playback S&peed Up", "Ctrl+]",
                         lambda: self.controller.set_speed(
                             self.controller.speed + 0.1))
        self._add_action(playback_menu, "Playback", "Playback Speed Do&wn", "Ctrl+[",
                         lambda: self.controller.set_speed(
                             self.controller.speed - 0.1))
        self._add_action(playback_menu, "Playback", "Reset Playback Speed", "Ctrl+\\",
                         lambda: self.controller.set_speed(1.0))

        view_menu = menubar.addMenu("&View")
        self.header_action = self._add_action(
            view_menu, "View", "Header &Bar", "Ctrl+H", self.toggle_header,
            checkable=True, checked=True
        )
        self.details_action = self._add_action(
            view_menu, "View", "&Details Panel", "Ctrl+D", self.toggle_details,
            checkable=True, checked=True
        )
        self.stats_action = self._add_action(
            view_menu, "View", "&Statistics Bar", "Ctrl+B", self.toggle_stats,
            checkable=True, checked=True
        )
        view_menu.addSeparator()
        self._add_action(view_menu, "View", "&Reset Layout", None, self.reset_layout)

        playlist_menu = menubar.addMenu("&Playlist")
        self._add_action(playlist_menu, "Playlist", "&Play Selected", "Return",
                         lambda: self._play_selection())
        self._add_action(playlist_menu, "Playlist", "Play &Next Selected", "Ctrl+Return",
                         lambda: self._on_play_next(self.playlist_panel.selected_tracks()))
        playlist_menu.addSeparator()
        self._add_action(playlist_menu, "Playlist", "&New Playlist", "Ctrl+N",
                         self.new_playlist)
        self._add_action(playlist_menu, "Playlist", "&Rename Playlist", "F2",
                         self.rename_playlist)
        self._add_action(playlist_menu, "Playlist", "&Delete Playlist", None,
                         self.delete_playlist)
        playlist_menu.addSeparator()
        self._add_action(playlist_menu, "Playlist", "Remove Selected", "Delete",
                         lambda: self._on_remove_from_playlist(
                             self.playlist_panel.selected_tracks()))
        self._add_action(playlist_menu, "Playlist", "&Clear Playlist", "Ctrl+Shift+C",
                         self._clear_playlist)
        self._add_action(playlist_menu, "Playlist", "Remove Duplicates", None,
                         self._dedupe_playlist)
        playlist_menu.addSeparator()
        self._add_action(playlist_menu, "Playlist", "Show in File Manager", "Ctrl+R",
                         lambda: self._on_reveal_tracks(
                             self.playlist_panel.selected_tracks()))

        help_menu = menubar.addMenu("&Help")
        self._add_action(help_menu, "Help", "&Help", "F1", self.show_help)
        self._add_action(help_menu, "Help", "&Keyboard Shortcuts", "Ctrl+/",
                         self.show_shortcuts)
        help_menu.addSeparator()
        self._add_action(help_menu, "Help", "&About", "Ctrl+Alt+A", self.show_about)

    def _add_action(self, menu, group: str, text: str, shortcut, handler,
                    checkable: bool = False, checked: bool = False,
                    tooltip: str = None, data_action: bool = False) -> QAction:
        action = QAction(text, self)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
            action.setShortcutContext(Qt.WindowShortcut)
        if checkable:
            action.setCheckable(True)
            action.setChecked(checked)
        if tooltip:
            action.setToolTip(tooltip)
        if handler is not None:
            action.triggered.connect(handler)
        menu.addAction(action)
        self.addAction(action)
        if data_action:
            self._data_actions.append(action)
        if shortcut:
            self._shortcut_groups.setdefault(group, []).append(
                (shortcut, text.replace("&", ""))
            )
        return action

    def _connect_controller(self):
        self.controller.state_changed.connect(self._on_state_changed)
        self.controller.track_changed.connect(self._on_track_changed)
        self.controller.position_changed.connect(self._on_position_changed)
        self.controller.duration_changed.connect(self._on_duration_changed)
        self.controller.playlist_changed.connect(self._refresh_playlist)
        self.controller.volume_changed.connect(self._on_volume_changed)
        self.controller.muted_changed.connect(self._on_muted_changed)
        self.controller.repeat_changed.connect(self._on_repeat_changed)
        self.controller.shuffle_changed.connect(self._on_shuffle_changed)
        self.controller.error_occurred.connect(self._on_error)
        self.controller.message.connect(self._set_status)
        self.transport.set_playlist_controls(not self.controller.playlist.is_empty())

        self.controller.set_volume(self.settings.volume)
        self.transport.set_volume(self.settings.volume, self.settings.muted)
        self.transport.set_shuffle(self.settings.shuffle)
        self.transport.set_repeat(self.settings.repeat_mode)
        self.tray.set_volume(self.settings.volume, self.settings.muted)
        self.tray.set_shuffle(self.settings.shuffle)
        self.tray.set_repeat(self.settings.repeat_mode)

    def _restore_session(self):
        payload = self.session_store.load()
        if payload:
            restored = self.controller.restore_playlists(payload)
            volume = payload.get("volume")
            if isinstance(volume, int):
                self.controller.set_volume(volume)
                self.transport.set_volume(self.controller.volume, self.controller.muted)
                self.tray.set_volume(self.controller.volume, self.controller.muted)
            if restored:
                tracks = self.controller.playlist.tracks()
                current = payload.get("current")
                position = payload.get("position")
                start = float(position) if isinstance(position, (int, float)) \
                    and position > 0 else 0.0
                if tracks:
                    self.controller.restore(
                        tracks,
                        current=current if isinstance(current, str) else "",
                        position=start,
                        autoplay=False,
                    )
        self._refresh_playlists()
        self.transport.set_repeat(self.controller.repeat_mode)
        self.transport.set_shuffle(self.controller.shuffle)
        self.tray.set_repeat(self.controller.repeat_mode)
        self.tray.set_shuffle(self.controller.shuffle)

    def _restore_layout(self):
        geometry = self.settings.window_geometry
        if geometry:
            try:
                self.restoreGeometry(QByteArray.fromBase64(geometry.encode("ascii")))
            except (ValueError, TypeError):
                self.resize(QSize(*DEFAULT_SIZE))
        else:
            self._center_on_screen()
        sizes = self.settings.splitter_sizes or DEFAULT_SPLITTER_SIZES
        self.splitter.setSizes(sizes)
        for action, widget, visible in (
                (self.header_action, self.header, self.settings.header_visible),
                (self.details_action, self.details_panel, self.settings.details_visible),
                (self.stats_action, self.stats_bar, self.settings.stats_visible)):
            action.setChecked(bool(visible))
            widget.setVisible(bool(visible))

    def _center_on_screen(self):
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        available = screen.availableGeometry()
        frame = self.frameGeometry()
        frame.moveCenter(available.center())
        self.move(frame.topLeft())

    def _refresh_playlists(self):
        playlists = self.controller.playlists
        self.playlist_panel.set_playlists(playlists.names(), playlists.active_name)
        self._refresh_playlist()

    def _refresh_playlist(self):
        playlist = self.controller.playlist
        current = self.controller.current_track
        self.playlist_panel.set_tracks(playlist.tracks(),
                                       current.path if current else "")
        self._update_stats()
        self.tray.set_playback_enabled(not playlist.is_empty())
        self._update_actions()
        self._refresh_transport()

    def _update_stats(self):
        playlist = self.controller.playlist
        albums = {track.display_album for track in playlist}
        artists = {track.display_artist for track in playlist}
        self.stats_bar.set_stats(
            len(playlist), len(albums) if len(playlist) else 0,
            len(artists) if len(playlist) else 0,
            playlist.total_duration(), len(playlist)
        )

    def _update_actions(self):
        has_tracks = not self.controller.playlist.is_empty()
        busy = self.scan_thread is not None
        for action in self._data_actions:
            action.setEnabled(has_tracks or busy)

    def _set_status(self, message: str, timeout: int = 0):
        self.status_message.setText(message)
        if timeout:
            QTimer.singleShot(timeout, lambda: self.status_message.setText("Ready"))

    def _on_playlist_selected(self, name: str):
        if not name or name == self.controller.playlists.active_name:
            return
        self.controller.activate_playlist(name)
        self._refresh_playlists()
        self._set_status(f"Playlist: {name}")

    def new_playlist(self):
        name, accepted = QInputDialog.getText(
            self, "New Playlist", "Name:", text=self.controller.playlists.suggest_name()
        )
        if not accepted:
            return
        title = self.controller.create_playlist(name.strip() or "Playlist")
        self._refresh_playlists()
        self._set_status(f"Playlist created: {title}")

    def rename_playlist(self):
        current = self.controller.playlists.active_name
        if not current:
            return
        name, accepted = QInputDialog.getText(
            self, "Rename Playlist", "Name:", text=current
        )
        if not accepted:
            return
        target = name.strip()
        if not target or target == current:
            return
        if not self.controller.rename_playlist(current, target):
            QMessageBox.warning(self, "Rename Playlist",
                                f"A playlist named {target} already exists.")
            return
        self._refresh_playlists()
        self._set_status(f"Playlist renamed: {target}")

    def delete_playlist(self):
        current = self.controller.playlists.active_name
        if not current:
            return
        if len(self.controller.playlists) <= 1:
            QMessageBox.information(self, "Delete Playlist",
                                    "The last playlist cannot be deleted. Clear it instead.")
            return
        reply = QMessageBox.question(
            self, "Delete Playlist",
            f"Delete the playlist {current}?\n\n"
            "The files stay on the disk.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        if self.controller.delete_playlist(current):
            self._refresh_playlists()
            self._set_status(f"Playlist deleted: {current}")

    def reset_application(self):
        reply = QMessageBox.question(
            self, "Reset Application",
            "Remove every playlist, every track and every folder from the player?\n\n"
            "The audio files stay on the disk. Settings are reset to the defaults.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        self._stop_scan()
        self.controller.reset_all()
        self.session_store.clear()
        self.settings = SettingsStore().load()
        self.settings.folders = []
        self.settings.volume = 80
        self.settings.muted = False
        self.settings.repeat_mode = self.controller.repeat_mode
        self.settings.shuffle = False
        self.controller.settings = self.settings
        self.settings_store.save(self.settings)
        self.controller.set_volume(80)
        self.controller.set_muted(False)
        self.controller.set_speed(1.0)
        self.controller.set_repeat_mode(self.settings.repeat_mode)
        self.controller.set_shuffle(False)
        self.controller.set_equalizer_gains(self.settings.equalizer_gains)
        self.controller.set_equalizer_enabled(False)
        self.transport.set_volume(80, False)
        self.transport.set_shuffle(False)
        self.transport.set_repeat(self.settings.repeat_mode)
        self.tray.set_volume(80, False)
        self.tray.set_shuffle(False)
        self.tray.set_repeat(self.settings.repeat_mode)
        self._refresh_playlists()
        self.details_panel.clear()
        self.transport.set_track(None)
        self.transport.clear_position()
        self._set_status("The player is reset")

    def add_folder(self):
        folder = ask_directory(self, "Add Music Folder", str(Path.home()))
        if not folder:
            return
        self.add_folder_path(folder)

    def add_folder_path(self, folder: str, replace: bool = None):
        if not folder:
            return
        if not os.path.isdir(folder):
            self._set_status(f"Not a folder: {folder}")
            return
        if replace is None:
            replace = self._ask_folder_mode()
            if replace is None:
                return
        self._start_scan([folder], replace=replace)

    def _ask_folder_mode(self) -> Optional[bool]:
        if self.controller.playlist.is_empty():
            return False
        box = QMessageBox(self)
        box.setWindowTitle("Add Folder")
        box.setIcon(QMessageBox.Question)
        box.setText("The playlist already has tracks.")
        box.setInformativeText(
            "Append the scanned tracks to the playlist or replace its contents?"
        )
        append_button = box.addButton("Append", QMessageBox.AcceptRole)
        replace_button = box.addButton("Replace", QMessageBox.DestructiveRole)
        box.addButton("Cancel", QMessageBox.RejectRole)
        box.setDefaultButton(append_button)
        box.exec_()
        clicked = box.clickedButton()
        if clicked is append_button:
            return False
        if clicked is replace_button:
            return True
        return None

    def add_files(self):
        patterns = " ".join(f"*{ext}" for ext in sorted(SUPPORTED_EXTENSIONS))
        paths = ask_open_files(
            self, "Add Audio Files", str(Path.home()),
            f"Audio files ({patterns});;All files (*)"
        )
        if not paths:
            return
        self._start_scan(list(paths))

    def _start_scan(self, sources, replace: bool = False):
        if self.scan_thread is not None and self.scan_thread.isRunning():
            self._set_status("A scan is already running")
            return
        self._scan_replace = bool(replace)
        self.progress_label.setText("Scanning: 0 files")
        self.playlist_panel.set_busy(True)
        self.scan_thread = LibraryScanThread(
            sources, recursive=self.settings.library_recursive, parent=self
        )
        self.scan_thread.progress.connect(self._on_scan_progress)
        self.scan_thread.completed.connect(self._on_scan_completed)
        self.scan_thread.failed.connect(self._on_scan_failed)
        self.scan_thread.finished.connect(self._on_scan_thread_finished)
        self.scan_thread.start()
        self._set_status("Scanning for audio files...")

    def _on_scan_progress(self, done: int, total: int, path: str):
        self.progress_label.setText(f"Scanning: {done} / {total}")
        self.status_message.setText(f"Reading {Path(path).name}")

    def _on_scan_completed(self, tracks: List[Track]):
        replace = getattr(self, "_scan_replace", False)
        if replace:
            known = set()
        else:
            known = {track.path for track in self.controller.playlist}
        fresh = [track for track in tracks if track.path not in known]
        if replace:
            self.controller.set_playlist(fresh, 0)
            self._refresh_playlist()
            self._set_status(f"Playlist replaced: {len(fresh)} tracks")
            return
        if fresh:
            self.controller.add_tracks(fresh)
        self._refresh_playlist()
        self._set_status(
            f"Scan finished: {len(tracks)} files, {len(fresh)} added to the playlist")

    def _on_scan_failed(self, message: str):
        QMessageBox.warning(self, "Scan", message)
        self._set_status("Scan failed")

    def _on_scan_thread_finished(self):
        self.progress_label.setText("")
        self.playlist_panel.set_busy(False)
        thread = self.scan_thread
        self.scan_thread = None
        if thread is not None:
            thread.deleteLater()
        self._update_actions()

    def remove_missing(self):
        playlist = self.controller.playlist
        rows = [index for index, track in enumerate(playlist.tracks())
                if not os.path.isfile(track.path)]
        if not rows:
            QMessageBox.information(self, "Missing Tracks",
                                    "Every track in the playlist still exists.")
            return
        reply = QMessageBox.question(
            self, "Remove Missing Tracks",
            f"Remove {len(rows)} tracks whose files no longer exist from the playlist?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        for row in sorted(rows, reverse=True):
            self.controller.remove_at(row)
        self._set_status(f"Removed {len(rows)} missing tracks")

    def _on_selection_changed(self, track, row: int):
        if track is None:
            current = self.controller.current_track
            if current is not None:
                self.details_panel.set_track(current, self._cover_for(current))
                self.details_panel.set_playback_state(
                    self.controller.state == "playing", current.path)
            else:
                self.details_panel.clear()
            return
        self.details_panel.set_track(track, self._cover_for(track))
        self.details_panel.set_playback_state(
            self.controller.state == "playing",
            self.controller.current_track.path if self.controller.current_track else "")

    def _cover_for(self, track) -> Optional[QPixmap]:
        if track is None or not self.settings.show_cover_art:
            return None
        cached = self.cover_loader.cached(track.path)
        if cached is not None:
            return cached
        if self.cover_loader.has_entry(track.path):
            return None
        self.cover_loader.request(track.path)
        return None

    def _on_cover_ready(self, path: str, pixmap):
        current = self.controller.current_track
        selected = self.details_panel.track
        if self._cover_path and self._cover_path == path:
            self.transport.set_cover(pixmap)
        if selected is not None and selected.path == path:
            self.details_panel.set_track(selected, pixmap)
        if current is not None and current.path == path:
            self.transport.set_cover(pixmap)

    def _on_play_requested(self, tracks, index: int):
        if not tracks:
            return
        self.controller.set_playlist(tracks, index, activate=True)

    def _play_selection(self):
        tracks = self.playlist_panel.visible_tracks()
        selection = self.playlist_panel.selected_tracks()
        if not selection:
            return
        track = selection[0]
        index = tracks.index(track) if track in tracks else 0
        self._on_play_requested(tracks, index)

    def _play_single(self, track):
        if track is None:
            return
        tracks = self.playlist_panel.visible_tracks() or [track]
        index = tracks.index(track) if track in tracks else 0
        self._on_play_requested(tracks, index)

    def _on_play_next(self, tracks):
        if not tracks:
            return
        items = list(tracks)
        self.controller.insert_next(items)
        label = items[0].display_title if len(items) == 1 else f"{len(items)} tracks"
        self._set_status(f"Plays next: {label}", STATUS_TIMEOUT_MS)

    def _on_remove_from_playlist(self, tracks):
        if not tracks:
            return
        paths = {track.path for track in tracks}
        playlist = self.controller.playlist
        rows = [index for index, track in enumerate(playlist.tracks())
                if track.path in paths]
        if not rows:
            self._set_status("The selection is not in the playlist")
            return
        for row in sorted(rows, reverse=True):
            self.controller.remove_at(row)
        self._set_status(f"Removed {len(rows)} tracks from the playlist")

    def _on_enqueue(self, tracks):
        if not tracks:
            return
        items = list(tracks)
        self.controller.add_tracks(items)
        label = items[0].display_title if len(items) == 1 else f"{len(items)} tracks"
        self._set_status(f"Added to playlist: {label}", STATUS_TIMEOUT_MS)

    def _on_reveal_tracks(self, tracks):
        if not tracks:
            return
        self._open_path(Path(tracks[0].path).parent)

    def _copy_path(self, path: str):
        if not path:
            return
        QApplication.clipboard().setText(path)
        self._set_status("File path copied to the clipboard", STATUS_TIMEOUT_MS)

    def _clear_playlist(self):
        if self.controller.playlist.is_empty():
            return
        reply = QMessageBox.question(
            self, "Clear Playlist", "Remove every track from the playlist and stop playback?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        self.controller.clear_playlist()

    def _dedupe_playlist(self):
        removed = self.controller.remove_duplicates()
        self._set_status(f"Removed {removed} duplicate entries" if removed
                         else "The playlist has no duplicates")

    def toggle_playback(self):
        if self.controller.current_track is None and self.controller.playlist.is_empty():
            self._set_status("Add a folder or files to the playlist to start playback")
            return
        self.controller.play_pause()

    def stop_playback(self):
        self.controller.stop()

    def previous_track(self):
        self.controller.previous_track()

    def next_track(self):
        self.controller.next_track()

    def toggle_mute(self):
        self.controller.toggle_mute()

    def set_volume(self, value: int):
        self.controller.set_volume(value)

    def _on_volume_changed(self, value: int):
        self.transport.set_volume(value, self.controller.muted)
        self.transport.volume.slider.blockSignals(True)
        self.transport.volume.slider.setValue(int(value))
        self.transport.volume.slider.blockSignals(False)
        self.tray.set_volume(value, self.controller.muted)
        self.settings.volume = value

    def _on_muted_changed(self, muted: bool):
        self.transport.set_volume(self.controller.volume, muted)
        self.tray.set_muted(muted)
        self.settings.muted = muted

    def _on_seek(self, seconds: float):
        self.controller.seek(seconds, accurate=False)

    def _on_seek_finished(self, seconds: float):
        self.controller.seek(seconds, accurate=True)

    def _on_state_changed(self, state: str):
        self.transport.set_state(state)
        self._refresh_transport()
        self.tray.set_state(state)
        current = self.controller.current_track
        self.details_panel.set_playback_state(
            state == "playing", current.path if current else "")
        self.tray.set_playback_enabled(not self.controller.playlist.is_empty())

    def _refresh_transport(self):
        playlist = self.controller.playlist
        engine = self.controller.engine
        self.transport.set_playlist_controls(not playlist.is_empty())
        self.transport.set_navigation(engine.has_previous, engine.has_next)
        self.transport.set_playback_active(self.controller.current_track is not None)

    def _on_track_changed(self, track):
        self.transport.set_track(track)
        self._refresh_transport()
        self.tray.set_track(track)
        self.playlist_panel.set_current_path(track.path if track else "")
        cover = self._cover_for(track)
        self.transport.set_cover(cover)
        if track is not None:
            self.details_panel.set_track(track, cover)
            self.details_panel.set_playback_state(
                self.controller.state == "playing", track.path)
            self._cover_path = track.path
        else:
            self._cover_path = ""

    def _on_position_changed(self, position: float, duration: float):
        self.transport.set_position(position, duration)
        if self._save_timer.isActive() is False:
            self._save_timer.start()
        if self.isVisible():
            track = self.controller.current_track
            if track is not None and duration > 0:
                self.tray.set_track(track, position, duration)

    def _on_duration_changed(self, duration: float):
        if duration > 0:
            self.transport.set_duration(duration)

    def _on_repeat_changed(self, mode: str):
        self.transport.set_repeat(mode)
        self.tray.set_repeat(mode)
        self.settings.repeat_mode = mode

    def _on_shuffle_changed(self, enabled: bool):
        self.transport.set_shuffle(enabled)
        self.tray.set_shuffle(enabled)
        self.settings.shuffle = enabled

    def _on_error(self, message: str):
        self.status_message.setText(f"Playback error: {message}")

    def toggle_header(self, visible: bool):
        self.header.setVisible(visible)

    def toggle_details(self, visible: bool):
        self.details_panel.setVisible(visible)
        if not visible:
            self.details_panel.clear()

    def toggle_stats(self, visible: bool):
        self.stats_bar.setVisible(visible)

    def reset_layout(self):
        for action, widget in ((self.header_action, self.header),
                               (self.details_action, self.details_panel),
                               (self.stats_action, self.stats_bar)):
            action.setChecked(True)
            widget.setVisible(True)
        self.splitter.setSizes(DEFAULT_SPLITTER_SIZES)

    def open_current_folder(self):
        track = self.controller.current_track
        if track is not None and os.path.isfile(track.path):
            self._open_path(Path(track.path).parent)
            return
        selected = self.playlist_panel.selected_tracks()
        if selected:
            self._open_path(Path(selected[0].path).parent)
            return
        if not self._open_path(Path.home()):
            self._set_status("No file manager found. Install thunar, nautilus or dolphin.")

    def _open_path(self, path) -> bool:
        target = Path(path)
        if not target.exists():
            self._set_status(f"Path does not exist: {target}")
            return False
        text = str(target)
        candidates = []
        for opener in ("thunar", "nautilus", "dolphin", "nemo", "caja", "pcmanfm", "npc"):
            candidates.append((opener, [text]))
        candidates.append(("xdg-open", [text]))
        for command, arguments in candidates:
            if shutil.which(command) is None:
                continue
            try:
                subprocess.Popen(
                    [command] + arguments,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                    start_new_session=True,
                )
            except (OSError, ValueError):
                continue
            return True
        self._set_status(
            "No file manager found. Install thunar, nautilus, dolphin or pcmanfm."
        )
        return False

    def save_playlist(self):
        tracks = self.controller.playlist.tracks()
        if not tracks:
            QMessageBox.information(self, "Save Playlist", "The playlist is empty.")
            return
        suggested = str(Path.home() / "smart-audio-player.m3u8")
        path = ask_save_file(self, "Save Playlist", suggested,
                             "M3U8 playlist (*.m3u8)")
        if not path:
            return
        if export_playlist(path, tracks):
            self._set_status(f"Playlist written: {path}")
        else:
            QMessageBox.warning(self, "Save Playlist",
                               "The playlist file could not be written.")

    def load_playlist(self):
        path = ask_open_file(
            self, "Load Playlist", str(Path.home()),
            "Playlists (*.m3u8 *.m3u);;All files (*)"
        )
        if not path:
            return
        paths = parse_playlist(path)
        tracks = []
        missing = 0
        for item in paths:
            if not os.path.isfile(item):
                missing += 1
                continue
            tracks.append(Track.from_path(item))
        if not tracks:
            QMessageBox.warning(self, "Load Playlist",
                               "The playlist does not contain readable tracks.")
            return
        self.controller.set_playlist(tracks, 0, activate=True)
        message = f"Playlist loaded: {len(tracks)} tracks"
        if missing:
            message += f", {missing} missing"
        self._set_status(message)

    def open_settings(self):
        dialog = SettingsDialog(self.settings, self)
        dialog.settings_applied.connect(self._apply_settings)
        dialog.exec_()

    def _apply_settings(self, settings: SettingsModel):
        self.settings = settings
        self.controller.settings = settings
        self.settings_store.save(self.settings)
        self.controller.set_repeat_mode(settings.repeat_mode)
        self.controller.set_shuffle(settings.shuffle)
        self.controller.set_volume(settings.volume)
        self.controller.set_muted(settings.muted)
        self.controller.set_speed(settings.speed)
        self.controller.set_equalizer_gains(settings.equalizer_gains)
        self.controller.set_equalizer_enabled(settings.equalizer_enabled)
        self.transport.set_volume(settings.volume, settings.muted)
        self.cover_loader.set_enabled(self.settings.show_cover_art)
        self.cover_loader.clear()
        self.tray.set_playback_enabled(not self.controller.playlist.is_empty())
        self._set_status("Settings saved")

    def open_equalizer(self):
        if not self.controller.equalizer_available:
            self._set_status(
                "The GStreamer equalizer-10bands element is not available",
                STATUS_TIMEOUT_MS,
            )
        original_gains = dict(self.settings.equalizer_gains)
        original_enabled = self.settings.equalizer_enabled
        dialog = EqualizerDialog(self.settings, self)

        def preview(band: str, value: float):
            if not self.controller.equalizer_enabled:
                self.controller.set_equalizer_enabled(True)
            self.controller.set_equalizer_gain(band, value)

        def restore():
            self.controller.set_equalizer_gains(original_gains)
            self.controller.set_equalizer_enabled(original_enabled)
            self.settings_store.save(self.settings)

        dialog.preview_changed.connect(preview)
        dialog.settings_applied.connect(self._on_equalizer_applied)
        dialog.rejected.connect(restore)
        dialog.exec_()
        dialog.deleteLater()

    def _on_equalizer_applied(self, gains: dict, enabled: bool):
        self.controller.set_equalizer_gains(gains)
        self.controller.set_equalizer_enabled(enabled)
        self.settings_store.save(self.settings)
        self._set_status("Equalizer changes applied")

    def show_track_details(self, track):
        if track is None:
            return
        TrackDetailsDialog(track, self._cover_for(track), self).exec_()

    def show_help(self):
        HelpDialog(self).exec_()

    def show_shortcuts(self):
        ShortcutsDialog(list(self._shortcut_groups.items()), self).exec_()

    def show_about(self):
        AboutDialog(self).exec_()


    def show_and_raise(self):
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def show_initial(self):
        if self._start_hidden or self.settings.start_minimized:
            return
        self.show_and_raise()

    def save_session(self):
        payload = self.controller.save_playlists()
        payload["current"] = self.controller.current_track.path \
            if self.controller.current_track else ""
        payload["position"] = self.controller.position()
        payload["volume"] = self.controller.volume
        self.session_store.save(payload)

    def save_state(self):
        self.settings.window_geometry = self.saveGeometry().toBase64().data().decode("ascii")
        self.settings.splitter_sizes = self.splitter.sizes()
        self.settings.header_visible = self.header_action.isChecked()
        self.settings.details_visible = self.details_action.isChecked()
        self.settings.stats_visible = self.stats_action.isChecked()
        self.settings.volume = self.controller.volume
        self.settings.muted = self.controller.muted
        self.settings.repeat_mode = self.controller.repeat_mode
        self.settings.shuffle = self.controller.shuffle
        self.settings.speed = self.controller.speed
        self.settings_store.save(self.settings)
        self.save_session()

    def quit_application(self):
        if self._quitting:
            return
        self._quitting = True
        self._stop_scan()
        self.save_state()
        self.controller.shutdown()
        self.tray.hide()
        self.hide()
        application = QApplication.instance()
        if application is not None:
            application.quit()

    def _stop_scan(self):
        if self.scan_thread is not None and self.scan_thread.isRunning():
            self.scan_thread.stop()
            self.scan_thread.wait(2000)
        self.scan_thread = None

    def closeEvent(self, event):
        self._stop_scan()
        self.save_state()
        if self._quitting or not self.settings.close_to_tray:
            self.controller.shutdown()
            self.tray.hide()
            event.accept()
            application = QApplication.instance()
            if application is not None:
                application.quit()
            return
        event.ignore()
        self.hide()
        self.hidden_to_tray.emit()
        self._tray_hint_shown = True

    def shutdown(self):
        if self._watchdog is not None:
            self._watchdog.stop()
        if hasattr(self, "cover_loader"):
            self.cover_loader.shutdown()
        self._stop_scan()
        self.save_state()
        self.controller.shutdown()
        self.tray.hide()
