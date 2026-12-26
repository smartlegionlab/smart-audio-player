# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from pathlib import Path

from smart_audio_player.core.m3u import export_playlist, parse_playlist
from smart_audio_player.core.storage import (
    DEFAULT_GAINS, EQUALIZER_BANDS, EQUALIZER_PRESETS, SessionStore, Settings,
    SettingsStore, apply_preset, export_settings, import_settings
)
from smart_audio_player.core.track import Track


def test_settings_defaults():
    settings = Settings().normalized()
    assert settings.volume == 80
    assert settings.repeat_mode == "all"
    assert settings.splitter_sizes == [820, 340]
    assert set(settings.equalizer_gains) == {band for band, _ in EQUALIZER_BANDS}


def test_settings_clamps_volume():
    assert Settings(volume=500).normalized().volume == 100
    assert Settings(volume=-40).normalized().volume == 0
    assert Settings(volume="wrong").normalized().volume == 80


def test_settings_clamps_speed():
    assert Settings(speed=10.0).normalized().speed == 2.0
    assert Settings(speed=0.1).normalized().speed == 0.5


def test_settings_invalid_modes():
    settings = Settings(repeat_mode="nope", sort_key="nope", view_mode="nope").normalized()
    assert settings.repeat_mode == "off"
    assert settings.sort_key == "title"
    assert settings.view_mode == "library"


def test_settings_dedup_folders():
    settings = Settings(folders=["/a", "/a", "", "/b"]).normalized()
    assert settings.folders == ["/a", "/b"]


def test_settings_equalizer_gains_clamped():
    settings = Settings(equalizer_gains={"band0": 99.0}).normalized()
    assert settings.equalizer_gains["band0"] == 12.0
    assert settings.equalizer_gains["band1"] == 0.0


def test_settings_from_invalid_dict():
    assert Settings.from_dict("wrong").volume == 80
    assert Settings.from_dict({}).volume == 80


def test_settings_accepts_broken_list_fields():
    settings = Settings.from_dict({
        "splitter_sizes": None,
        "table_columns": "broken",
    })
    assert settings.splitter_sizes == [820, 340]
    assert settings.table_columns == []


def test_settings_drops_non_finite_list_values():
    settings = Settings.from_dict({
        "splitter_sizes": [float("inf"), float("nan")],
        "table_columns": [True, "3", 4.5],
    })
    assert settings.splitter_sizes == [820, 340]
    assert settings.table_columns == [4]


def test_settings_replaces_nan_scalars():
    settings = Settings.from_dict({
        "volume": float("nan"),
        "speed": float("nan"),
        "equalizer_gains": {"band0": float("nan")},
    })
    assert settings.volume == 80
    assert settings.speed == 1.0
    assert settings.equalizer_gains["band0"] == 0.0


def test_settings_store_roundtrip(tmp_path):
    store = SettingsStore(tmp_path / "settings.json")
    settings = Settings(volume=42, folders=["/music"], shuffle=True)
    assert store.save(settings)
    loaded = SettingsStore(tmp_path / "settings.json").load()
    assert loaded.volume == 42
    assert loaded.folders == ["/music"]
    assert loaded.shuffle is True


def test_settings_store_missing_file(tmp_path):
    store = SettingsStore(tmp_path / "missing.json")
    assert store.load().volume == 80


def test_settings_store_broken_file(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{broken", encoding="utf-8")
    assert SettingsStore(path).load().volume == 80


def test_session_store(tmp_path):
    store = SessionStore(tmp_path / "session.json")
    assert store.load() == {}
    assert store.save({"queue": ["/a.mp3"], "current": "/a.mp3", "position": 3.5})
    payload = store.load()
    assert payload["position"] == 3.5
    assert store.clear()
    assert store.load() == {}


def test_apply_preset():
    settings = Settings().normalized()
    assert apply_preset(settings, "Rock")
    assert settings.equalizer_preset == "Rock"
    assert settings.equalizer_gains["band0"] == EQUALIZER_PRESETS["Rock"][0]
    assert not apply_preset(settings, "Unknown")


def test_flat_preset_matches_defaults():
    flat = EQUALIZER_PRESETS["Flat"]
    assert all(value == DEFAULT_GAINS[band] for value, (band, _)
               in zip(flat, EQUALIZER_BANDS))


def test_export_and_import_settings(tmp_path):
    settings = Settings(volume=33, folders=["/music"])
    target = tmp_path / "exported.json"
    assert export_settings(settings, target)
    restored = import_settings(target)
    assert restored is not None
    assert restored.volume == 33
    assert restored.folders == ["/music"]
    assert import_settings(tmp_path / "missing.json") is None


def test_export_playlist(tmp_path):
    tracks = [
        Track(path=str(tmp_path / "a.mp3"), title="A", artist="Artist", duration=65.4),
        Track(path=str(tmp_path / "b.flac"), title="B", duration=10),
    ]
    target = tmp_path / "list.m3u8"
    assert export_playlist(target, tracks)
    content = target.read_text(encoding="utf-8")
    assert content.startswith("#EXTM3U")
    assert "#EXTINF:65,Artist - A" in content
    assert str(tmp_path / "a.mp3") in content


def test_export_playlist_adds_extension(tmp_path):
    target = tmp_path / "list"
    assert export_playlist(target, [Track(path="/a.mp3")])
    assert (tmp_path / "list.m3u8").exists()


def test_parse_playlist_relative(tmp_path):
    playlist = tmp_path / "list.m3u"
    playlist.write_text("#EXTM3U\nrelative.mp3\n/tmp/absolute.mp3\n\n#comment\n",
                        encoding="utf-8")
    entries = parse_playlist(playlist)
    assert entries == [str(tmp_path / "relative.mp3"), "/tmp/absolute.mp3"]


def test_parse_playlist_missing(tmp_path):
    assert parse_playlist(tmp_path / "missing.m3u") == []


def test_parse_playlist_ignores_utf8_bom(tmp_path):
    playlist = tmp_path / "list.m3u8"
    target = tmp_path / "song.mp3"
    playlist.write_text(f"#EXTM3U\n{target}\n", encoding="utf-8-sig")
    assert parse_playlist(playlist) == [str(target)]


def test_paths_environment_override(config_dirs):
    from smart_audio_player.paths import cache_dir, config_dir, settings_path

    config, cache = config_dirs
    assert config_dir() == config
    assert cache_dir() == cache
    assert settings_path() == Path(config) / "settings.json"
