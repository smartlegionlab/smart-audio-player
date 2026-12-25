# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os
import threading
from pathlib import Path
from typing import Callable, Iterable, List, Optional, Sequence

from .metadata import read_track
from .track import Track, is_supported

IGNORED_DIRECTORIES = frozenset({
    ".git", ".svn", ".hg", "__pycache__", "node_modules", ".cache",
    ".trash", ".Trash", "$RECYCLE.BIN", "System Volume Information",
})


def iter_audio_files(root, recursive: bool = True) -> Iterable[Path]:
    base = Path(root)
    if base.is_file():
        if is_supported(base):
            yield base
        return
    if not base.is_dir():
        return
    if recursive:
        for current, directories, files in os.walk(str(base), followlinks=False):
            directories[:] = sorted(
                name for name in directories
                if not name.startswith(".") and name not in IGNORED_DIRECTORIES
            )
            for name in sorted(files):
                if name.startswith("."):
                    continue
                candidate = Path(current) / name
                if is_supported(candidate):
                    yield candidate
    else:
        for candidate in sorted(base.iterdir()):
            if candidate.is_file() and not candidate.name.startswith(".") \
                    and is_supported(candidate):
                yield candidate


def collect_files(sources: Sequence, recursive: bool = True) -> List[Path]:
    seen = set()
    result = []
    for source in sources:
        for candidate in iter_audio_files(source, recursive=recursive):
            key = str(candidate.resolve())
            if key in seen:
                continue
            seen.add(key)
            result.append(candidate)
    return result


def read_tracks(paths: Sequence, progress: Optional[Callable[[int, int, str], None]] = None,
                stop_event: Optional[threading.Event] = None) -> List[Track]:
    items = list(paths)
    total = len(items)
    tracks = []
    for index, path in enumerate(items, start=1):
        if stop_event is not None and stop_event.is_set():
            break
        try:
            track = read_track(path)
        except Exception:
            track = Track.from_path(path)
        tracks.append(track)
        if progress is not None:
            progress(index, total, str(path))
    return tracks
