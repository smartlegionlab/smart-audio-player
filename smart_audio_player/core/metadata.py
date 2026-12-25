# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import base64
import re
from pathlib import Path
from typing import Optional

from mutagen import File as MutagenFile

from .track import Track

TITLE_KEYS = ("title", "TIT2", "\xa9nam", "TITLE", "Title")
ARTIST_KEYS = ("artist", "TPE1", "\xa9ART", "ARTIST", "Artist", "author")
ALBUM_KEYS = ("album", "TALB", "\xa9alb", "ALBUM", "Album")
GENRE_KEYS = ("genre", "TCON", "\xa9gen", "GENRE", "Genre")
DATE_KEYS = ("date", "TDRC", "TYER", "\xa9day", "DATE", "year", "Year", "DATE")
TRACK_KEYS = ("tracknumber", "TRCK", "trkn", "TRACKNUMBER", "TrackNumber")
YEAR_PATTERN = re.compile(r"(\d{4})")


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        for item in value:
            text = _text(item)
            if text:
                return text
        return ""
    text = str(value).strip()
    return "" if text.lower() in ("", "none") else text


def _tag(tags, keys) -> str:
    for key in keys:
        try:
            value = tags.get(key)
        except (KeyError, ValueError, UnicodeDecodeError):
            continue
        except Exception:
            continue
        text = _text(value)
        if text:
            return text
    return ""


def _number(value, cast):
    try:
        return cast(value)
    except (TypeError, ValueError):
        return cast(0)


def _year(value: str) -> str:
    if not value:
        return ""
    match = YEAR_PATTERN.search(value)
    if match:
        return match.group(1)
    return value[:4]


def _open(path: Path):
    try:
        audio = MutagenFile(str(path), easy=True)
    except Exception:
        audio = None
    if audio is None:
        try:
            audio = MutagenFile(str(path))
        except Exception:
            audio = None
    return audio


def read_track(path) -> Track:
    file_path = Path(path)
    track = Track.from_path(file_path)
    audio = _open(file_path)
    if audio is not None:
        info = getattr(audio, "info", None)
        if info is not None:
            length = getattr(info, "length", 0.0)
            try:
                track.duration = max(0.0, float(length))
            except (TypeError, ValueError):
                track.duration = 0.0
            track.bitrate = _number(getattr(info, "bitrate", 0), int)
            track.sample_rate = _number(getattr(info, "sample_rate", 0), int)
            track.channels = _number(getattr(info, "channels", 0), int)
        tags = getattr(audio, "tags", None)
        if tags:
            track.title = _tag(tags, TITLE_KEYS)
            track.artist = _tag(tags, ARTIST_KEYS)
            track.album = _tag(tags, ALBUM_KEYS)
            track.genre = _tag(tags, GENRE_KEYS)
            track.year = _year(_tag(tags, DATE_KEYS))
            number = _tag(tags, TRACK_KEYS)
            track.track_number = number.split("/")[0].strip() if number else ""
    if not track.title:
        track.title = file_path.stem
    return track


def _id3_cover(tags) -> Optional[bytes]:
    try:
        from mutagen.id3 import APIC
    except ImportError:
        return None
    frames = []
    try:
        values = list(tags.values())
    except Exception:
        return None
    for frame in values:
        if isinstance(frame, APIC) and frame.data:
            frames.append(frame)
    if not frames:
        return None
    frames.sort(key=lambda item: 0 if str(getattr(item, "type", 3)) == "3" else 1)
    return frames[0].data


def _flac_cover(audio) -> Optional[bytes]:
    pictures = getattr(audio, "pictures", None)
    if not pictures:
        return None
    ordered = sorted(pictures, key=lambda item: 0 if item.type == 3 else 1)
    for picture in ordered:
        if picture.data:
            return bytes(picture.data)
    return None


def _mp4_cover(tags) -> Optional[bytes]:
    try:
        covers = tags.get("covr")
    except Exception:
        return None
    if not covers:
        return None
    for cover in covers:
        try:
            return bytes(cover)
        except (TypeError, ValueError):
            continue
    return None


def _ogg_cover(tags) -> Optional[bytes]:
    try:
        encoded = tags.get("metadata_block_picture")
    except Exception:
        return None
    if not encoded:
        return None
    raw = encoded[0] if isinstance(encoded, (list, tuple)) else encoded
    try:
        from mutagen.flac import Picture
        return bytes(Picture(base64.b64decode(raw)).data)
    except Exception:
        return None


def _asf_cover(tags) -> Optional[bytes]:
    try:
        value = tags.get("WM/Picture")
    except Exception:
        return None
    if not value:
        return None
    try:
        data = bytes(value.value)
    except (AttributeError, TypeError, ValueError):
        return None
    if len(data) < 5:
        return None
    try:
        size = int.from_bytes(data[1:5], "little")
        start = 5 + size
        first = data.index(b"\x00", start)
        second = data.index(b"\x00", first + 1)
        payload = data[second + 1:]
        return payload or None
    except (ValueError, IndexError):
        return None


def read_cover(path) -> Optional[bytes]:
    try:
        audio = MutagenFile(str(path))
    except Exception:
        return None
    if audio is None:
        return None
    try:
        tags = getattr(audio, "tags", None)
        if tags is None:
            return None
        cover = _flac_cover(audio)
        if cover:
            return cover
        cover = _id3_cover(tags)
        if cover:
            return cover
        cover = _mp4_cover(tags)
        if cover:
            return cover
        cover = _ogg_cover(tags)
        if cover:
            return cover
        return _asf_cover(tags)
    except Exception:
        return None
