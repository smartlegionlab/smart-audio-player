# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from smart_audio_player.core.playlist import (
    REPEAT_ALL, REPEAT_OFF, REPEAT_ONE, Playlist
)
from smart_audio_player.core.track import Track


def make_tracks(count=4):
    return [Track(path=f"/music/{index}.mp3", title=f"Track {index}")
            for index in range(count)]


def test_playlist_initial_state():
    playlist = Playlist()
    assert playlist.is_empty()
    assert playlist.current() is None
    assert playlist.next_index() is None
    assert playlist.previous_index() is None


def test_playlist_set_tracks_and_current():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(), start=2)
    assert len(playlist) == 4
    assert playlist.current_index == 2
    assert playlist.current().title == "Track 2"


def test_playlist_next_with_repeat_off():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(), start=3)
    assert playlist.next_index() is None
    assert playlist.go_next() is None


def test_playlist_next_with_repeat_all_wraps():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(), start=3)
    playlist.set_repeat_mode(REPEAT_ALL)
    assert playlist.next_index() == 0
    assert playlist.go_next().title == "Track 0"


def test_playlist_repeat_one_keeps_current():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(), start=1)
    playlist.set_repeat_mode(REPEAT_ONE)
    assert playlist.next_index(auto_advance=True) == 1
    assert playlist.go_next(automatic=True).title == "Track 1"
    assert playlist.next_index() == 2


def test_playlist_invalid_repeat_mode():
    playlist = Playlist()
    assert playlist.set_repeat_mode("broken") == REPEAT_OFF


def test_playlist_previous_wraps_with_repeat_all():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(), start=0)
    assert playlist.previous_index() is None
    playlist.set_repeat_mode(REPEAT_ALL)
    assert playlist.previous_index() == 3


def test_playlist_history():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(), start=0)
    playlist.go_next()
    playlist.go_next()
    assert playlist.current_index == 2
    playlist.go_previous()
    assert playlist.current_index == 1
    playlist.go_previous()
    assert playlist.current_index == 0


def test_playlist_set_index_tracks_history():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(), start=0)
    playlist.set_index(3)
    assert playlist.current_index == 3
    playlist.go_previous()
    assert playlist.current_index == 0
    assert playlist.previous_index() is None


def test_playlist_append_and_extend():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(2))
    assert playlist.append(Track(path="/music/x.mp3")) == 2
    assert playlist.extend([Track(path="/music/y.mp3")]) == [3]
    assert len(playlist) == 4
    assert playlist.current_index == 0


def test_playlist_append_on_empty_sets_current():
    playlist = Playlist()
    playlist.append(Track(path="/x.mp3"))
    assert playlist.current_index == 0


def test_playlist_insert_next():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(), start=1)
    inserted = playlist.insert_next([Track(path="/new.mp3")])
    assert inserted == [2]
    assert playlist.tracks()[2].path == "/new.mp3"
    assert playlist.current_index == 1


def test_playlist_insert_next_on_empty_sets_current():
    playlist = Playlist()
    playlist.insert_next([Track(path="/new.mp3")])
    assert playlist.current_index == 0
    assert playlist.current().path == "/new.mp3"


def test_playlist_remove_before_current():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(), start=2)
    removed = playlist.remove_at(0)
    assert removed.title == "Track 0"
    assert playlist.current_index == 1
    assert playlist.current().title == "Track 2"


def test_playlist_remove_current():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(), start=1)
    playlist.remove_at(1)
    assert playlist.current_index == 1
    assert playlist.current().title == "Track 2"


def test_playlist_remove_last_current():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(2), start=1)
    playlist.remove_at(1)
    assert playlist.current_index == 0
    assert playlist.current().title == "Track 0"


def test_playlist_remove_invalid_index():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(2))
    assert playlist.remove_at(10) is None


def test_playlist_move():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(), start=0)
    playlist.move(3, 0)
    assert playlist.tracks()[0].title == "Track 3"
    assert playlist.current_index == 1


def test_playlist_index_of():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(3))
    assert playlist.index_of("/music/1.mp3") == 1
    assert playlist.index_of("/music/unknown.mp3") == -1


def test_playlist_shuffle_moves_through_all():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(5), start=0)
    playlist.set_shuffle(True)
    visited = {playlist.current_index}
    for _ in range(4):
        index = playlist.next_index()
        visited.add(index)
        playlist.set_index(index)
    assert visited == {0, 1, 2, 3, 4}
    assert playlist.next_index() is None


def test_playlist_shuffle_single_track():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(1), start=0)
    playlist.set_shuffle(True)
    assert playlist.next_index() == 0


def test_playlist_peek():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(3), start=0)
    assert playlist.peek_next().title == "Track 1"
    assert playlist.peek_previous() is None


def test_playlist_remove_duplicates():
    first = Track(path="/a.mp3")
    playlist = Playlist()
    playlist.set_tracks([first, Track(path="/b.mp3"), Track(path="/a.mp3")], start=1)
    assert playlist.remove_duplicates() == 1
    assert len(playlist) == 2
    assert playlist.current().path == "/b.mp3"


def test_playlist_clear():
    playlist = Playlist()
    playlist.set_tracks(make_tracks())
    playlist.clear()
    assert playlist.is_empty()
    assert playlist.current() is None


def test_playlist_payload():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(2), start=1)
    playlist.set_shuffle(True)
    payload = playlist.to_payload()
    assert payload["current"] == 1
    assert payload["shuffle"] is True
    assert len(payload["paths"]) == 2


def test_playlist_remove_current_keeps_neighbour():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(3), start=1)
    playlist.remove_at(1)
    assert playlist.current_index == 1
    assert playlist.current().title == "Track 2"


def test_playlist_remove_updates_history():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(4), start=0)
    playlist.set_index(3)
    playlist.remove_at(0)
    assert playlist.current_index == 2
    assert playlist.previous_index() == 1


def test_playlist_dedupe_keeps_current_track():
    playlist = Playlist()
    tracks = [Track(path="/a.mp3"), Track(path="/b.mp3"), Track(path="/a.mp3")]
    playlist.set_tracks(tracks, start=1)
    assert playlist.remove_duplicates() == 1
    assert playlist.current().path == "/b.mp3"


def test_playlist_total_duration():
    playlist = Playlist()
    tracks = make_tracks(2)
    tracks[0].duration = 30.0
    tracks[1].duration = 12.5
    playlist.set_tracks(tracks)
    assert playlist.total_duration() == 42.5


def test_playlist_paths_and_contains():
    playlist = Playlist()
    playlist.set_tracks(make_tracks(3))
    assert playlist.paths() == ["/music/0.mp3", "/music/1.mp3", "/music/2.mp3"]
    assert playlist.contains_path("/music/1.mp3")
    assert not playlist.contains_path("/music/9.mp3")
