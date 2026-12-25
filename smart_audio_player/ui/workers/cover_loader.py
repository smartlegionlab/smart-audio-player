# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from collections import OrderedDict
from typing import Optional

from PyQt5.QtCore import QObject, QRunnable, QSize, QThreadPool, pyqtSignal

from ...core.metadata import read_cover
from ..covers import decode_cover_image, target_size, to_pixmap

CACHE_LIMIT = 96


class _Signals(QObject):
    ready = pyqtSignal(str, object)


class _CoverTask(QRunnable):
    def __init__(self, path: str, signals: _Signals, target: Optional[QSize] = None):
        super().__init__()
        self.path = path
        self.signals = signals
        self.target = target

    def run(self):
        image = None
        try:
            data = read_cover(self.path)
        except Exception:
            data = None
        if data:
            try:
                image = decode_cover_image(data, self.target)
            except Exception:
                image = None
        try:
            self.signals.ready.emit(self.path, image)
        except RuntimeError:
            return


class CoverLoader(QObject):
    cover_ready = pyqtSignal(str, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cache = OrderedDict()
        self._pending = set()
        self._signals = _Signals()
        self._signals.ready.connect(self._on_ready)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)
        self._enabled = True

    def set_enabled(self, enabled: bool):
        self._enabled = bool(enabled)
        if not enabled:
            self.clear()

    @property
    def enabled(self) -> bool:
        return self._enabled

    def cached(self, path: str):
        if path in self._cache:
            self._cache.move_to_end(path)
            return self._cache[path]
        return None

    def has_entry(self, path: str) -> bool:
        return path in self._cache

    def request(self, path: str) -> bool:
        if not path or not self._enabled:
            return False
        if path in self._cache or path in self._pending:
            return False
        self._pending.add(path)
        task = _CoverTask(path, self._signals, target_size())
        self._pool.start(task)
        return True

    def cancel_pending(self):
        self._pool.clear()
        self._pending.clear()

    def clear(self):
        self.cancel_pending()
        self._cache.clear()

    def forget(self, path: str):
        self._cache.pop(path, None)

    def shutdown(self):
        self.cancel_pending()
        self._cache.clear()
        try:
            self._pool.waitForDone(1500)
        except RuntimeError:
            pass

    def _on_ready(self, path: str, image):
        self._pending.discard(path)
        if not self._enabled:
            return
        pixmap = to_pixmap(image)
        if pixmap is None:
            return
        self._cache[path] = pixmap
        self._cache.move_to_end(path)
        while len(self._cache) > CACHE_LIMIT:
            self._cache.popitem(last=False)
        try:
            self.cover_ready.emit(path, pixmap)
        except RuntimeError:
            return
