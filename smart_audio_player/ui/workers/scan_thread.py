# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from typing import List, Optional

from PyQt5.QtCore import QThread, pyqtSignal
from PyQt5.QtWidgets import QWidget

from ...core.scanner import collect_files, read_tracks


class LibraryScanThread(QThread):
    progress = pyqtSignal(int, int, str)
    completed = pyqtSignal(list)
    failed = pyqtSignal(str)

    def __init__(self, sources, recursive: bool = True, parent=None):
        super().__init__(parent)
        self.sources = list(sources)
        self.recursive = bool(recursive)
        self._cancelled = False

    def stop(self):
        self._cancelled = True

    def run(self):
        try:
            files = collect_files(self.sources, recursive=self.recursive)
        except Exception as error:
            self.failed.emit(str(error))
            return
        if self._cancelled:
            self.completed.emit([])
            return
        total = len(files)
        tracks: List = []
        for index, path in enumerate(files, start=1):
            if self._cancelled:
                break
            try:
                tracks.append(read_tracks([path])[0])
            except Exception:
                continue
            self.progress.emit(index, total, str(path))
        self.completed.emit(tracks)


def start_scan(parent: QWidget, sources, recursive: bool,
               on_progress, on_finished, on_failed) -> LibraryScanThread:
    thread = LibraryScanThread(sources, recursive=recursive, parent=parent)
    thread.progress.connect(on_progress)
    thread.completed.connect(on_finished)
    thread.failed.connect(on_failed)
    thread.start()
    return thread
