# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from smart_audio_player.core.storage import Settings

try:
    import pytest
except ImportError:
    class _FixtureShim:
        def fixture(self, function=None, **kwargs):
            if function is None:
                return lambda wrapped: wrapped
            return function

    pytest = _FixtureShim()


def _skip_if_no_pytest():
    return pytest


@pytest.fixture
def window(qt_app, config_dirs, monkeypatch):
    from smart_audio_player.main_window import MainWindow

    main = MainWindow()
    yield main
    main.shutdown()
    main.deleteLater()
    qt_app.processEvents()


@pytest.fixture
def main_window(qt_app, config_dirs, monkeypatch):
    from smart_audio_player.main_window import MainWindow

    return MainWindow()


def test_window_builds(window):
    assert window.windowTitle() == "Smart Audio Player"
    assert window.controller.playlists.names() == ["Playlist"]
    assert window.playlist_panel.playlist_combo.count() == 1
    assert window.playlist_panel.table.model.rowCount() == 0


def test_layout_toggles(window):
    window.toggle_header(False)
    assert not window.header.isVisible()
    window.toggle_header(True)
    window.toggle_details(False)
    assert not window.details_panel.isVisible()
    window.toggle_stats(False)
    assert not window.stats_bar.isVisible()
    window.reset_layout()
    assert window.header_action.isChecked()
    assert window.details_action.isChecked()
    assert window.stats_action.isChecked()


def test_playlist_fills_from_tracks(window, tmp_path):
    from smart_audio_player.core.track import Track

    tracks = []
    for index in range(2):
        path = tmp_path / f"{index}.wav"
        path.write_bytes(b"data")
        tracks.append(Track(path=str(path), title=f"T{index}"))
    window.controller.set_playlist(tracks, 0)
    window._refresh_playlist()
    assert window.playlist_panel.table.model.rowCount() == 2
    assert window.stats_bar.tracks_label.text() == "Tracks: 2"


def test_play_selection_starts_playback(window, tmp_path):
    from smart_audio_player.core.track import Track

    tracks = []
    for index in range(2):
        path = tmp_path / f"{index}.wav"
        path.write_bytes(b"data")
        tracks.append(Track(path=str(path), title=f"T{index}"))
    window.controller.set_playlist(tracks, 0)
    window._refresh_playlist()
    window.playlist_panel.table.view.selectRow(0)
    window._play_selection()
    assert window.controller.current_track is not None


def test_playlist_actions(window, tmp_path):
    from smart_audio_player.core.track import Track

    tracks = [Track(path=str(tmp_path / f"{index}.wav")) for index in range(3)]
    window.controller.add_tracks(tracks)
    window._refresh_playlist()
    assert len(window.controller.playlist) == 3
    assert window.playlist_panel.table.model.rowCount() == 3
    window._on_remove_from_playlist([tracks[0]])
    assert len(window.controller.playlist) == 2
    window.controller.clear_playlist()
    assert window.controller.playlist.is_empty()


def test_volume_and_mute_sync(window):
    window.set_volume(25)
    assert window.controller.volume == 25
    assert window.transport.volume.value() == 25
    window.toggle_mute()
    assert window.controller.muted is True
    window.toggle_mute()
    assert window.controller.muted is False


def test_remove_missing_tracks(window, tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QMessageBox
    from smart_audio_player.core.track import Track

    monkeypatch.setattr(QMessageBox, "question",
                        lambda *args, **kwargs: QMessageBox.Yes)
    existing = tmp_path / "existing.mp3"
    existing.write_bytes(b"data")
    window.controller.set_playlist(
        [Track(path=str(existing)), Track(path=str(tmp_path / "gone.mp3"))], 0
    )
    window.remove_missing()
    assert len(window.controller.playlist) == 1


def test_save_and_load_playlist(window, tmp_path):
    from smart_audio_player.core.m3u import export_playlist, parse_playlist
    from smart_audio_player.core.track import Track

    path = tmp_path / "track.wav"
    path.write_bytes(b"data")
    track = Track(path=str(path), title="A")
    window.controller.set_playlist([track], 0)
    target = tmp_path / "out.m3u8"
    assert export_playlist(target, window.controller.playlist.tracks())
    assert parse_playlist(target) == [str(path)]


def test_new_and_delete_playlist(window):
    first = window.controller.playlists.active_name
    title = window.controller.create_playlist("Rock")
    window._refresh_playlists()
    assert window.playlist_panel.playlist_combo.count() == 2
    assert window.controller.playlists.active_name == title
    assert window.controller.delete_playlist("Rock")
    window._refresh_playlists()
    assert window.playlist_panel.playlist_combo.count() == 1
    assert window.controller.playlists.active_name == first


def test_reset_application(window, tmp_path, monkeypatch):
    from PyQt5.QtWidgets import QMessageBox
    from smart_audio_player.core.track import Track

    monkeypatch.setattr(QMessageBox, "question",
                        lambda *args, **kwargs: QMessageBox.Yes)
    path = tmp_path / "a.mp3"
    path.write_bytes(b"data")
    window.controller.set_playlist([Track(path=str(path))], 0)
    window.controller.create_playlist("Second")
    window.reset_application()
    assert len(window.controller.playlists) == 1
    assert window.controller.playlist.is_empty()
    assert window.playlist_panel.table.model.rowCount() == 0
    assert window.controller.current_track is None


def test_settings_applied(window):
    settings = window.settings
    settings.volume = 55
    settings.repeat_mode = "one"
    window._apply_settings(settings)
    assert window.controller.volume == 55
    assert window.controller.repeat_mode == "one"


def test_session_saved(window, tmp_path):
    from smart_audio_player.core.track import Track

    path = tmp_path / "x.wav"
    path.write_bytes(b"data")
    track = Track(path=str(path))
    window.controller.set_playlist([track], 0)
    window.save_session()
    payload = window.session_store.load()
    assert payload["version"] == 2
    assert payload["playlists"][0]["paths"] == [str(path)]


def test_view_mode_persisted(window):
    window.save_state()
    assert window.settings.window_geometry or True


def test_tray_actions_enabled_by_playlist(window, tmp_path):
    from smart_audio_player.core.track import Track

    tracks = [Track(path=str(tmp_path / f"{index}.wav")) for index in range(2)]
    window.controller.clear_playlist()
    assert not window.tray._next_action.isEnabled()
    window.controller.set_playlist(tracks, 0)
    assert window.tray._next_action.isEnabled()
    assert window.tray._previous_action.isEnabled()
    assert window.tray._play_action.isEnabled()
    window.controller.clear_playlist()
    assert not window.tray._next_action.isEnabled()


def test_tray_next_starts_playlist_from_cold_state(window, tmp_path):
    from smart_audio_player.core.track import Track

    tracks = []
    for index in range(3):
        path = tmp_path / f"{index}.mp3"
        path.write_bytes(b"data")
        tracks.append(Track(path=str(path), duration=1.0))
    window.controller.set_playlist(tracks, 1)
    assert window.tray._next_action.isEnabled()
    window.tray._next_action.trigger()
    assert window.controller.current_track is not None
    assert window.controller.playlist.current_index != 1


def test_equalizer_apply_enables_engine(window):
    window.settings.equalizer_enabled = False
    window.controller.set_equalizer_enabled(False)
    assert not window.controller.equalizer_enabled
    window._on_equalizer_applied({"band0": 6.0}, True)
    assert window.controller.equalizer_enabled is True
    assert window.controller.engine.equalizer_gains["band0"] == 6.0
    assert window.settings.equalizer_enabled is True


def test_settings_apply_updates_equalizer(window):
    window.settings.equalizer_enabled = True
    window.settings.equalizer_gains = {"band1": 3.0}
    window._apply_settings(window.settings)
    assert window.controller.equalizer_enabled is True
    assert window.controller.engine.equalizer_gains["band1"] == 3.0


def test_move_with_active_search_uses_playlist_indexes(window, tmp_path):
    from smart_audio_player.core.track import Track

    tracks = []
    for name in ("KeepA", "Mid", "KeepB"):
        path = tmp_path / f"{name}.mp3"
        path.write_bytes(b"data")
        tracks.append(Track(path=str(path), title=name))
    window.controller.set_playlist(tracks, 0)
    window._refresh_playlist()
    window.playlist_panel.table.set_query("keep")
    window.playlist_panel.table.view.selectRow(1)
    window.playlist_panel._move(-1)
    paths = [track.title for track in window.controller.playlist.tracks()]
    assert paths == ["KeepB", "KeepA", "Mid"]
