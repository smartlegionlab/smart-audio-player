#!/usr/bin/env python3
# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from PyQt5.QtWidgets import QApplication

from smart_audio_player.icons import write_icon_file


def main(argv=None) -> int:
    arguments = list(argv if argv is not None else sys.argv[1:])
    size = 256
    if arguments:
        try:
            size = max(16, int(arguments[0]))
        except ValueError:
            size = 256
    application = QApplication.instance() or QApplication([])
    target = PROJECT_ROOT / "data" / "icons" / "icon.png"
    if not write_icon_file(target, size):
        print(f"Cannot write the icon: {target}", file=sys.stderr)
        return 1
    print(f"Written: {target} ({size}x{size})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
