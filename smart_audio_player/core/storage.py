# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence

from ..paths import config_dir, ensure_dir, session_path, settings_path
from .playlist import REPEAT_ALL, REPEAT_MODES, REPEAT_OFF

VOLUME_MIN = 0
VOLUME_MAX = 100
SPEED_MIN = 0.5
SPEED_MAX = 2.0
EQUALIZER_BANDS = (
    ("band0", "29 Hz"),
    ("band1", "59 Hz"),
    ("band2", "119 Hz"),
    ("band3", "237 Hz"),
    ("band4", "474 Hz"),
    ("band5", "947 Hz"),
    ("band6", "1.9 kHz"),
    ("band7", "3.8 kHz"),
    ("band8", "7.5 kHz"),
    ("band9", "15 kHz"),
)
GAIN_MIN = -12.0
GAIN_MAX = 12.0
EQUALIZER_PRESETS = {
    "Flat": (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    "Rock": (5.0, 4.0, 3.0, 1.5, -0.5, -1.5, 0.0, 2.5, 3.5, 4.5),
    "Pop": (-1.0, 0.5, 2.0, 3.5, 3.0, 1.5, -0.5, -1.0, -1.0, -0.5),
    "Jazz": (3.5, 2.5, 0.5, 2.0, -1.5, -1.5, 0.0, 1.5, 3.0, 3.5),
    "Classical": (4.0, 3.0, 2.0, 1.5, -1.0, -1.0, 0.0, 1.5, 2.5, 3.5),
    "Bass Boost": (9.0, 7.5, 5.5, 3.0, 0.5, 0.0, 0.0, 0.0, 0.0, 0.0),
    "Treble Boost": (0.0, 0.0, 0.0, 0.0, 0.0, 1.5, 3.0, 5.0, 7.0, 8.5),
    "Vocal": (-2.5, -2.0, -1.0, 1.5, 3.5, 4.5, 3.5, 1.0, -1.0, -2.0),
    "Loudness": (6.0, 4.5, 0.0, -1.5, -2.5, -1.0, 1.0, 4.0, 6.0, 6.5),
    "Electronic": (5.5, 4.5, 1.0, 0.0, -2.0, 2.0, 2.0, 3.5, 5.0, 5.5),
}
DEFAULT_GAINS = {name: float(value) for name, value in zip(
    [band for band, _ in EQUALIZER_BANDS], EQUALIZER_PRESETS["Flat"]
)}
SORT_KEYS = ("title", "artist", "album", "duration", "genre", "year", "file")
VIEW_KEYS = ("library", "queue")


def _clamp(value, low, high, default):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if number != number:
        return default
    if number < low:
        return low
    if number > high:
        return high
    return number


def _clean_paths(values) -> List[str]:
    result = []
    seen = set()
    if not isinstance(values, (list, tuple)):
        return result
    for item in values:
        if not isinstance(item, str) or not item:
            continue
        candidate = str(Path(item).expanduser())
        if candidate in seen:
            continue
        seen.add(candidate)
        result.append(candidate)
    return result


def _clean_ints(values, positive: bool = False) -> List[int]:
    if not isinstance(values, (list, tuple)):
        return []
    result = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        try:
            number = int(value)
        except (OverflowError, ValueError):
            continue
        if positive and number <= 0:
            continue
        result.append(number)
    return result


@dataclass
class Settings:
    folders: List[str] = field(default_factory=list)
    volume: int = 80
    muted: bool = False
    repeat_mode: str = REPEAT_ALL
    shuffle: bool = False
    equalizer_enabled: bool = False
    equalizer_preset: str = "Flat"
    equalizer_gains: dict = field(default_factory=lambda: dict(DEFAULT_GAINS))
    speed: float = 1.0
    start_minimized: bool = False
    close_to_tray: bool = True
    tray_notifications: bool = True
    tray_icon_state: bool = True
    show_cover_art: bool = True
    smooth_playback: bool = True
    sort_key: str = "title"
    sort_reverse: bool = False
    view_mode: str = "library"
    library_recursive: bool = True
    window_geometry: str = ""
    splitter_sizes: List[int] = field(default_factory=lambda: [820, 340])
    header_visible: bool = True
    details_visible: bool = True
    stats_visible: bool = True
    table_columns: List[int] = field(default_factory=list)

    def normalized(self) -> "Settings":
        self.folders = _clean_paths(self.folders)
        self.volume = int(_clamp(self.volume, VOLUME_MIN, VOLUME_MAX, 80))
        self.speed = float(_clamp(self.speed, SPEED_MIN, SPEED_MAX, 1.0))
        if self.repeat_mode not in REPEAT_MODES:
            self.repeat_mode = REPEAT_OFF
        if self.sort_key not in SORT_KEYS:
            self.sort_key = "title"
        if self.view_mode not in VIEW_KEYS:
            self.view_mode = "library"
        if self.equalizer_preset not in EQUALIZER_PRESETS:
            self.equalizer_preset = "Custom"
        gains = {}
        for band, _ in EQUALIZER_BANDS:
            source = self.equalizer_gains if isinstance(self.equalizer_gains, dict) else {}
            gains[band] = float(_clamp(source.get(band, 0.0), GAIN_MIN, GAIN_MAX, 0.0))
        self.equalizer_gains = gains
        sizes = _clean_ints(self.splitter_sizes, positive=True)
        self.splitter_sizes = sizes if len(sizes) == 2 else [820, 340]
        self.table_columns = _clean_ints(self.table_columns)
        return self

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, payload: dict) -> "Settings":
        if not isinstance(payload, dict):
            return cls().normalized()
        known = {name for name in cls.__dataclass_fields__}
        data = {key: value for key, value in payload.items() if key in known}
        try:
            return cls(**data).normalized()
        except TypeError:
            return cls().normalized()


class SettingsStore:
    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else settings_path()
        self.settings = Settings().normalized()

    def load(self) -> Settings:
        if not self.path.exists():
            self.settings = Settings().normalized()
            return self.settings
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, ValueError):
            payload = {}
        self.settings = Settings.from_dict(payload)
        return self.settings

    def save(self, settings: Optional[Settings] = None) -> bool:
        if settings is not None:
            self.settings = settings.normalized()
        ensure_dir(self.path.parent)
        try:
            temporary = self.path.with_suffix(self.path.suffix + ".tmp")
            with temporary.open("w", encoding="utf-8") as handle:
                json.dump(self.settings.to_dict(), handle, ensure_ascii=False, indent=2)
            os.replace(str(temporary), str(self.path))
            return True
        except (OSError, TypeError, ValueError):
            return False


class SessionStore:
    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else session_path()

    def load(self) -> dict:
        if not self.path.exists():
            return {}
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, ValueError):
            return {}
        return payload if isinstance(payload, dict) else {}

    def save(self, payload: dict) -> bool:
        ensure_dir(self.path.parent)
        try:
            temporary = self.path.with_suffix(self.path.suffix + ".tmp")
            with temporary.open("w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
            os.replace(str(temporary), str(self.path))
            return True
        except (OSError, TypeError, ValueError):
            return False

    def clear(self) -> bool:
        try:
            self.path.unlink()
            return True
        except OSError:
            return False


def export_settings(settings: Settings, path) -> bool:
    target = Path(path)
    try:
        ensure_dir(target.parent)
        with target.open("w", encoding="utf-8") as handle:
            json.dump(settings.to_dict(), handle, ensure_ascii=False, indent=2)
        return True
    except (OSError, TypeError, ValueError):
        return False


def import_settings(path) -> Optional[Settings]:
    source = Path(path)
    if not source.is_file():
        return None
    try:
        with source.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return None
    return Settings.from_dict(payload)


def preset_names() -> Sequence[str]:
    return tuple(EQUALIZER_PRESETS.keys())


def apply_preset(settings: Settings, name: str) -> bool:
    preset = EQUALIZER_PRESETS.get(name)
    if preset is None:
        return False
    settings.equalizer_preset = name
    settings.equalizer_gains = {
        band: float(preset[index]) for index, (band, _) in enumerate(EQUALIZER_BANDS)
    }
    return True


def config_directory() -> Path:
    return config_dir()
