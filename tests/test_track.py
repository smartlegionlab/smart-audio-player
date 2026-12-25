# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from pathlib import Path

from smart_audio_player.core.track import (
    Track, format_bitrate, format_channels, format_duration, format_sample_rate,
    format_size, is_supported
)


def test_supported_extensions():
    assert is_supported("song.mp3")
    assert is_supported("song.FLAC")
    assert not is_supported("song.txt")
    assert not is_supported("song")


def test_track_defaults(tmp_path):
    path = tmp_path / "My Song.mp3"
    path.write_bytes(b"x")
    track = Track.from_path(path)
    assert track.title == "My Song"
    assert track.display_title == "My Song"
    assert track.display_artist == "Unknown"
    assert track.container == "MP3"
    assert track.size == 1
    assert track.mtime > 0


def test_track_caption_and_search(tmp_path):
    track = Track(path=str(tmp_path / "a.flac"), title="Song", artist="Artist",
                  album="Album")
    assert track.caption == "Artist - Song"
    assert track.matches("song")
    assert track.matches("ARTIST")
    assert not track.matches("nothing")


def test_track_roundtrip(tmp_path):
    track = Track(path=str(tmp_path / "a.ogg"), title="T", artist="A", duration=12.5,
                  bitrate=128000, missing=True)
    payload = track.to_dict()
    assert "missing" not in payload
    restored = Track.from_dict(payload)
    assert restored == track
    assert restored.duration == 12.5
    assert restored.bitrate == 128000


def test_track_from_invalid_payload():
    restored = Track.from_dict({"path": "/tmp/x.mp3", "unexpected": 1})
    assert restored.path == "/tmp/x.mp3"


def test_track_hash_ignores_metadata(tmp_path):
    path = str(tmp_path / "x.mp3")
    first = Track(path=path, title="A")
    second = Track(path=path, title="B")
    assert hash(first) == hash(second)
    assert first == second


def test_format_duration():
    assert format_duration(0) == "0:00"
    assert format_duration(None, unknown="--:--") == "--:--"
    assert format_duration(-5, unknown="--:--") == "--:--"
    assert format_duration(65) == "1:05"
    assert format_duration(3725) == "1:02:05"
    assert format_duration(65, with_hours=False) == "1:05"


def test_format_helpers():
    assert format_bitrate(320000) == "320 kbps"
    assert format_bitrate(None) == "Unknown"
    assert format_sample_rate(44100) == "44.1 kHz"
    assert format_channels(1) == "Mono"
    assert format_channels(2) == "Stereo"
    assert format_channels(6) == "6 channels"
    assert format_size(0) == "0 B"
    assert format_size(1024) == "1.00 KB"
    assert format_size(1536 * 1024) == "1.50 MB"


def test_track_exists(tmp_path):
    path = tmp_path / "x.wav"
    track = Track(path=str(path))
    assert not track.exists()
    path.write_bytes(b"1")
    assert track.exists()
    assert Path(track.folder) == tmp_path
