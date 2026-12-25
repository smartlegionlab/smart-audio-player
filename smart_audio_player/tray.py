# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from PyQt5.QtCore import QObject, QSize, Qt, pyqtSignal
from PyQt5.QtWidgets import (
    QAction, QMenu, QSystemTrayIcon, QWidget
)

from .core.storage import Settings
from .core.track import format_duration
from .icons import app_icon, state_icon, tray_tooltip
from .meta import __app_name__

STATE_LABELS = {
    "playing": "Playing",
    "paused": "Paused",
    "stopped": "Stopped",
    "error": "Error",
}


class TrayIcon(QObject):
    show_requested = pyqtSignal()
    play_pause_requested = pyqtSignal()
    stop_requested = pyqtSignal()
    previous_requested = pyqtSignal()
    next_requested = pyqtSignal()
    shuffle_requested = pyqtSignal()
    repeat_requested = pyqtSignal()
    mute_requested = pyqtSignal()
    volume_changed = pyqtSignal(int)
    library_requested = pyqtSignal()
    settings_requested = pyqtSignal()
    equalizer_requested = pyqtSignal()
    about_requested = pyqtSignal()
    quit_requested = pyqtSignal()

    def __init__(self, settings: Settings, parent: QWidget = None):
        super().__init__(parent)
        self._settings = settings
        self._tray = QSystemTrayIcon(state_icon("stopped"), parent)
        self._tray.setToolTip(__app_name__)
        self._state = "stopped"
        self._volume = settings.volume
        self._muted = settings.muted
        self._shuffle = settings.shuffle
        self._repeat = settings.repeat_mode
        self._track_path = ""
        self._message_shown = False
        self._build_menu()
        self._tray.activated.connect(self._on_activated)

    def _build_menu(self):
        menu = QMenu()
        menu.setToolTipsVisible(True)

        self._title_action = menu.addAction(__app_name__)
        self._title_action.setEnabled(False)

        self._track_action = menu.addAction("Nothing is playing")
        self._track_action.setEnabled(False)

        self._state_action = menu.addAction("Stopped")
        self._state_action.setEnabled(False)

        menu.addSeparator()

        self._play_action = menu.addAction("Play")
        self._play_action.triggered.connect(self.play_pause_requested.emit)

        self._previous_action = menu.addAction("Previous")
        self._previous_action.triggered.connect(self.previous_requested.emit)

        self._next_action = menu.addAction("Next")
        self._next_action.triggered.connect(self.next_requested.emit)

        self._stop_action = menu.addAction("Stop")
        self._stop_action.triggered.connect(self.stop_requested.emit)

        menu.addSeparator()

        self._shuffle_action = menu.addAction("Shuffle")
        self._shuffle_action.setCheckable(True)
        self._shuffle_action.triggered.connect(self.shuffle_requested.emit)

        self._repeat_action = menu.addAction("Repeat")
        self._repeat_action.setCheckable(True)
        self._repeat_action.triggered.connect(self.repeat_requested.emit)

        self._mute_action = menu.addAction("Mute")
        self._mute_action.setCheckable(True)
        self._mute_action.triggered.connect(self.mute_requested.emit)

        volume_menu = menu.addMenu("Volume")
        self._volume_actions = []
        for level in (0, 25, 50, 75, 100):
            action = QAction(f"{level}%", volume_menu)
            action.triggered.connect(
                lambda _checked=False, value=level: self.volume_changed.emit(value)
            )
            volume_menu.addAction(action)
            self._volume_actions.append((level, action))

        menu.addSeparator()

        self._show_action = menu.addAction("Show Window")
        self._show_action.triggered.connect(self.show_requested.emit)

        self._library_action = menu.addAction("Open Current Folder")
        self._library_action.triggered.connect(self.library_requested.emit)

        self._equalizer_action = menu.addAction("Equalizer")
        self._equalizer_action.triggered.connect(self.equalizer_requested.emit)

        self._settings_action = menu.addAction("Settings")
        self._settings_action.triggered.connect(self.settings_requested.emit)

        self._about_action = menu.addAction("About")
        self._about_action.triggered.connect(self.about_requested.emit)

        menu.addSeparator()

        self._quit_action = menu.addAction("Exit")
        self._quit_action.triggered.connect(self.quit_requested.emit)

        self._menu = menu
        self._tray.setContextMenu(menu)
        self._refresh_volume_menu()

    def _refresh_volume_menu(self):
        for level, action in self._volume_actions:
            action.setCheckable(True)
            action.setChecked(abs(level - self._volume) < 13)

    def _on_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.show_requested.emit()

    def show(self):
        self._tray.show()

    def hide(self):
        self._tray.hide()

    def is_visible(self) -> bool:
        return self._tray.isVisible()

    def tray(self) -> QSystemTrayIcon:
        return self._tray

    def set_state(self, state: str):
        state = state if state in STATE_LABELS else "stopped"
        if state == self._state:
            return
        self._state = state
        if self._settings.tray_icon_state:
            self._tray.setIcon(state_icon(state))
        labels = {
            "playing": "Pause",
            "paused": "Play",
            "stopped": "Play",
            "error": "Play",
        }
        self._play_action.setText(labels.get(state, "Play"))
        self._state_action.setText(STATE_LABELS.get(state, "Stopped"))

    def set_track(self, track, position: float = 0.0, duration: float = 0.0):
        if track is None:
            self._track_path = ""
            self._track_action.setText("Nothing is playing")
            self._tray.setToolTip(tray_tooltip(""))
            return
        text = f"{track.display_artist} - {track.display_title}"
        changed = track.path != self._track_path
        self._track_path = track.path
        timeline = ""
        if duration > 0:
            timeline = f"\n{format_duration(position)} / {format_duration(duration)}"
        self._track_action.setText(
            f"{text}\n{format_duration(position)} / {format_duration(duration)}"
            if duration > 0 else text
        )
        self._tray.setToolTip(tray_tooltip(text + timeline))
        if changed and self._settings.tray_notifications \
                and self._tray.isVisible() and self._tray.supportsMessages():
            self._tray.showMessage(
                __app_name__, text, QSystemTrayIcon.Information, 3000
            )

    def set_volume(self, value: int, muted: bool = False):
        self._volume = int(value)
        self._muted = bool(muted)
        self._mute_action.blockSignals(True)
        self._mute_action.setChecked(self._muted)
        self._mute_action.blockSignals(False)
        self._refresh_volume_menu()

    def set_muted(self, muted: bool):
        self._muted = bool(muted)
        self._mute_action.blockSignals(True)
        self._mute_action.setChecked(self._muted)
        self._mute_action.blockSignals(False)

    def set_shuffle(self, enabled: bool):
        self._shuffle = bool(enabled)
        self._shuffle_action.blockSignals(True)
        self._shuffle_action.setChecked(self._shuffle)
        self._shuffle_action.blockSignals(False)

    def set_repeat(self, mode: str):
        self._repeat = mode
        self._repeat_action.blockSignals(True)
        self._repeat_action.setChecked(mode != "off")
        self._repeat_action.setText(
            "Repeat: one" if mode == "one"
            else "Repeat: all" if mode == "all" else "Repeat"
        )
        self._repeat_action.blockSignals(False)

    def set_playback_enabled(self, enabled: bool):
        for action in (self._play_action, self._previous_action, self._next_action,
                       self._stop_action):
            action.setEnabled(enabled)

    def menu(self) -> QMenu:
        return self._menu

    def icon_size_hint(self) -> QSize:
        return self._tray.icon().availableSizes()[0] if not self._tray.icon().isNull() \
            and self._tray.icon().availableSizes() else QSize(22, 22)
