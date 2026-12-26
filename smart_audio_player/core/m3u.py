# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os
from pathlib import Path
from typing import Iterable, List, Optional

EXTENSION = ".m3u8"
HEADER = "#EXTM3U"
COMMENT = "#EXTINF:"


def _clean(text: str) -> str:
    return text.replace("\\", "\\\\").replace("\n", " ")


def export_playlist(path, tracks: Iterable) -> bool:
    target = Path(path)
    if target.suffix.lower() != EXTENSION:
        target = target.with_suffix(EXTENSION)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix(target.suffix + ".tmp")
        with temporary.open("w", encoding="utf-8") as handle:
            handle.write(HEADER + "\n")
            handle.write("#PLAYLIST: Smart Audio Player\n")
            for track in tracks:
                seconds = int(round(float(track.duration or 0)))
                handle.write(f"{COMMENT}{seconds},{_clean(track.caption)}\n")
                handle.write(track.path + "\n")
        os.replace(str(temporary), str(target))
        return True
    except (OSError, TypeError, ValueError):
        return False


def parse_playlist(path) -> List[str]:
    source = Path(path)
    if not source.is_file():
        return []
    try:
        raw = source.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    result = []
    base = source.parent
    for line in raw.splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        candidate = Path(entry)
        if not candidate.is_absolute():
            candidate = base / candidate
        result.append(str(candidate))
    return result


def resolve_existing(paths: Iterable[str]) -> List[str]:
    return [item for item in paths if os.path.isfile(item)]


def suggested_name(existing: Optional[str] = None) -> str:
    if existing:
        return str(existing)
    return "playlist"
