# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import faulthandler
import os
import sys
import threading
import time
import traceback
from pathlib import Path

WATCHDOG_ENV = "SMART_AUDIO_PLAYER_WATCHDOG"
DEFAULT_TIMEOUT = 5.0
DEFAULT_INTERVAL = 0.5


def is_enabled() -> bool:
    value = os.environ.get(WATCHDOG_ENV, "")
    return value.strip().lower() in ("1", "true", "yes", "on")


def log_path() -> Path:
    from .paths import cache_dir

    return Path(cache_dir()) / "main-thread-watchdog.log"


class MainThreadWatchdog:
    def __init__(self, timeout: float = DEFAULT_TIMEOUT,
                 interval: float = DEFAULT_INTERVAL, target=None):
        self.timeout = float(timeout)
        self.interval = float(interval)
        self.target = Path(target) if target else log_path()
        self._beat = time.monotonic()
        self._stop = threading.Event()
        self._thread = None
        self._reported = False

    def start(self):
        if self._thread is not None:
            return
        self._beat = time.monotonic()
        self._thread = threading.Thread(target=self._run, name="gui-watchdog", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def beat(self):
        self._beat = time.monotonic()
        self._reported = False

    def _run(self):
        while not self._stop.wait(self.interval):
            elapsed = time.monotonic() - self._beat
            if elapsed < self.timeout:
                continue
            if self._reported:
                continue
            self._reported = True
            self._dump(elapsed)

    def _dump(self, elapsed: float):
        lines = [f"--- main thread blocked for {elapsed:.1f} s ---"]
        try:
            main_frame = sys._current_frames().get(_main_thread_id(), None)
            if main_frame is not None:
                lines.extend(traceback.format_stack(main_frame))
        except Exception as error:
            lines.append(f"cannot read the main thread stack: {error}")
        lines.append("")
        try:
            self.target.parent.mkdir(parents=True, exist_ok=True)
            with self.target.open("a", encoding="utf-8") as handle:
                handle.write("\n".join(lines))
        except OSError:
            pass
        try:
            sys.stderr.write("\n".join(lines) + "\n")
            sys.stderr.flush()
        except (OSError, ValueError):
            pass


def _main_thread_id() -> int:
    return _MAIN_THREAD_ID[0]


_MAIN_THREAD_ID = [threading.main_thread().ident]


def install_faulthandler(timeout: int = 8) -> bool:
    try:
        stream = sys.stderr
        faulthandler.enable(file=stream, all_threads=True)
        faulthandler.dump_traceback_later(timeout, repeat=True, file=stream)
        return True
    except (RuntimeError, ValueError, OSError):
        return False


def start(timeout: float = DEFAULT_TIMEOUT) -> MainThreadWatchdog:
    watchdog = MainThreadWatchdog(timeout=timeout)
    watchdog.start()
    return watchdog
