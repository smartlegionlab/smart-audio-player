# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from smart_audio_player.core.playlist import REPEAT_ALL, REPEAT_ONE
from smart_audio_player.core.ports import PAUSED, PLAYING, STOPPED
from smart_audio_player.core.storage import Settings
from smart_audio_player.core.track import Track
from smart_audio_player.player import PlayerService


class FakeAudio:
    name = "Fake"
    available = True

    def __init__(self):
        self.listener = None
        self.loaded = []
        self.state = STOPPED
        self.position_value = 0.0
        self.seeks = []
        self.volume = 80
        self.muted = False
        self.speed = 1.0
        self.equalizer = (False, {})
        self.uri = ""

    def set_listener(self, listener):
        self.listener = listener

    def _emit(self, name, *arguments):
        handler = getattr(self.listener, name, None)
        if handler is not None:
            handler(*arguments)

    def load(self, path: str, autoplay: bool = True) -> bool:
        self.loaded.append((path, autoplay))
        self.uri = path
        self.state = PLAYING if autoplay else PAUSED
        self._emit("on_audio_state", self.state)
        return True

    def play(self):
        self.state = PLAYING
        self._emit("on_audio_state", PLAYING)

    def pause(self):
        self.state = PAUSED
        self._emit("on_audio_state", PAUSED)

    def toggle(self):
        self.pause() if self.state == PLAYING else self.play()

    def stop(self):
        self.state = STOPPED
        self._emit("on_audio_state", STOPPED)

    def shutdown(self):
        self.state = STOPPED

    def position(self) -> float:
        return self.position_value

    def duration(self) -> float:
        return 0.0

    def seek(self, seconds: float, accurate: bool = False):
        self.seeks.append(seconds)
        self.position_value = seconds

    def set_volume(self, value: int):
        self.volume = int(value)

    def set_muted(self, muted: bool):
        self.muted = bool(muted)

    def set_speed(self, rate: float):
        self.speed = float(rate)

    def set_equalizer_enabled(self, enabled: bool, gains=None):
        self.equalizer = (bool(enabled), dict(gains or {}))

    def set_gain(self, name: str, value: float, enabled: bool = True):
        self.equalizer = (bool(enabled), {name: float(value)})

    @property
    def is_active(self) -> bool:
        return bool(self.uri)

    @property
    def last_error(self) -> str:
        return "audio failure"


def make_service(tmp_path, qt_app):
    audio = FakeAudio()
    service = PlayerService(Settings(), audio=audio)
    tracks = []
    for index in range(3):
        path = tmp_path / f"{index}.mp3"
        path.write_bytes(b"data")
        tracks.append(Track(path=str(path), title=f"T{index}", duration=20.0))
    return service, audio, tracks


def test_service_emits_signals(tmp_path, qt_app):
    service, audio, tracks = make_service(tmp_path, qt_app)
    states = []
    playlist_events = []
    service.state_changed.connect(states.append)
    service.playlist_changed.connect(lambda: playlist_events.append(1))
    service.set_playlist(tracks, 0)
    service.play_index(0)
    assert states == [PLAYING]
    assert playlist_events
    service.shutdown()


def test_service_persists_settings(tmp_path, qt_app):
    service, audio, tracks = make_service(tmp_path, qt_app)
    service.set_volume(42)
    assert service.settings.volume == 42
    service.set_repeat_mode(REPEAT_ALL)
    assert service.settings.repeat_mode == REPEAT_ALL
    service.set_shuffle(True)
    assert service.settings.shuffle is True
    service.set_speed(1.5)
    assert service.settings.speed == 1.5
    service.set_muted(True)
    assert service.settings.muted is True
    service.shutdown()


def test_service_position_timer(tmp_path, qt_app):
    service, audio, tracks = make_service(tmp_path, qt_app)
    positions = []
    service.position_changed.connect(lambda value, total: positions.append(value))
    service.play_tracks(tracks, 0)
    audio.position_value = 3.0
    service._on_tick()
    assert positions[-1] == 3.0
    service.stop()
    service._on_tick()
    assert len(positions) == 1
    service.shutdown()


def test_service_seek_and_repeat_cycle(tmp_path, qt_app):
    service, audio, tracks = make_service(tmp_path, qt_app)
    service.play_tracks(tracks, 0)
    service.seek(12.5)
    assert audio.seeks[-1] == 12.5
    assert service.repeat_mode == service.settings.repeat_mode
    service.cycle_repeat_mode()
    assert service.repeat_mode in (REPEAT_ALL, REPEAT_ONE)
    service.shutdown()


def test_service_equalizer_preset(tmp_path, qt_app):
    service, audio, tracks = make_service(tmp_path, qt_app)
    service.set_equalizer_preset("Rock", {"band0": 5.0})
    assert service.settings.equalizer_preset == "Rock"
    assert audio.equalizer[1]["band0"] == 5.0
    service.shutdown()


def test_service_shutdown_stops_audio(tmp_path, qt_app):
    service, audio, tracks = make_service(tmp_path, qt_app)
    service.play_tracks(tracks, 0)
    service.shutdown()
    assert audio.state == STOPPED


def test_service_playlists_lifecycle(tmp_path, qt_app):
    service, audio, tracks = make_service(tmp_path, qt_app)
    first = service.playlists.active_name
    assert service.playlists.names() == [first]
    service.set_playlist(tracks, 0)
    assert len(service.playlist) == 3
    second = service.create_playlist("Rock")
    assert second in service.playlists.names()
    assert service.playlists.active_name == second
    assert len(service.playlist) == 0
    assert service.activate_playlist(first)
    assert len(service.playlist) == 3
    assert service.rename_playlist(first, "Main")
    assert "Main" in service.playlists.names()
    assert service.delete_playlist("Rock")
    assert "Rock" not in service.playlists.names()
    service.shutdown()


def test_service_reset_clears_everything(tmp_path, qt_app):
    service, audio, tracks = make_service(tmp_path, qt_app)
    service.set_playlist(tracks, 0, activate=True)
    service.create_playlist("Rock")
    service.reset_all()
    assert len(service.playlists) == 1
    assert service.playlist.is_empty()
    assert service.current_track is None
    service.shutdown()


def test_service_restores_playlists(tmp_path, qt_app):
    service, audio, tracks = make_service(tmp_path, qt_app)
    service.set_playlist(tracks, 0)
    payload = service.save_playlists()
    service.reset_all()
    assert service.restore_playlists(payload)
    assert len(service.playlist) == 3
    service.shutdown()


def test_service_restore_skips_missing_files(tmp_path, qt_app):
    service, audio, tracks = make_service(tmp_path, qt_app)
    payload = {
        "version": 2,
        "active": "Playlist",
        "playlists": [{
            "name": "Playlist",
            "paths": ["/nonexistent/gone.mp3", tracks[0].path],
            "current": 0,
            "repeat": "off",
            "shuffle": False,
        }],
    }
    assert service.restore_playlists(payload)
    assert len(service.playlist) == 1
    service.shutdown()


def test_service_ignores_old_session_payload(tmp_path, qt_app):
    service, audio, tracks = make_service(tmp_path, qt_app)
    assert not service.restore_playlists({"playlist": [tracks[0].path]})
    assert service.playlist.is_empty()
    service.shutdown()
