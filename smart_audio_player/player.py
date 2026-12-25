# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os
from typing import Optional, Sequence

from PyQt5.QtCore import QObject, QTimer, pyqtSignal

from .backends import BACKEND_AVAILABLE, BACKEND_NAME, backend_error, create_backend
from .core.collection import PlaylistCollection
from .core.engine import PlaybackEngine
from .core.playlist import Playlist
from .core.ports import ERROR, PAUSED, PLAYING, STOPPED
from .core.storage import Settings
from .core.track import Track

POSITION_INTERVAL_MS = 250


class PlayerService(QObject):
    state_changed = pyqtSignal(str)
    track_changed = pyqtSignal(object)
    position_changed = pyqtSignal(float, float)
    duration_changed = pyqtSignal(float)
    playlist_changed = pyqtSignal()
    volume_changed = pyqtSignal(int)
    muted_changed = pyqtSignal(bool)
    repeat_changed = pyqtSignal(str)
    shuffle_changed = pyqtSignal(bool)
    speed_changed = pyqtSignal(float)
    error_occurred = pyqtSignal(str)
    message = pyqtSignal(str)

    def __init__(self, settings: Settings, parent=None, audio=None):
        super().__init__(parent)
        self.settings = settings
        self.audio = audio if audio is not None else create_backend()
        self.playlists = PlaylistCollection()
        playlist = self.playlists.ensure_active()
        playlist.set_repeat_mode(settings.repeat_mode)
        playlist.set_shuffle(settings.shuffle)
        self.engine = PlaybackEngine(
            self.audio,
            playlist,
            volume=settings.volume,
            muted=settings.muted,
            speed=settings.speed,
            equalizer_enabled=settings.equalizer_enabled,
            equalizer_gains=settings.equalizer_gains,
            track_exists=self._exists,
        )
        self.engine.set_listener(self)
        self._timer = QTimer(self)
        self._timer.setInterval(POSITION_INTERVAL_MS)
        self._timer.timeout.connect(self._on_tick)

    @property
    def playlist(self) -> Playlist:
        return self.engine.playlist

    def create_playlist(self, name: str = "") -> str:
        title = self.playlists.create(name or "Playlist")
        self.activate_playlist(title)
        return title

    def activate_playlist(self, name: str) -> bool:
        if not self.playlists.set_active(name):
            return False
        playlist = self.playlists.active()
        if playlist is None:
            return False
        playlist.set_repeat_mode(self.settings.repeat_mode)
        playlist.set_shuffle(self.settings.shuffle)
        self.engine.use_playlist(playlist)
        return True

    def rename_playlist(self, old: str, new: str) -> bool:
        if not self.playlists.rename(old, new):
            return False
        self.playlist_changed.emit()
        return True

    def delete_playlist(self, name: str) -> bool:
        if len(self.playlists) <= 1:
            return False
        if not self.playlists.delete(name):
            return False
        self.activate_playlist(self.playlists.active_name)
        return True

    def reset_all(self):
        self.engine.stop()
        self.playlists.clear_all()
        self.playlists.ensure_active()
        self.engine.use_playlist(self.playlists.active())
        self.settings.repeat_mode = self.playlists.active().repeat_mode
        self.settings.shuffle = False

    @property
    def backend_name(self) -> str:
        return BACKEND_NAME

    @property
    def backend_available(self) -> bool:
        return BACKEND_AVAILABLE

    @property
    def backend_error(self) -> str:
        return backend_error()

    @property
    def state(self) -> str:
        return self.engine.state

    @property
    def is_playing(self) -> bool:
        return self.engine.is_playing

    @property
    def current_track(self) -> Optional[Track]:
        return self.engine.current_track

    @property
    def volume(self) -> int:
        return self.engine.volume

    @property
    def muted(self) -> bool:
        return self.engine.muted

    @property
    def speed(self) -> float:
        return self.engine.speed

    @property
    def repeat_mode(self) -> str:
        return self.engine.repeat_mode

    @property
    def shuffle(self) -> bool:
        return self.engine.shuffle

    @property
    def equalizer_available(self) -> bool:
        return bool(getattr(self.audio, "equalizer_available", False))

    @property
    def equalizer_enabled(self) -> bool:
        return self.engine.equalizer_enabled

    def position(self) -> float:
        return self.engine.position()

    def duration(self) -> float:
        return self.engine.duration()

    def play_pause(self):
        self.engine.play_pause()

    def play(self):
        self.engine.play()

    def pause(self):
        self.engine.pause()

    def stop(self):
        self.engine.stop()

    def restart_current(self):
        self.engine.restart_current()

    def play_index(self, index: int, autoplay: bool = True):
        self.engine.play_index(index, autoplay)

    def play_tracks(self, tracks: Sequence[Track], index: int = 0):
        self.engine.play_tracks(tracks, index)

    def set_playlist(self, tracks: Sequence[Track], index: int = 0,
                     activate: bool = False):
        self.engine.set_playlist(tracks, index, activate=activate)

    def next_track(self, automatic: bool = False):
        self.engine.next(automatic=automatic)

    def previous_track(self):
        self.engine.previous()

    def seek(self, seconds: float, accurate: bool = True):
        self.engine.seek(seconds, accurate=accurate)

    def seek_relative(self, delta: float):
        self.engine.seek_relative(delta)

    def set_volume(self, value: int):
        self.engine.set_volume(value)

    def change_volume(self, delta: int):
        self.engine.change_volume(delta)

    def toggle_mute(self):
        self.engine.toggle_mute()

    def set_muted(self, muted: bool):
        self.engine.set_muted(muted)

    def set_repeat_mode(self, mode: str):
        self.engine.set_repeat_mode(mode)

    def cycle_repeat_mode(self):
        self.engine.cycle_repeat_mode()

    def set_shuffle(self, enabled: bool):
        self.engine.set_shuffle(enabled)

    def toggle_shuffle(self):
        self.engine.toggle_shuffle()

    def set_speed(self, rate: float):
        self.engine.set_speed(rate)

    def apply_equalizer(self):
        self.engine.apply_equalizer()

    def set_equalizer_enabled(self, enabled: bool):
        self.settings.equalizer_enabled = bool(enabled)
        self.engine.set_equalizer_enabled(enabled)

    def set_equalizer_gain(self, band: str, value: float):
        self.settings.equalizer_gains[band] = float(value)
        self.engine.set_equalizer_gain(band, float(value))

    def set_equalizer_gains(self, gains: dict):
        self.settings.equalizer_gains = {
            name: float(value) for name, value in dict(gains or {}).items()
        }
        self.engine.set_equalizer_gains(self.settings.equalizer_gains)

    def set_equalizer_preset(self, name: str, gains: dict):
        self.settings.equalizer_preset = name
        self.settings.equalizer_gains = dict(gains)
        self.engine.set_equalizer_gains(gains)

    def add_tracks(self, tracks: Sequence[Track], play_now: bool = False):
        self.engine.add_tracks(list(tracks), play_now=play_now)

    def insert_next(self, tracks: Sequence[Track]):
        self.engine.insert_next(list(tracks))

    def remove_at(self, index: int):
        self.engine.remove_at(index)

    def move_entry(self, source: int, target: int):
        self.engine.move_entry(source, target)

    def clear_playlist(self):
        self.engine.clear_playlist()

    def remove_duplicates(self) -> int:
        return self.engine.remove_duplicates()

    def restore(self, tracks: Sequence[Track], current: str = "",
                position: float = 0.0, autoplay: bool = False):
        self.engine.restore(tracks, current=current, position=position, autoplay=autoplay)

    def restore_playlists(self, payload: dict) -> bool:
        if not isinstance(payload, dict):
            return False
        tracks = {}
        for entry in payload.get("playlists") or []:
            if not isinstance(entry, dict):
                continue
            for path in entry.get("paths") or []:
                if not isinstance(path, str) or path in tracks:
                    continue
                if not os.path.isfile(path):
                    continue
                tracks[path] = Track.from_path(path)
        if not self.playlists.load_payload(payload, tracks):
            return False
        playlist = self.playlists.active()
        if playlist is None:
            return False
        self.engine.use_playlist(playlist)
        return True

    def save_playlists(self) -> dict:
        return self.playlists.to_payload()

    def snapshot(self) -> dict:
        return self.engine.snapshot()

    def shutdown(self):
        self._timer.stop()
        self.engine.shutdown()

    def _exists(self, path: str) -> bool:
        return os.path.isfile(path)

    def _on_tick(self):
        if self.current_track is None or self.engine.state == STOPPED:
            return
        self.position_changed.emit(self.position(), self.duration())

    def on_state_changed(self, state: str):
        if state == PLAYING:
            self._timer.start()
        elif state in (STOPPED, ERROR):
            self._timer.stop()
        self.state_changed.emit(state)

    def on_track_changed(self, track):
        self.track_changed.emit(track)

    def on_playlist_changed(self):
        self.playlist_changed.emit()

    def on_position_changed(self, position: float, duration: float):
        self.position_changed.emit(float(position), float(duration))

    def on_duration_changed(self, duration: float):
        self.duration_changed.emit(float(duration))

    def on_volume_changed(self, value: int):
        self.settings.volume = int(value)
        self.volume_changed.emit(int(value))

    def on_muted_changed(self, muted: bool):
        self.settings.muted = bool(muted)
        self.muted_changed.emit(bool(muted))

    def on_repeat_changed(self, mode: str):
        self.settings.repeat_mode = mode
        self.repeat_changed.emit(mode)

    def on_shuffle_changed(self, enabled: bool):
        self.settings.shuffle = bool(enabled)
        self.shuffle_changed.emit(bool(enabled))

    def on_speed_changed(self, rate: float):
        self.settings.speed = float(rate)
        self.speed_changed.emit(float(rate))

    def on_error(self, message: str):
        self.error_occurred.emit(str(message))

    def on_message(self, text: str):
        self.message.emit(str(text))
