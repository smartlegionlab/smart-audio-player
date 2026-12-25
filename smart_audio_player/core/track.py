# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

UNKNOWN = "Unknown"
MISSING = "\u2014"

SUPPORTED_EXTENSIONS = frozenset({
    ".mp3", ".mp2", ".mp1", ".flac", ".ogg", ".oga", ".opus", ".spx",
    ".m4a", ".m4b", ".aac", ".wav", ".wave", ".aiff", ".aif", ".wma",
    ".asf", ".ape", ".mpc", ".wv", ".mka", ".ac3", ".dts", ".amr",
})

AUDIO_FILTER = "Audio files (" + " ".join(f"*{ext}" for ext in sorted(SUPPORTED_EXTENSIONS)) + ")"


def is_supported(path) -> bool:
    return Path(path).suffix.lower() in SUPPORTED_EXTENSIONS


def format_duration(seconds, with_hours: bool = True, unknown: str = "--:--") -> str:
    try:
        value = float(seconds)
    except (TypeError, ValueError):
        return unknown
    if value < 0 or value != value:
        return unknown
    total = int(round(value))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours and with_hours:
        return f"{hours:d}:{minutes:02d}:{secs:02d}"
    if hours:
        return f"{hours * 60 + minutes:d}:{secs:02d}"
    return f"{minutes:d}:{secs:02d}"


def format_total_duration(seconds) -> str:
    return format_duration(seconds, with_hours=True)


def format_bitrate(bitrate) -> str:
    try:
        value = int(bitrate)
    except (TypeError, ValueError):
        return UNKNOWN
    if value <= 0:
        return UNKNOWN
    return f"{value / 1000:.0f} kbps"


def format_sample_rate(rate) -> str:
    try:
        value = int(rate)
    except (TypeError, ValueError):
        return UNKNOWN
    if value <= 0:
        return UNKNOWN
    return f"{value / 1000:.1f} kHz"


def format_channels(channels) -> str:
    mapping = {1: "Mono", 2: "Stereo"}
    try:
        value = int(channels)
    except (TypeError, ValueError):
        return UNKNOWN
    if value <= 0:
        return UNKNOWN
    return mapping.get(value, f"{value} channels")


def format_size(size) -> str:
    try:
        value = float(size)
    except (TypeError, ValueError):
        return UNKNOWN
    if value <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    index = 0
    while value >= 1024.0 and index < len(units) - 1:
        value /= 1024.0
        index += 1
    if index == 0:
        return f"{value:.0f} {units[index]}"
    return f"{value:.2f} {units[index]}"


@dataclass
class Track:
    path: str
    title: str = ""
    artist: str = ""
    album: str = ""
    genre: str = ""
    year: str = ""
    track_number: str = ""
    duration: float = 0.0
    bitrate: int = 0
    sample_rate: int = 0
    channels: int = 0
    container: str = ""
    size: int = 0
    mtime: float = 0.0
    missing: bool = field(default=False, compare=False)

    def __post_init__(self):
        if not self.container:
            self.container = Path(self.path).suffix.lower().lstrip(".").upper()
        if not self.title:
            self.title = Path(self.path).stem

    def __hash__(self):
        return hash(self.path)

    def __eq__(self, other):
        if not isinstance(other, Track):
            return NotImplemented
        return self.path == other.path

    @property
    def file_name(self) -> str:
        return Path(self.path).name

    @property
    def folder(self) -> str:
        return str(Path(self.path).parent)

    @property
    def display_title(self) -> str:
        return self.title or Path(self.path).stem

    @property
    def display_artist(self) -> str:
        return self.artist or UNKNOWN

    @property
    def display_album(self) -> str:
        return self.album or UNKNOWN

    @property
    def caption(self) -> str:
        if self.artist:
            return f"{self.artist} - {self.display_title}"
        return self.display_title

    @property
    def duration_text(self) -> str:
        return format_duration(self.duration)

    @property
    def searchable(self) -> str:
        parts = (self.display_title, self.artist, self.album, self.genre,
                 self.year, self.file_name, self.folder)
        return " ".join(part for part in parts if part).lower()

    def matches(self, query: str) -> bool:
        if not query:
            return True
        return query.strip().lower() in self.searchable

    def exists(self) -> bool:
        return os.path.isfile(self.path)

    def to_dict(self) -> dict:
        data = asdict(self)
        data.pop("missing", None)
        return data

    @classmethod
    def from_dict(cls, data) -> "Track":
        known = {
            name for name in cls.__dataclass_fields__ if name != "missing"
        }
        payload = {key: value for key, value in dict(data).items() if key in known}
        payload.setdefault("path", "")
        try:
            return cls(**payload)
        except TypeError:
            return cls(path=str(payload.get("path", "")))

    @classmethod
    def from_path(cls, path) -> "Track":
        candidate = Path(path)
        try:
            stat = candidate.stat()
            size = stat.st_size
            mtime = stat.st_mtime
        except OSError:
            size = 0
            mtime = 0.0
        return cls(path=str(candidate), size=size, mtime=mtime)
