# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os
from typing import Dict, Optional
from urllib.parse import urljoin
from urllib.request import pathname2url

from ..core.ports import ERROR, PAUSED, PLAYING, STOPPED

GST_OK = False
GST_ERROR = ""
_Gst = None
_GLib = None

try:
    import gi

    gi.require_version("Gst", "1.0")
    from gi.repository import GLib, Gst

    _Gst = Gst
    _GLib = GLib
except ImportError as error:
    GST_ERROR = f"PyGObject is not installed: {error}"
except (ValueError, OSError) as error:
    GST_ERROR = f"GStreamer is not available: {error}"

if _Gst is not None:
    try:
        GST_OK = bool(_Gst.init_check(None)[0])
        if not GST_OK:
            GST_ERROR = "GStreamer initialization failed"
    except Exception as error:
        GST_OK = False
        GST_ERROR = f"GStreamer initialization failed: {error}"

PLAY_FLAGS = 0x00000001 | 0x00000002
BAND_NAMES = (
    "band0", "band1", "band2", "band3", "band4",
    "band5", "band6", "band7", "band8", "band9",
)


def is_available() -> bool:
    return GST_OK


def availability_message() -> str:
    return GST_ERROR


def _to_uri(path: str) -> str:
    return urljoin("file:", pathname2url(os.path.abspath(path)))


class GstBackend:
    name = "GStreamer"

    def __init__(self):
        self._player = None
        self._equalizer = None
        self._bus = None
        self._listener = None
        self._state = STOPPED
        self._speed = 1.0
        self._rate = 1.0
        self._volume = 80
        self._muted = False
        self._duration_ns = 0
        self._last_error = ""
        self._uri = ""
        self._starting = False
        self._finished = False
        self._generation = 0
        self.available = GST_OK
        if GST_OK:
            self._build()

    @property
    def state(self) -> str:
        return self._state

    @property
    def is_active(self) -> bool:
        return bool(self._uri)

    @property
    def is_muted(self) -> bool:
        return bool(self._muted)

    @property
    def volume(self) -> int:
        return self._volume

    @property
    def speed(self) -> float:
        return self._speed

    @property
    def last_error(self) -> str:
        return self._last_error

    @property
    def equalizer_available(self) -> bool:
        return self._equalizer is not None

    def set_listener(self, listener):
        self._listener = listener

    def _notify(self, name: str, *arguments):
        listener = self._listener
        if listener is None:
            return
        handler = getattr(listener, name, None)
        if handler is None:
            return
        handler(*arguments)

    def _build(self):
        self._player = _Gst.ElementFactory.make("playbin", "smart-audio-player")
        if self._player is None:
            raise RuntimeError("GStreamer element playbin is not available")
        self._player.set_property("flags", PLAY_FLAGS)
        self._equalizer = _Gst.ElementFactory.make("equalizer-10bands", "smart-equalizer")
        if self._equalizer is not None:
            self._player.set_property("audio-filter", self._equalizer)
        self._apply_volume()
        self._bus = self._player.get_bus()
        self._bus.add_signal_watch()
        self._bus.connect("message", self._on_message)

    def load(self, path: str, autoplay: bool = True) -> bool:
        if not GST_OK or self._player is None:
            self._last_error = availability_message()
            self._notify("on_audio_error", self._last_error)
            return False
        if not path:
            self._last_error = "Empty track path"
            self._notify("on_audio_error", self._last_error)
            return False
        self._generation += 1
        self._uri = _to_uri(path)
        self._duration_ns = 0
        self._last_error = ""
        self._starting = True
        self._finished = False
        self._rate = 1.0
        self._player.set_state(_Gst.State.NULL)
        self._player.set_property("uri", self._uri)
        self._apply_volume()
        self._player.set_state(_Gst.State.PAUSED)
        self._configure_audio()
        if autoplay:
            self._player.set_state(_Gst.State.PLAYING)
        self._emit_state(PLAYING if autoplay else PAUSED)
        return True

    def play(self):
        if not GST_OK or self._player is None or not self._uri:
            return
        self._finished = False
        self._player.set_state(_Gst.State.PLAYING)
        self._emit_state(PLAYING)

    def pause(self):
        if not GST_OK or self._player is None:
            return
        self._player.set_state(_Gst.State.PAUSED)
        self._emit_state(PAUSED)

    def toggle(self):
        if self._state == PLAYING:
            self.pause()
        elif self._state == PAUSED:
            self.play()

    def stop(self):
        if not GST_OK or self._player is None:
            return
        self._player.set_state(_Gst.State.READY)
        self._duration_ns = 0
        self._starting = False
        self._finished = False
        self._emit_state(STOPPED)

    def shutdown(self):
        if not GST_OK or self._player is None:
            return
        try:
            self._bus.remove_signal_watch()
        except (AttributeError, TypeError):
            pass
        self._player.set_state(_Gst.State.NULL)
        self._player = None
        self._bus = None
        self._equalizer = None
        self._uri = ""

    def position(self) -> float:
        if not self._is_ready():
            return 0.0
        try:
            success, value = self._player.query_position(_Gst.Format.TIME)
        except Exception:
            return 0.0
        if not success:
            return 0.0
        return max(0.0, value / _Gst.SECOND)

    def duration(self) -> float:
        if not GST_OK or self._player is None:
            return 0.0
        try:
            success, value = self._player.query_duration(_Gst.Format.TIME)
        except Exception:
            return 0.0
        if not success or value <= 0:
            return self._duration_ns / _Gst.SECOND if self._duration_ns else 0.0
        self._duration_ns = value
        return value / _Gst.SECOND

    def _is_ready(self) -> bool:
        if not GST_OK or self._player is None:
            return False
        try:
            _result, state, _pending = self._player.get_state(0)
        except Exception:
            return False
        return state in (_Gst.State.PLAYING, _Gst.State.PAUSED)

    def seek(self, seconds: float, accurate: bool = False):
        if not self._is_ready():
            return
        target = int(max(0.0, float(seconds)) * _Gst.SECOND)
        flags = _Gst.SeekFlags.FLUSH
        flags |= _Gst.SeekFlags.ACCURATE if accurate else _Gst.SeekFlags.KEY_UNIT
        try:
            if abs(self._rate - 1.0) < 1e-6:
                self._player.seek_simple(_Gst.Format.TIME, flags, target)
            else:
                self._player.seek(
                    self._rate, _Gst.Format.TIME, flags,
                    _Gst.SeekType.SET, target, _Gst.SeekType.NONE, -1
                )
        except Exception:
            pass

    def set_volume(self, value: int):
        self._volume = max(0, min(100, int(value)))
        self._apply_volume()

    def _apply_volume(self):
        if self._player is None:
            return
        linear = (self._volume / 100.0) ** 2
        for name, value in (("volume", linear), ("mute", bool(self._muted))):
            try:
                self._player.set_property(name, value)
            except (TypeError, AttributeError):
                pass

    def set_muted(self, muted: bool):
        self._muted = bool(muted)
        if self._player is None:
            return
        try:
            self._player.set_property("mute", self._muted)
        except (TypeError, AttributeError):
            pass

    def set_speed(self, rate: float):
        self._speed = max(0.5, min(2.0, float(rate)))
        if self.is_active:
            self._apply_speed()

    def _apply_speed(self):
        if not self._is_ready():
            return
        if abs(self._rate - self._speed) < 1e-6:
            return
        position = int(self.position() * _Gst.SECOND)
        flags = _Gst.SeekFlags.FLUSH | _Gst.SeekFlags.ACCURATE
        try:
            applied = self._player.seek(
                self._speed, _Gst.Format.TIME, flags,
                _Gst.SeekType.SET, position, _Gst.SeekType.NONE, -1
            )
        except Exception:
            return
        if applied:
            self._rate = self._speed

    def set_equalizer_enabled(self, enabled: bool, gains: Optional[Dict[str, float]] = None):
        if self._equalizer is None:
            return
        source = gains or {}
        for name in BAND_NAMES:
            value = float(source.get(name, 0.0)) if enabled else 0.0
            self._set_band(name, value)

    def set_gain(self, name: str, value: float, enabled: bool = True):
        self._set_band(name, float(value) if enabled else 0.0)

    def set_gains(self, gains: Dict[str, float], enabled: bool = True):
        for name, value in gains.items():
            self._set_band(name, float(value) if enabled else 0.0)

    def _set_band(self, name: str, value: float):
        if self._equalizer is None or name not in BAND_NAMES:
            return
        try:
            self._equalizer.set_property(name, max(-12.0, min(12.0, value)))
        except (TypeError, AttributeError):
            pass

    def _configure_audio(self):
        if self._player is None:
            return
        try:
            active = int(self._player.get_property("current-audio"))
            total = int(self._player.get_property("n-audio"))
        except (TypeError, AttributeError):
            return
        if total <= 0 or active != 0:
            return
        try:
            sink = self._player.emit("get-audio-sink", 0)
        except Exception:
            sink = None
        if sink is None:
            return
        try:
            sink.set_property("volume", (self._volume / 100.0) ** 2)
            sink.set_property("mute", bool(self._muted))
            sink.set_property("buffer-time", 200000)
        except (TypeError, AttributeError):
            pass

    def _emit_state(self, state: str):
        if state == self._state:
            return
        self._state = state
        self._notify("on_audio_state", state)

    def _on_message(self, bus, message):
        kind = message.type
        if kind == _Gst.MessageType.EOS:
            self._schedule_finish()
        elif kind == _Gst.MessageType.SEGMENT_DONE:
            self._schedule_finish()
        elif kind == _Gst.MessageType.ERROR:
            error, _debug = message.parse_error()
            self._last_error = error.message if error else "Playback error"
            self._finished = True
            self._emit_state(ERROR)
            self._schedule("on_audio_error", self._last_error)
        elif kind == _Gst.MessageType.DURATION_CHANGED:
            duration = self.duration()
            if duration > 0:
                self._notify("on_audio_duration", float(duration))
        elif kind == _Gst.MessageType.ASYNC_DONE:
            duration = self.duration()
            if duration > 0:
                self._notify("on_audio_duration", float(duration))
            if self._starting:
                self._starting = False
                self._apply_speed()
                self._schedule("on_audio_started")
        return True

    def _schedule_finish(self):
        if self._finished:
            return
        self._finished = True
        self._emit_state(PAUSED)
        self._schedule("on_audio_finished")

    def _schedule(self, name: str, *arguments):
        generation = self._generation
        if _GLib is None:
            self._notify(name, *arguments)
            return

        def deliver():
            if generation != self._generation:
                return False
            self._notify(name, *arguments)
            return False

        _GLib.idle_add(deliver)
