# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os
from typing import Callable, Dict, Iterable, Optional, Sequence

from .playlist import Playlist

REPEAT_ALL = "all"
REPEAT_OFF = "off"
REPEAT_ONE = "one"
REPEAT_ORDER = {REPEAT_OFF: REPEAT_ALL, REPEAT_ALL: REPEAT_ONE, REPEAT_ONE: REPEAT_OFF}
REPEAT_LABELS = {REPEAT_OFF: "Repeat off", REPEAT_ALL: "Repeat all", REPEAT_ONE: "Repeat one"}
SPEED_MIN = 0.5
SPEED_MAX = 2.0
VOLUME_MIN = 0
VOLUME_MAX = 100
RESTART_THRESHOLD = 3.0
PLAYING = "playing"
PAUSED = "paused"
STOPPED = "stopped"
ERROR = "error"


class PlaybackEngine:
    def __init__(self, audio, playlist: Optional[Playlist] = None,
                 volume: int = 80, muted: bool = False, speed: float = 1.0,
                 equalizer_enabled: bool = False,
                 equalizer_gains: Optional[Dict[str, float]] = None,
                 track_exists: Optional[Callable[[str], bool]] = None,
                 rescan: Optional[Callable[[str], Optional[object]]] = None):
        self.audio = audio
        self.playlist = playlist if playlist is not None else Playlist()
        self._listener = None
        self._track_exists = track_exists or (lambda path: os.path.isfile(path))
        self._rescan = rescan
        self._current = None
        self._failures = 0
        self._last_error = ""
        self._pending_seek = None
        self._volume = self._clamp_volume(volume)
        self._muted = bool(muted)
        self._speed = self._clamp_speed(speed)
        self._equalizer_enabled = bool(equalizer_enabled)
        self._equalizer_gains = dict(equalizer_gains or {})
        self.audio.set_listener(self)
        self.audio.set_volume(self._volume)
        self.audio.set_muted(self._muted)
        self.audio.set_speed(self._speed)
        self.audio.set_equalizer_enabled(self._equalizer_enabled, self._equalizer_gains)

    def set_listener(self, listener):
        self._listener = listener

    def _emit(self, name: str, *arguments):
        listener = self._listener
        if listener is None:
            return
        handler = getattr(listener, name, None)
        if handler is None:
            return
        handler(*arguments)

    @staticmethod
    def _clamp_volume(value) -> int:
        try:
            number = int(value)
        except (TypeError, ValueError):
            return VOLUME_MAX
        return max(VOLUME_MIN, min(VOLUME_MAX, number))

    @staticmethod
    def _clamp_speed(value) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError):
            return 1.0
        return max(SPEED_MIN, min(SPEED_MAX, number))

    @property
    def state(self) -> str:
        return self.audio.state

    @property
    def is_playing(self) -> bool:
        return self.audio.state == PLAYING

    @property
    def current_track(self):
        return self._current

    @property
    def volume(self) -> int:
        return self._volume

    @property
    def muted(self) -> bool:
        return self._muted

    @property
    def speed(self) -> float:
        return self._speed

    @property
    def repeat_mode(self) -> str:
        return self.playlist.repeat_mode

    @property
    def shuffle(self) -> bool:
        return self.playlist.shuffle

    @property
    def last_error(self) -> str:
        return self._last_error

    @property
    def equalizer_enabled(self) -> bool:
        return self._equalizer_enabled

    @property
    def equalizer_gains(self) -> Dict[str, float]:
        return dict(self._equalizer_gains)

    @property
    def backend_available(self) -> bool:
        return bool(getattr(self.audio, "available", True))

    @property
    def backend_name(self) -> str:
        return str(getattr(self.audio, "name", ""))

    def position(self) -> float:
        return float(self.audio.position())

    def duration(self) -> float:
        if self._current is not None and self._current.duration > 0:
            return float(self._current.duration)
        return float(self.audio.duration())

    def play_pause(self):
        if self._current is None:
            if not self.playlist.is_empty():
                self.play_index(max(0, self.playlist.current_index))
                return
            self._emit("on_message", "The playlist is empty. Add tracks to start playback.")
            return
        if self.audio.state in (STOPPED, ERROR):
            self._start(self._current, autoplay=True)
            return
        self.audio.toggle()

    def play(self):
        if self._current is None:
            if not self.playlist.is_empty():
                self.play_index(max(0, self.playlist.current_index))
            return
        if not self.audio.is_active:
            self._start(self._current, autoplay=True)
            return
        self.audio.play()

    def pause(self):
        self.audio.pause()

    def stop(self):
        self.audio.stop()

    def restart_current(self):
        if self._current is None:
            return
        self._start(self._current, autoplay=True)

    @property
    def has_previous(self) -> bool:
        return self.playlist.previous_index() is not None

    @property
    def has_next(self) -> bool:
        return self.playlist.next_index() is not None

    def use_playlist(self, playlist: Playlist):
        self.stop()
        self.playlist = playlist
        self._current = None
        self._failures = 0
        self._emit("on_track_changed", None)
        self._emit("on_playlist_changed")
        self._emit("on_position_changed", 0.0, 0.0)

    def set_playlist(self, tracks: Sequence, index: int = 0, activate: bool = False):
        items = list(tracks)
        if not items:
            self.clear_playlist()
            return
        if not 0 <= index < len(items):
            index = 0
        current = self.playlist.current_index
        same_content = (self.playlist.paths() == [track.path for track in items])
        if same_content and index == current and current >= 0:
            if activate:
                self.play_index(index)
            return
        playlist_index = self.playlist.index_of(items[index].path) if same_content else -1
        if playlist_index < 0:
            playlist_index = index
        if not activate and self.audio.is_active \
                and (not same_content or index != current):
            self.stop()
        self.playlist.set_tracks(items, playlist_index)
        self._failures = 0
        if activate:
            self.play_index(playlist_index, autoplay=True)
            return
        if 0 <= playlist_index < len(items):
            self._current = items[playlist_index]
            self._emit("on_track_changed", self._current)
        self._emit("on_playlist_changed")

    def play_index(self, index: int, autoplay: bool = True) -> bool:
        track = self.playlist.set_index(index)
        if track is None:
            return False
        started = self._start(track, autoplay)
        self._emit("on_playlist_changed")
        return started

    def play_tracks(self, tracks: Sequence, index: int = 0) -> bool:
        items = list(tracks)
        if not items:
            return False
        if 0 <= index < len(items):
            self.set_playlist(items, index)
        return self.play_index(index)

    def next(self, automatic: bool = False) -> bool:
        if self.playlist.is_empty():
            return False
        attempts = 0
        while True:
            target = self._next_index(automatic)
            if target is None:
                self.stop()
                self._emit("on_playlist_changed")
                return False
            track = self.playlist.set_index(target)
            if track is None:
                self._emit("on_playlist_changed")
                return False
            attempts += 1
            if self._start(track, autoplay=True):
                self._emit("on_playlist_changed")
                return True
            if attempts > len(self.playlist):
                self.stop()
                self._emit("on_playlist_changed")
                return False

    def previous(self) -> bool:
        if self.playlist.is_empty():
            return False
        if self._current is not None and self.audio.is_active \
                and self.position() >= RESTART_THRESHOLD:
            self.seek(0.0, accurate=True)
            return True
        attempts = 0
        while True:
            track = self.playlist.go_previous()
            if track is None:
                self._emit("on_playlist_changed")
                return False
            attempts += 1
            if self._start(track, autoplay=True):
                self._emit("on_playlist_changed")
                return True
            if attempts > len(self.playlist):
                self._emit("on_playlist_changed")
                return False

    def seek(self, seconds: float, accurate: bool = True):
        self._pending_seek = None
        self.audio.seek(max(0.0, float(seconds)), accurate=accurate)
        self._emit("on_position_changed", self.position(), self.duration())

    def seek_relative(self, delta: float):
        self.seek(self.audio.position() + float(delta))

    def set_volume(self, value: int):
        self._volume = self._clamp_volume(value)
        self.audio.set_volume(self._volume)
        self._emit("on_volume_changed", self._volume)

    def change_volume(self, delta: int):
        self.set_volume(self._volume + int(delta))

    def toggle_mute(self):
        self.set_muted(not self._muted)

    def set_muted(self, muted: bool):
        self._muted = bool(muted)
        self.audio.set_muted(self._muted)
        self._emit("on_muted_changed", self._muted)

    def set_repeat_mode(self, mode: str):
        self.playlist.set_repeat_mode(mode)
        self._emit("on_repeat_changed", self.playlist.repeat_mode)

    def cycle_repeat_mode(self) -> str:
        self.set_repeat_mode(REPEAT_ORDER.get(self.playlist.repeat_mode, REPEAT_OFF))
        self._emit("on_message", REPEAT_LABELS.get(self.playlist.repeat_mode, ""))
        return self.playlist.repeat_mode

    def set_shuffle(self, enabled: bool):
        self.playlist.set_shuffle(enabled)
        self._emit("on_shuffle_changed", self.playlist.shuffle)
        self._emit("on_message", "Shuffle on" if self.playlist.shuffle else "Shuffle off")

    def toggle_shuffle(self):
        self.set_shuffle(not self.playlist.shuffle)

    def set_speed(self, rate: float):
        self._speed = self._clamp_speed(rate)
        self.audio.set_speed(self._speed)
        self._emit("on_speed_changed", self._speed)

    def apply_equalizer(self):
        self.audio.set_equalizer_enabled(self._equalizer_enabled, self._equalizer_gains)

    def set_equalizer_enabled(self, enabled: bool):
        self._equalizer_enabled = bool(enabled)
        self.apply_equalizer()

    def set_equalizer_gains(self, gains: Dict[str, float]):
        self._equalizer_gains = {name: float(value) for name, value in gains.items()}
        self.apply_equalizer()

    def set_equalizer_gain(self, band: str, value: float):
        self._equalizer_gains[band] = float(value)
        self.audio.set_gain(band, float(value), self._equalizer_enabled)

    def add_tracks(self, tracks: Iterable, play_now: bool = False):
        items = [track for track in tracks]
        if not items:
            return
        if play_now:
            self.play_tracks(items, 0)
            return
        self.playlist.extend(items)
        self._emit("on_playlist_changed")
        self._emit("on_message", f"Added {len(items)} tracks to the playlist")

    def insert_next(self, tracks: Iterable):
        items = [track for track in tracks]
        if not items:
            return
        self.playlist.insert_next(items)
        self._emit("on_playlist_changed")
        self._emit("on_message", f"{len(items)} tracks will play next")

    def remove_at(self, index: int):
        was_current = index == self.playlist.current_index
        removed = self.playlist.remove_at(index)
        if removed is None:
            return
        if was_current:
            self.stop()
            self._current = None
            self._emit("on_track_changed", None)
        self._emit("on_playlist_changed")

    def move_entry(self, source: int, target: int):
        if self.playlist.move(source, target):
            self._emit("on_playlist_changed")

    def clear_playlist(self):
        self.stop()
        self.playlist.clear()
        self._current = None
        self._failures = 0
        self._emit("on_track_changed", None)
        self._emit("on_playlist_changed")
        self._emit("on_position_changed", 0.0, 0.0)

    def remove_duplicates(self) -> int:
        removed = self.playlist.remove_duplicates()
        if removed:
            self._emit("on_playlist_changed")
        return removed

    def snapshot(self) -> dict:
        return {
            "current": self._current.path if self._current is not None else "",
            "position": self.position() if self._current is not None else 0.0,
            "volume": self._volume,
            "muted": self._muted,
            "repeat": self.playlist.repeat_mode,
            "shuffle": self.playlist.shuffle,
            "speed": self._speed,
        }

    def restore(self, tracks: Sequence, current: str = "",
                position: float = 0.0, autoplay: bool = False) -> bool:
        items = list(tracks)
        if not items:
            return False
        index = 0
        for candidate, track in enumerate(items):
            if track.path == current:
                index = candidate
                break
        self.set_playlist(items, index)
        track = self.playlist.current()
        if track is None:
            return False
        self._pending_seek = (track.path, float(position)) if position > 0 else None
        started = self._start(track, autoplay=autoplay)
        if not started:
            self._pending_seek = None
        return started

    def shutdown(self):
        try:
            self.audio.stop()
            self.audio.shutdown()
        except Exception:
            pass

    def _next_index(self, automatic: bool) -> Optional[int]:
        return self.playlist.next_index(auto_advance=automatic)

    def _start(self, track, autoplay: bool = True) -> bool:
        path = track.path
        if not self._track_exists(path):
            refreshed = self._rescan(path) if self._rescan is not None else None
            if refreshed is None or not self._track_exists(path):
                self._last_error = f"File not found: {path}"
                self._emit("on_error", self._last_error)
                return False
            track = refreshed
        self._current = track
        self._last_error = ""
        self._emit("on_track_changed", track)
        if not self.audio.load(path, autoplay=autoplay):
            self._last_error = self.audio.last_error or "Playback failed"
            self._emit("on_error", self._last_error)
            return False
        self.audio.set_speed(self._speed)
        self._emit("on_duration_changed", self.duration())
        return True

    def on_audio_state(self, state: str):
        if state == PLAYING:
            self._failures = 0
        self._emit("on_state_changed", state)

    def on_audio_started(self):
        self._failures = 0
        pending = self._pending_seek
        if pending is not None:
            self._pending_seek = None
            path, position = pending
            if self._current is not None and self._current.path == path and position > 0:
                self.seek(position, accurate=True)
        self._emit("on_duration_changed", self.duration())

    def on_audio_duration(self, seconds: float):
        duration = self.duration() or float(seconds or 0.0)
        if duration > 0:
            self._emit("on_duration_changed", duration)

    def on_audio_finished(self):
        if self.playlist.repeat_mode == REPEAT_ONE:
            self.seek(0.0)
            self.audio.play()
            return
        self.next(automatic=True)

    def on_audio_error(self, message: str):
        self._last_error = message
        self._emit("on_error", message)
        self._failures += 1
        if self._failures > len(self.playlist):
            self._failures = 0
            self.stop()
            return
        if len(self.playlist) > 1:
            self.next(automatic=True)
