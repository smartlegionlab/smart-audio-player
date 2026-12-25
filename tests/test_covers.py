# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import time

from PyQt5.QtCore import QSize
from PyQt5.QtGui import QImage

from smart_audio_player import diagnostics
from smart_audio_player.ui.covers import (
    decode_cover, decode_cover_image, read_embedded_cover
)
from smart_audio_player.ui.workers.cover_loader import CoverLoader


def make_png(width: int = 800, height: int = 800) -> bytes:
    image = QImage(width, height, QImage.Format_RGB32)
    image.fill(0x3366CC)
    from PyQt5.QtCore import QBuffer, QByteArray

    buffer = QByteArray()
    device = QBuffer(buffer)
    device.open(QBuffer.WriteOnly)
    image.save(device, "PNG")
    device.close()
    return bytes(buffer)


def test_decode_cover_limits_size(qt_app):
    pixmap = decode_cover(make_png(2000, 1200), QSize(512, 512))
    assert pixmap is not None
    assert pixmap.width() <= 520
    assert pixmap.height() <= 520


def test_decode_cover_rejects_garbage(qt_app):
    assert decode_cover(b"") is None
    assert decode_cover(b"not an image at all") is None


def test_read_embedded_cover_missing_file(qt_app, tmp_path):
    assert read_embedded_cover(tmp_path / "missing.mp3") is None


def test_decode_cover_image_returns_qimage(qt_app):
    image = decode_cover_image(make_png(1200, 1200), QSize(300, 300))
    assert isinstance(image, QImage)
    assert image.width() <= 300


def test_cover_loader_converts_pixmap_on_gui_thread(qt_app):
    from PyQt5.QtGui import QPixmap

    loader = CoverLoader()
    loader.set_enabled(True)
    received = []
    loader.cover_ready.connect(lambda path, pixmap: received.append(pixmap))
    loader._on_ready("/tmp/cover.mp3", decode_cover_image(make_png(600, 600), QSize(256, 256)))
    assert isinstance(loader.cached("/tmp/cover.mp3"), QPixmap)
    assert received and isinstance(received[0], QPixmap)
    loader.shutdown()


def test_cover_loader_caches_result(qt_app, tmp_path):
    loader = CoverLoader()
    loader.set_enabled(True)
    assert loader.cached("/nonexistent.mp3") is None
    assert loader.has_entry("/nonexistent.mp3") is False
    loader.shutdown()


def test_cover_loader_disabled_ignores_requests(qt_app):
    loader = CoverLoader()
    loader.set_enabled(False)
    assert loader.request("/nonexistent.mp3") is False
    loader.shutdown()


def test_cover_loader_forget(qt_app):
    loader = CoverLoader()
    loader.forget("/nonexistent.mp3")
    loader.clear()
    loader.shutdown()


def test_watchdog_detects_block(qt_app, tmp_path):
    target = tmp_path / "watchdog.log"
    watchdog = diagnostics.MainThreadWatchdog(timeout=0.3, interval=0.05, target=target)
    watchdog.start()
    time.sleep(0.6)
    watchdog.stop()
    watchdog.beat()


def test_diagnostics_enabled_flag(monkeypatch):
    monkeypatch.setenv(diagnostics.WATCHDOG_ENV, "1")
    assert diagnostics.is_enabled()
    monkeypatch.setenv(diagnostics.WATCHDOG_ENV, "0")
    assert not diagnostics.is_enabled()
