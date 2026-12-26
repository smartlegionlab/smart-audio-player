# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from typing import TYPE_CHECKING, Dict, List, Optional

if TYPE_CHECKING:
    from .track import Track

from .playlist import Playlist

DEFAULT_NAME = "Playlist"


class PlaylistCollection:
    def __init__(self):
        self._playlists: Dict[str, Playlist] = {}
        self._order: List[str] = []
        self._active = ""

    def __len__(self) -> int:
        return len(self._order)

    def __iter__(self):
        return iter(self.names())

    def names(self) -> List[str]:
        return list(self._order)

    def is_empty(self) -> bool:
        return not self._order

    @property
    def active_name(self) -> str:
        return self._active

    def active(self) -> Optional[Playlist]:
        return self._playlists.get(self._active)

    def get(self, name: str) -> Optional[Playlist]:
        return self._playlists.get(name)

    def exists(self, name: str) -> bool:
        return name in self._playlists

    def suggest_name(self, base: str = DEFAULT_NAME) -> str:
        base = (base or DEFAULT_NAME).strip() or DEFAULT_NAME
        if base not in self._playlists:
            return base
        index = 2
        while f"{base} {index}" in self._playlists:
            index += 1
        return f"{base} {index}"

    def create(self, name: Optional[str] = None, activate: bool = True) -> str:
        title = self.suggest_name(name or DEFAULT_NAME)
        self._playlists[title] = Playlist()
        self._order.append(title)
        if activate or not self._active:
            self._active = title
        return title

    def ensure_active(self) -> Playlist:
        playlist = self.active()
        if playlist is not None:
            return playlist
        name = self.create(DEFAULT_NAME, activate=True)
        return self._playlists[name]

    def rename(self, old: str, new: str) -> bool:
        if old not in self._playlists or not new:
            return False
        target = new.strip()
        if not target or target == old:
            return target == old
        if target in self._playlists:
            return False
        playlist = self._playlists.pop(old)
        position = self._order.index(old)
        self._playlists[target] = playlist
        self._order[position] = target
        if self._active == old:
            self._active = target
        return True

    def delete(self, name: str) -> bool:
        if name not in self._playlists:
            return False
        position = self._order.index(name)
        self._playlists.pop(name)
        self._order.pop(position)
        if self._active == name:
            if not self._order:
                self._active = ""
            else:
                self._active = self._order[min(position, len(self._order) - 1)]
        return True

    def set_active(self, name: str) -> bool:
        if name not in self._playlists:
            return False
        self._active = name
        return True

    def clear_all(self):
        for playlist in self._playlists.values():
            playlist.clear()
        self._playlists.clear()
        self._order.clear()
        self._active = ""

    def to_payload(self) -> dict:
        return {
            "version": 2,
            "active": self._active,
            "playlists": [
                {
                    "name": name,
                    "paths": self._playlists[name].paths(),
                    "current": self._playlists[name].current_index,
                    "repeat": self._playlists[name].repeat_mode,
                    "shuffle": self._playlists[name].shuffle,
                }
                for name in self._order
            ],
        }

    def load_payload(self, payload: dict, tracks: Dict[str, "Track"]) -> bool:
        if not isinstance(payload, dict):
            return False
        entries = payload.get("playlists")
        if not isinstance(entries, list):
            return False
        self.clear_all()
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            name = str(entry.get("name") or "").strip()
            if not name or name in self._playlists:
                continue
            paths = entry.get("paths")
            if not isinstance(paths, list):
                continue
            playlist = Playlist()
            resolved = [tracks[path] for path in paths if path in tracks]
            playlist.set_tracks(resolved, 0)
            index = entry.get("current")
            if isinstance(index, int) and not isinstance(index, bool) \
                    and 0 <= index < len(paths):
                resolved_index = playlist.index_of(paths[index])
                if resolved_index >= 0:
                    playlist.set_index(resolved_index)
            playlist.set_repeat_mode(str(entry.get("repeat") or "off"))
            playlist.set_shuffle(bool(entry.get("shuffle")))
            self._playlists[name] = playlist
            self._order.append(name)
        active = payload.get("active")
        if isinstance(active, str) and active in self._playlists:
            self._active = active
        elif self._order:
            self._active = self._order[0]
        return bool(self._order)

