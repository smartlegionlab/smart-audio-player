# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from PyQt5.QtCore import Qt

from smart_audio_player.core.storage import Settings
from smart_audio_player.core.track import Track


def build_tracks(count=3):
    return [Track(path=f"/music/{index}.mp3", title=f"Title {index}",
                  artist=f"Artist {index % 2}", album="Album", duration=60 + index,
                  genre="Rock", year="2020")
            for index in range(count)]


def test_track_table_model(qt_app):
    from smart_audio_player.ui.widgets.track_table import TrackTableModel

    model = TrackTableModel()
    tracks = build_tracks()
    model.set_tracks(tracks)
    assert model.rowCount() == 3
    assert model.columnCount() == 8
    assert model.data(model.index(0, 1), Qt.DisplayRole) == "Title 0"
    assert model.data(model.index(0, 6), Qt.DisplayRole) == "1:00"
    assert model.data(model.index(0, 7), Qt.DisplayRole) == "MP3"
    assert model.track_at(1) == tracks[1]
    assert model.track_at(9) is None
    assert model.row_of("/music/2.mp3") == 2
    model.set_current_row(1)
    model.set_current_row(2)


def test_track_table_filters(qt_app):
    from smart_audio_player.ui.widgets.track_table import TrackTable

    table = TrackTable()
    table.set_tracks(build_tracks())
    assert len(table.visible_tracks()) == 3
    table.set_query("Title 1")
    assert [track.title for track in table.visible_tracks()] == ["Title 1"]
    table.set_query("")
    table.set_filter_mode("Missing files")
    assert len(table.visible_tracks()) == 3
    table.set_filter_mode("All tracks")
    assert len(table.visible_tracks()) == 3
    assert table.select_path("/music/0.mp3")


def test_playlist_panel_search_moves_to_table(qt_app):
    from smart_audio_player.ui.widgets.playlist_panel import PlaylistPanel

    panel = PlaylistPanel()
    panel.set_tracks(build_tracks(), "")
    panel._apply_query()
    assert len(panel.table.visible_tracks()) == 3
    panel.search_input.setText("Title 2")
    panel._apply_query()
    assert [track.title for track in panel.table.visible_tracks()] == ["Title 2"]
    panel.filter_combo.setCurrentIndex(1)
    panel._on_filter_activated(1)
    assert panel.table._filter_mode == "Missing files"


def test_track_table_selection(qt_app):
    from smart_audio_player.ui.widgets.track_table import TrackTable

    table = TrackTable()
    table.set_tracks(build_tracks())
    table.view.selectRow(1)
    assert [track.title for track in table.selected_tracks()] == ["Title 1"]
    table.clear_selection()
    assert table.selected_tracks() == []


def test_track_table(qt_app):
    from smart_audio_player.ui.widgets.track_table import TrackTable

    view = TrackTable()
    view.set_tracks(build_tracks(), "/music/1.mp3")
    assert view.model.rowCount() == 3
    assert view.model.current_row() == 1
    view.set_tracks([], "")
    assert view.model.rowCount() == 0
    assert not view.view.isVisible()


def test_track_table_marks_current_track(qt_app):
    from PyQt5.QtCore import Qt as _Qt

    from smart_audio_player.ui.widgets.track_table import TrackTable

    view = TrackTable()
    tracks = build_tracks(3)
    view.set_tracks(tracks, tracks[1].path)
    assert view.model.data(view.model.index(1, 0), _Qt.DisplayRole) == ">"
    view.set_current_path(tracks[2].path)
    assert view.model.data(view.model.index(2, 0), _Qt.DisplayRole) == ">"
    assert view.model.data(view.model.index(1, 0), _Qt.DisplayRole) == "2"


def test_track_table_refreshes_missing_state(qt_app, tmp_path):
    from smart_audio_player.ui.widgets.track_table import TrackTable

    path = tmp_path / "song.mp3"
    path.write_bytes(b"data")
    track = Track(path=str(path))
    table = TrackTable()
    table.set_tracks([track])
    assert not track.missing
    path.unlink()
    table.set_tracks([track])
    assert track.missing is True
    table.set_filter_mode("Missing files")
    assert table.visible_tracks() == [track]


def test_volume_slider_reaches_service(qt_app, monkeypatch):
    from smart_audio_player.core.storage import Settings
    from smart_audio_player.player import PlayerService
    from smart_audio_player.ui.widgets.transport import TransportBar

    controller = PlayerService(Settings())
    bar = TransportBar()
    bar.volume_changed.connect(controller.set_volume)
    controller.volume_changed.connect(lambda value: bar.set_volume(value, False))
    bar.volume.slider.setValue(25)
    assert controller.volume == 25
    controller.set_volume(70)
    assert bar.volume.slider.value() == 70
    controller.shutdown()


def test_seek_slider_throttles_and_releases(qt_app):
    from PyQt5.QtCore import QPoint, Qt as _Qt
    from PyQt5.QtTest import QTest

    from smart_audio_player.ui.widgets.transport import TransportBar

    bar = TransportBar()
    bar.set_playback_active(True)
    bar.set_duration(200.0)
    requests = []
    finished = []
    bar.seek_requested.connect(requests.append)
    bar.seek_finished.connect(finished.append)
    slider = bar.seek
    slider.resize(300, 20)
    y = slider.height() // 2
    QTest.mousePress(slider, _Qt.LeftButton, _Qt.NoModifier, QPoint(20, y))
    for x in (40, 80, 120, 160):
        QTest.mouseMove(slider, QPoint(x, y))
    QTest.mouseRelease(slider, _Qt.LeftButton, _Qt.NoModifier, QPoint(160, y))
    assert requests
    assert finished
    assert bar._pending_position is None
    assert not bar._seek_hold.isActive()


def test_transport_resumes_position_updates_after_seek(qt_app):
    from smart_audio_player.ui.widgets.transport import TransportBar

    bar = TransportBar()
    bar.set_track(build_tracks(1)[0])
    bar.set_duration(100.0)
    bar._on_seek_requested(40.0)
    bar.set_position(41.0, 100.0)
    assert bar.position_label.text() == "0:40"
    bar._on_seek_finished(40.0)
    bar.set_position(55.0, 100.0)
    assert bar.position_label.text() == "0:55"


def test_transport_control_buttons_follow_playlist(qt_app):
    from smart_audio_player.ui.widgets.transport import TransportBar

    bar = TransportBar()
    bar.set_playlist_controls(False)
    assert not bar.next_button.isEnabled()
    assert not bar.previous_button.isEnabled()
    assert not bar.play_button.isEnabled()
    bar.set_playlist_controls(True)
    assert bar.next_button.isEnabled()
    assert bar.play_button.isEnabled()


def test_transport_keeps_labels_after_layout(qt_app):
    from smart_audio_player.ui.widgets.transport import TransportBar

    bar = TransportBar()
    bar.resize(1000, 120)
    bar.show()
    qt_app.processEvents()
    assert bar.info.title_label.text()
    assert bar.info.artist_label.text()


def test_transport_repeat_and_shuffle_state(qt_app):
    from smart_audio_player.ui.widgets.transport import TransportBar

    bar = TransportBar()
    bar.set_repeat("one")
    assert bar.repeat_button.isChecked()
    bar.set_repeat("off")
    assert not bar.repeat_button.isChecked()
    bar.set_shuffle(True)
    assert bar.shuffle_button.isChecked()
    assert "on" in bar.shuffle_button.toolTip()


def test_transport_stop_follows_loaded_track(qt_app):
    from smart_audio_player.ui.widgets.transport import TransportBar

    bar = TransportBar()
    bar.set_playlist_controls(True)
    bar.set_playback_active(True)
    assert bar.stop_button.isEnabled()
    bar.set_playback_active(False)
    assert not bar.stop_button.isEnabled()


def test_transport_buttons_keep_square_size(qt_app):
    from smart_audio_player.ui.widgets.transport import TransportBar

    bar = TransportBar()
    bar.resize(1160, 130)
    bar.show()
    qt_app.processEvents()
    for button in (bar.shuffle_button, bar.previous_button, bar.next_button,
                   bar.stop_button, bar.repeat_button):
        assert button.width() == button.height()
        assert button.width() >= 40
    assert bar.play_button.width() == bar.play_button.height()
    assert bar.play_button.width() >= 54
