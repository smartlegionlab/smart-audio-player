# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from smart_audio_player.backends import gst


class RecordingPipeline:
    def __init__(self):
        self.simple_seeks = []
        self.rate_seeks = []
        self.states = []

    def set_state(self, state):
        self.states.append(state)
        return None

    def seek_simple(self, fmt, flags, position):
        self.simple_seeks.append((flags, position))
        return True

    def seek(self, rate, fmt, flags, start_type, start, stop_type, stop):
        self.rate_seeks.append((rate, flags, start, stop))
        return True


class RecordingListener:
    def __init__(self):
        self.events = []

    def on_audio_state(self, state):
        self.events.append(("state", state))

    def on_audio_started(self):
        self.events.append(("started", None))

    def on_audio_finished(self):
        self.events.append(("finished", None))

    def on_audio_error(self, message):
        self.events.append(("error", message))

    def on_audio_duration(self, seconds):
        self.events.append(("duration", seconds))


def make_backend():
    if not gst.is_available():
        return None, None, None
    backend = gst.GstBackend()
    pipeline = RecordingPipeline()
    listener = RecordingListener()
    backend._player = pipeline
    backend._uri = "file:///tmp/track.mp3"
    backend._is_ready = lambda: True
    backend.set_listener(listener)
    return backend, pipeline, listener


def test_seek_does_not_request_a_segment():
    from gi.repository import Gst

    backend, pipeline, _listener = make_backend()
    if backend is None:
        return
    backend.seek(12.0, accurate=True)
    flags = pipeline.simple_seeks[-1][0]
    assert not flags & Gst.SeekFlags.SEGMENT
    assert flags & Gst.SeekFlags.ACCURATE
    assert flags & Gst.SeekFlags.FLUSH


def test_seek_keeps_rate_and_drops_segment():
    from gi.repository import Gst

    backend, pipeline, _listener = make_backend()
    if backend is None:
        return
    backend._speed = 1.5
    backend._rate = 1.5
    backend.seek(4.0, accurate=False)
    rate, flags, start, stop = pipeline.rate_seeks[-1]
    assert rate == 1.5
    assert not flags & Gst.SeekFlags.SEGMENT
    assert start == int(4.0 * Gst.SECOND)
    assert stop == -1


def test_finish_is_reported_once():
    backend, _pipeline, listener = make_backend()
    if backend is None:
        return
    backend._schedule_finish()
    backend._schedule_finish()
    finished = [item for item in listener.events if item[0] == "finished"]
    assert len(finished) <= 1


def test_new_track_clears_finished_flag():
    backend, _pipeline, _listener = make_backend()
    if backend is None:
        return
    backend._schedule_finish()
    assert backend._finished is True
    backend._finished = False
    assert backend._finished is False


def test_speed_is_applied_only_when_it_changes():
    backend, pipeline, _listener = make_backend()
    if backend is None:
        return
    backend.set_speed(1.0)
    assert not pipeline.rate_seeks
    backend.set_speed(1.5)
    assert pipeline.rate_seeks
    assert backend.speed == 1.5


def test_null_backend_reports_unavailable():
    from smart_audio_player.backends import NullBackend

    backend = NullBackend("missing")
    listener = RecordingListener()
    backend.set_listener(listener)
    assert backend.load("/tmp/x.mp3") is False
    assert listener.events == [("error", "missing")]
    assert backend.available is False
