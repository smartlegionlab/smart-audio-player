# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os

from smart_audio_player.core.engine import PlaybackEngine
from smart_audio_player.core.playlist import REPEAT_ALL, REPEAT_OFF, REPEAT_ONE, Playlist
from smart_audio_player.core.ports import PAUSED, PLAYING, STOPPED
from smart_audio_player.core.track import Track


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
        self.failing_paths = set()

    def set_listener(self, listener):
        self.listener = listener

    def _emit(self, name, *arguments):
        handler = getattr(self.listener, name, None)
        if handler is not None:
            handler(*arguments)

    def load(self, path: str, autoplay: bool = True) -> bool:
        if path in self.failing_paths:
            return False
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
        self.uri = ""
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


class RecordingListener:
    def __init__(self):
        self.events = []

    def __getattr__(self, name):
        if name.startswith("on_"):
            return lambda *arguments: self.events.append((name, arguments))
        raise AttributeError(name)

    def names(self):
        return [name for name, _arguments in self.events]


def make_tracks(folder, count=3):
    tracks = []
    for index in range(count):
        path = folder / f"track{index}.mp3"
        path.write_bytes(b"data")
        tracks.append(Track(path=str(path), title=f"T{index}", duration=float(10 + index)))
    return tracks


def make_engine(folder, count=3):
    audio = FakeAudio()
    engine = PlaybackEngine(audio, Playlist(), track_exists=os.path.isfile)
    listener = RecordingListener()
    engine.set_listener(listener)
    return engine, audio, listener, make_tracks(folder, count)


def test_engine_starts_track(tmp_path):
    engine, audio, listener, tracks = make_engine(tmp_path)
    engine.set_playlist(tracks, 0)
    assert engine.play_index(1)
    assert audio.loaded[0][0] == tracks[1].path
    assert engine.current_track == tracks[1]
    assert engine.state == PLAYING
    assert "on_track_changed" in listener.names()
    assert "on_playlist_changed" in listener.names()


def test_engine_toggle_and_stop(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 0)
    engine.play_pause()
    assert engine.state == PAUSED
    engine.play_pause()
    assert engine.state == PLAYING
    engine.stop()
    assert engine.state == STOPPED
    engine.play_pause()
    assert engine.state == PLAYING
    assert len(audio.loaded) == 2


def test_engine_advances_on_finish(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 0)
    engine.on_audio_finished()
    assert engine.current_track == tracks[1]
    assert engine.playlist.current_index == 1


def test_engine_stops_at_end_without_repeat(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks[:1], 0)
    engine.set_repeat_mode(REPEAT_OFF)
    engine.on_audio_finished()
    assert audio.state == STOPPED


def test_engine_repeat_all_wraps(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 0)
    engine.set_repeat_mode(REPEAT_ALL)
    engine.play_index(2)
    engine.on_audio_finished()
    assert engine.playlist.current_index == 0


def test_engine_repeat_one_restarts(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 0)
    engine.set_repeat_mode(REPEAT_ONE)
    audio.seeks.clear()
    engine.on_audio_finished()
    assert audio.seeks[-1] == 0.0
    assert engine.playlist.current_index == 0


def test_engine_next_leaves_repeat_one(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 0)
    engine.set_repeat_mode(REPEAT_ONE)
    engine.next()
    assert engine.playlist.current_index == 1
    assert engine.current_track == tracks[1]


def test_engine_previous_moves_back_before_threshold(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 2)
    audio.position_value = 1.0
    engine.previous()
    assert engine.current_track == tracks[1]
    audio.position_value = 0.5
    engine.previous()
    assert engine.current_track == tracks[0]


def test_engine_previous_restarts_after_threshold(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 2)
    audio.position_value = 42.0
    audio.seeks.clear()
    assert engine.previous()
    assert engine.current_track == tracks[2]
    assert audio.seeks[-1] == 0.0
    audio.position_value = 0.0
    engine.previous()
    assert engine.current_track == tracks[1]


def test_engine_previous_at_start_without_repeat(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 0)
    engine.set_repeat_mode(REPEAT_OFF)
    assert not engine.has_previous
    assert not engine.previous()
    assert engine.current_track == tracks[0]


def test_engine_next_at_end_without_repeat(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 2)
    engine.set_repeat_mode(REPEAT_OFF)
    assert not engine.has_next
    engine.next()
    assert audio.state == STOPPED


def test_engine_steps_are_symmetric(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.set_repeat_mode(REPEAT_ALL)
    engine.play_tracks(tracks, 1)
    for expected in (2, 0, 1):
        engine.next()
        assert engine.playlist.current_index == expected
    engine.previous()
    assert engine.playlist.current_index == 0
    engine.previous()
    assert engine.playlist.current_index == 2


def test_engine_reports_missing_file(tmp_path):
    engine, audio, listener, tracks = make_engine(tmp_path)
    missing = Track(path=str(tmp_path / "gone.mp3"))
    engine.set_playlist([missing, tracks[0]], 0)
    assert not engine.play_index(0)
    assert "on_error" in listener.names()
    assert not audio.loaded


def test_engine_advances_after_audio_error(tmp_path):
    engine, audio, listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 0)
    audio.failing_paths.add(tracks[1].path)
    engine.on_audio_error("decoder failed")
    assert "on_error" in listener.names()
    assert engine.current_track == tracks[2]


def test_engine_volume_and_mute(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.set_volume(35)
    assert engine.volume == 35
    assert audio.volume == 35
    engine.change_volume(500)
    assert engine.volume == 100
    engine.toggle_mute()
    assert engine.muted is True
    assert audio.muted is True


def test_engine_speed_clamped(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.set_speed(5.0)
    assert engine.speed == 2.0
    engine.set_speed(0.1)
    assert engine.speed == 0.5
    assert audio.speed == 0.5


def test_engine_shuffle_and_repeat_cycle(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    assert engine.repeat_mode == REPEAT_OFF
    engine.cycle_repeat_mode()
    assert engine.repeat_mode == REPEAT_ALL
    engine.cycle_repeat_mode()
    assert engine.repeat_mode == REPEAT_ONE
    engine.cycle_repeat_mode()
    assert engine.repeat_mode == REPEAT_OFF
    engine.toggle_shuffle()
    assert engine.shuffle is True


def test_engine_add_and_insert_next(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks[:1], 0)
    engine.add_tracks(tracks[1:])
    assert len(engine.playlist) == 3
    engine.insert_next([Track(path=str(tmp_path / "extra.mp3"))])
    assert engine.playlist.tracks()[1].path.endswith("extra.mp3")


def test_engine_remove_and_clear(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.set_playlist(tracks, 0)
    engine.remove_at(0)
    assert len(engine.playlist) == 2
    engine.clear_playlist()
    assert engine.playlist.is_empty()
    assert engine.current_track is None


def test_engine_move_reorders(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.set_playlist(tracks, 0)
    engine.move_entry(2, 0)
    assert engine.playlist.tracks()[0] == tracks[2]


def test_engine_restore(tmp_path):
    engine, audio, listener, tracks = make_engine(tmp_path)
    engine.restore(tracks, current=tracks[2].path, position=5.0, autoplay=False)
    assert engine.playlist.current_index == 2
    assert engine.current_track == tracks[2]
    assert not audio.seeks
    engine.on_audio_started()
    assert audio.seeks[-1] == 5.0


def test_engine_restore_drops_pending_seek_for_another_track(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.restore(tracks, current=tracks[1].path, position=5.0, autoplay=False)
    engine.play_tracks(tracks, 0)
    audio.seeks.clear()
    engine.on_audio_started()
    assert not audio.seeks


def test_engine_set_playlist_with_activate_starts_track(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.set_playlist(tracks, 2, activate=True)
    assert engine.playlist.current_index == 2
    assert engine.current_track == tracks[2]
    assert audio.loaded[-1][0] == tracks[2].path


def test_engine_set_playlist_keeps_current_track(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 1)
    audio.position_value = 3.0
    engine.set_playlist(tracks, 0)
    assert engine.current_track == tracks[0]
    assert engine.playlist.current_index == 0
    assert audio.state == STOPPED


def test_engine_set_playlist_replaces_playing_track(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 0)
    other_path = tmp_path / "other.mp3"
    other_path.write_bytes(b"data")
    other = [Track(path=str(other_path), title="Other")]
    engine.set_playlist(other, 0)
    assert engine.current_track == other[0]
    assert audio.state == STOPPED


def test_engine_empty_playlist_message(tmp_path):
    audio = FakeAudio()
    engine = PlaybackEngine(audio, Playlist(), track_exists=os.path.isfile)
    listener = RecordingListener()
    engine.set_listener(listener)
    engine.play_pause()
    assert "on_message" in listener.names()


def test_engine_snapshot(tmp_path):
    engine, audio, _listener, tracks = make_engine(tmp_path)
    engine.play_tracks(tracks, 0)
    engine.set_volume(40)
    payload = engine.snapshot()
    assert payload["current"] == tracks[0].path
    assert payload["volume"] == 40
    assert payload["repeat"] == REPEAT_OFF


def test_engine_equalizer_applied(tmp_path):
    audio = FakeAudio()
    engine = PlaybackEngine(audio, Playlist(), track_exists=os.path.isfile,
                            equalizer_enabled=True,
                            equalizer_gains={"band0": 4.0})
    assert audio.equalizer[0] is True
    engine.set_equalizer_gain("band0", 6.0)
    assert audio.equalizer[1]["band0"] == 6.0


def test_collection_creates_and_switches():
    from smart_audio_player.core.collection import PlaylistCollection

    collection = PlaylistCollection()
    first = collection.ensure_active()
    assert collection.names() == ["Playlist"]
    second = collection.create("Rock")
    assert collection.names() == ["Playlist", "Rock"]
    assert collection.active_name == second
    assert collection.set_active("Playlist")
    assert collection.active() is first


def test_collection_renames_and_deletes():
    from smart_audio_player.core.collection import PlaylistCollection

    collection = PlaylistCollection()
    collection.ensure_active()
    collection.create("One")
    collection.create("Two")
    assert not collection.rename("One", "Two")
    assert collection.rename("One", "Main")
    assert collection.names() == ["Playlist", "Main", "Two"]
    assert collection.delete("Main")
    assert "Main" not in collection.names()


def test_collection_payload_roundtrip(tmp_path):
    from smart_audio_player.core.collection import PlaylistCollection
    from smart_audio_player.core.track import Track

    tracks = make_tracks(tmp_path, 2)
    collection = PlaylistCollection()
    playlist = collection.ensure_active()
    playlist.set_tracks(tracks, 1)
    collection.create("Empty")
    payload = collection.to_payload()
    restored = PlaylistCollection()
    assert restored.load_payload(payload, {track.path: track for track in tracks})
    assert restored.names() == ["Playlist", "Empty"]
    assert len(restored.get("Playlist")) == 2
    assert restored.get("Empty").is_empty()


def test_collection_keeps_current_after_missing_path(tmp_path):
    from smart_audio_player.core.collection import PlaylistCollection

    tracks = make_tracks(tmp_path, 2)
    payload = {
        "version": 2,
        "active": "Main",
        "playlists": [{
            "name": "Main",
            "paths": [str(tmp_path / "gone.mp3"), tracks[0].path, tracks[1].path],
            "current": 1,
            "repeat": "off",
            "shuffle": False,
        }],
    }
    collection = PlaylistCollection()
    assert collection.load_payload(payload, {track.path: track for track in tracks})
    assert collection.active().current() == tracks[0]
