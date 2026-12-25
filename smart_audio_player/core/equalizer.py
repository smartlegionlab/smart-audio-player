# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import subprocess
import threading
import time
from typing import Dict, List, Optional

BAND_NAMES = (
    "band0", "band1", "band2", "band3", "band4",
    "band5", "band6", "band7", "band8", "band9",
)
BAND_FREQUENCIES = (29, 59, 119, 237, 474, 947, 1900, 3800, 7500, 15000)


class Equalizer:
    def __init__(self, enabled: bool = False, gains: Optional[Dict[str, float]] = None):
        self.enabled = bool(enabled)
        self.gains = {name: 0.0 for name in BAND_NAMES}
        if gains:
            for name in BAND_NAMES:
                if name in gains:
                    self.gains[name] = float(gains[name])

    def gain(self, name: str) -> float:
        return self.gains.get(name, 0.0)

    def set_gain(self, name: str, value: float):
        if name in self.gains:
            self.gains[name] = max(-12.0, min(12.0, float(value)))

    def set_gains(self, gains: Dict[str, float]):
        for name, value in gains.items():
            self.set_gain(name, value)

    def set_enabled(self, enabled: bool):
        self.enabled = bool(enabled)

    def is_flat(self) -> bool:
        return all(abs(value) < 0.01 for value in self.gains.values())

    def effective(self, name: str) -> float:
        return self.gains.get(name, 0.0) if self.enabled else 0.0

    def to_dict(self) -> dict:
        return {"enabled": self.enabled, "gains": dict(self.gains)}


def pulse_volume_names() -> List[str]:
    try:
        result = subprocess.run(
            ["pactl", "list", "sink-inputs"],
            capture_output=True, text=True, timeout=2.0, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    names = []
    for line in result.stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("application.name ="):
            value = stripped.split("=", 1)[1].strip().strip('"')
            names.append(value)
    return names


def cleanup_pulse_streams(application: str = "Smart Audio Player") -> int:
    try:
        result = subprocess.run(
            ["pactl", "list", "short", "sink-inputs"],
            capture_output=True, text=True, timeout=2.0, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return 0
    removed = 0
    for line in result.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        if application.lower() not in line.lower():
            continue
        try:
            subprocess.run(
                ["pactl", "kill-sink-input", parts[0].strip()],
                capture_output=True, timeout=2.0, check=False,
            )
            removed += 1
        except (OSError, subprocess.SubprocessError):
            continue
    return removed


def cleanup_later(delay: float = 1.5, application: str = "Smart Audio Player"):
    timer = threading.Timer(delay, cleanup_pulse_streams, args=(application,))
    timer.daemon = True
    timer.start()
    return timer
