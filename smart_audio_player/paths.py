# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os
from pathlib import Path

APP_ID = "smart-audio-player"
CONFIG_ENV = "SMART_AUDIO_PLAYER_CONFIG_DIR"
CACHE_ENV = "SMART_AUDIO_PLAYER_CACHE_DIR"


def config_dir() -> Path:
    override = os.environ.get(CONFIG_ENV)
    if override:
        return Path(override).expanduser()
    return Path.home() / ".config" / APP_ID


def cache_dir() -> Path:
    override = os.environ.get(CACHE_ENV)
    if override:
        return Path(override).expanduser()
    return Path.home() / ".cache" / APP_ID


def ensure_dir(path: Path) -> Path:
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def settings_path() -> Path:
    return config_dir() / "settings.json"


def session_path() -> Path:
    return cache_dir() / "session.json"


def legacy_library_cache_path() -> Path:
    return cache_dir() / "library.json"


def lock_path() -> Path:
    return cache_dir() / "smart-audio-player.lock"
