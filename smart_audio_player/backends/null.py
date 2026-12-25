# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from typing import Dict, Optional

from ..core.ports import STOPPED

UNAVAILABLE = (
    "Audio backend is not available. Install PyGObject and the GStreamer plugins."
)


class NullBackend:
    name = "Unavailable"
    available = False

    def __init__(self, message: str = UNAVAILABLE):
        self._message = message or UNAVAILABLE
        self._listener = None
        self._state = STOPPED
        self._volume = 80
        self._muted = False
        self._speed = 1.0

    def set_listener(self, listener):
        self._listener = listener

    def _notify(self, name: str, *arguments):
        listener = self._listener
        if listener is None:
            return
        handler = getattr(listener, name, None)
        if handler is not None:
            handler(*arguments)

    def load(self, path: str, autoplay: bool = True) -> bool:
        self._notify("on_audio_error", self._message)
        return False

    def play(self):
        pass

    def pause(self):
        pass

    def toggle(self):
        pass

    def stop(self):
        self._state = STOPPED

    def shutdown(self):
        pass

    def position(self) -> float:
        return 0.0

    def duration(self) -> float:
        return 0.0

    def seek(self, seconds: float, accurate: bool = False):
        pass

    def set_volume(self, value: int):
        self._volume = max(0, min(100, int(value)))

    def set_muted(self, muted: bool):
        self._muted = bool(muted)

    def set_speed(self, rate: float):
        self._speed = max(0.5, min(2.0, float(rate)))

    def set_equalizer_enabled(self, enabled: bool, gains: Optional[Dict[str, float]] = None):
        pass

    def set_gain(self, name: str, value: float, enabled: bool = True):
        pass

    def set_gains(self, gains: Dict[str, float], enabled: bool = True):
        pass

    @property
    def state(self) -> str:
        return self._state

    @property
    def is_active(self) -> bool:
        return False

    @property
    def is_playing(self) -> bool:
        return False

    @property
    def is_muted(self) -> bool:
        return self._muted

    @property
    def volume(self) -> int:
        return self._volume

    @property
    def speed(self) -> float:
        return self._speed

    @property
    def last_error(self) -> str:
        return self._message

    @property
    def equalizer_available(self) -> bool:
        return False
