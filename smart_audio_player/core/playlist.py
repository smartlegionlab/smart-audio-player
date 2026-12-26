# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import random
from typing import Iterable, List, Optional, Sequence

from .track import Track

REPEAT_OFF = "off"
REPEAT_ALL = "all"
REPEAT_ONE = "one"
REPEAT_MODES = (REPEAT_OFF, REPEAT_ALL, REPEAT_ONE)


class Playlist:
    def __init__(self, tracks: Optional[Iterable[Track]] = None,
                 repeat_mode: str = REPEAT_OFF, shuffle: bool = False):
        self._tracks: List[Track] = []
        self._history: List[int] = []
        self._current = -1
        self._repeat = REPEAT_OFF
        self._shuffle = False
        self._pool: List[int] = []
        self.set_repeat_mode(repeat_mode)
        if tracks:
            self.set_tracks(tracks, 0)
        self.set_shuffle(shuffle)

    def __len__(self) -> int:
        return len(self._tracks)

    def __iter__(self):
        return iter(self._tracks)

    def __contains__(self, track) -> bool:
        return self.index_of(getattr(track, "path", track)) >= 0

    def tracks(self) -> List[Track]:
        return list(self._tracks)

    def paths(self) -> List[str]:
        return [track.path for track in self._tracks]

    def is_empty(self) -> bool:
        return not self._tracks

    def has_tracks(self) -> bool:
        return bool(self._tracks)

    def total_duration(self) -> float:
        return sum(float(track.duration or 0.0) for track in self._tracks)

    def index_of(self, path) -> int:
        key = str(path)
        for index, track in enumerate(self._tracks):
            if track.path == key:
                return index
        return -1

    def contains_path(self, path) -> bool:
        return self.index_of(path) >= 0

    @property
    def repeat_mode(self) -> str:
        return self._repeat

    @property
    def shuffle(self) -> bool:
        return self._shuffle

    @property
    def current_index(self) -> int:
        return self._current

    def current(self) -> Optional[Track]:
        if 0 <= self._current < len(self._tracks):
            return self._tracks[self._current]
        return None

    def set_repeat_mode(self, mode: str) -> str:
        self._repeat = mode if mode in REPEAT_MODES else REPEAT_OFF
        return self._repeat

    def set_shuffle(self, enabled: bool):
        enabled = bool(enabled)
        if enabled == self._shuffle:
            if enabled:
                self._rebuild_pool()
            return
        self._shuffle = enabled
        self._pool = []
        if enabled:
            self._rebuild_pool()

    def clear(self):
        self._tracks = []
        self._history = []
        self._pool = []
        self._current = -1

    def set_tracks(self, tracks: Sequence[Track], start: int = 0):
        self._tracks = list(tracks)
        self._history = []
        if not self._tracks:
            self._current = -1
        elif 0 <= start < len(self._tracks):
            self._current = start
        else:
            self._current = 0
        self._pool = []
        if self._shuffle:
            self._rebuild_pool()

    def append(self, track: Track) -> int:
        self._tracks.append(track)
        if self._current < 0:
            self._current = 0
        if self._shuffle:
            self._rebuild_pool()
        return len(self._tracks) - 1

    def extend(self, tracks: Iterable[Track]) -> List[int]:
        added = []
        for track in tracks:
            added.append(self.append(track))
        return added

    def insert_next(self, tracks: Sequence[Track]) -> List[int]:
        if not tracks:
            return []
        insert_at = self._current + 1 if self._current >= 0 else 0
        for offset, track in enumerate(tracks):
            self._tracks.insert(insert_at + offset, track)
        if self._current < 0:
            self._current = insert_at
        self._history = [value + len(tracks) if value >= insert_at else value
                         for value in self._history]
        self._pool = []
        if self._shuffle:
            self._rebuild_pool()
        return list(range(insert_at, insert_at + len(tracks)))

    def remove_at(self, index: int) -> Optional[Track]:
        if not 0 <= index < len(self._tracks):
            return None
        removed = self._tracks.pop(index)
        self._history = [value for value in self._history if value != index]
        self._history = [value - 1 if value > index else value for value in self._history]
        if index < self._current:
            self._current -= 1
        elif index == self._current:
            self._current = min(index, len(self._tracks) - 1)
        self._pool = []
        if self._shuffle:
            self._rebuild_pool()
        return removed

    def move(self, source: int, target: int) -> bool:
        if not 0 <= source < len(self._tracks):
            return False
        if not 0 <= target < len(self._tracks):
            return False
        if source == target:
            return False
        track = self._tracks.pop(source)
        self._tracks.insert(target, track)
        self._history = []
        if self._current == source:
            self._current = target
        elif source < self._current <= target:
            self._current -= 1
        elif target <= self._current < source:
            self._current += 1
        self._pool = []
        if self._shuffle:
            self._rebuild_pool()
        return True

    def remove_duplicates(self) -> int:
        seen = set()
        unique = []
        for track in self._tracks:
            if track.path in seen:
                continue
            seen.add(track.path)
            unique.append(track)
        removed = len(self._tracks) - len(unique)
        if not removed:
            return 0
        current = self.current()
        self._tracks = unique
        self._current = self.index_of(current.path) if current is not None else -1
        if self._current < 0 and self._tracks:
            self._current = 0
        self._history = []
        self._pool = []
        if self._shuffle:
            self._rebuild_pool()
        return removed

    def set_index(self, index: int) -> Optional[Track]:
        if not 0 <= index < len(self._tracks):
            return None
        if index != self._current and self._current >= 0:
            self._history.append(self._current)
        self._current = index
        if self._shuffle:
            self._pool = [value for value in self._pool if value != index]
        return self.current()

    def next_index(self, auto_advance: bool = False) -> Optional[int]:
        if not self._tracks:
            return None
        if self._repeat == REPEAT_ONE and auto_advance:
            return self._current if self._current >= 0 else 0
        if self._shuffle:
            return self._shuffle_next()
        if self._current + 1 < len(self._tracks):
            return self._current + 1
        if self._repeat == REPEAT_ALL:
            return 0
        return None

    def previous_index(self) -> Optional[int]:
        if not self._tracks:
            return None
        if self._history:
            return self._history[-1]
        if self._current > 0:
            return self._current - 1
        if self._repeat == REPEAT_ALL:
            return len(self._tracks) - 1
        return None

    def peek_next(self) -> Optional[Track]:
        index = self.next_index(auto_advance=True)
        return self._tracks[index] if index is not None else None

    def peek_previous(self) -> Optional[Track]:
        index = self.previous_index()
        return self._tracks[index] if index is not None else None

    def go_next(self, automatic: bool = False) -> Optional[Track]:
        if automatic and self._repeat == REPEAT_ONE:
            return self.current()
        index = self.next_index()
        if index is None:
            return None
        if 0 <= self._current < len(self._tracks) and self._current != index:
            self._history.append(self._current)
        self._current = index
        if self._shuffle:
            self._pool = [value for value in self._pool if value != index]
        return self.current()

    def go_previous(self) -> Optional[Track]:
        index = self.previous_index()
        if index is None:
            return None
        if self._history and self._history[-1] == index:
            self._history.pop()
        self._current = index
        return self.current()

    def _rebuild_pool(self):
        pool = [index for index in range(len(self._tracks)) if index != self._current]
        random.shuffle(pool)
        self._pool = pool

    def _shuffle_next(self) -> Optional[int]:
        while self._pool:
            candidate = self._pool.pop(0)
            if 0 <= candidate < len(self._tracks) and candidate != self._current:
                return candidate
        if self._repeat == REPEAT_ALL and len(self._tracks) > 1:
            self._rebuild_pool()
            if self._pool:
                return self._pool.pop(0)
        if len(self._tracks) == 1:
            return 0
        return None

    def to_payload(self) -> dict:
        return {
            "paths": self.paths(),
            "current": self._current,
            "repeat": self._repeat,
            "shuffle": self._shuffle,
        }
