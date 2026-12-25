#!/usr/bin/env python3
# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from smart_audio_player.app import main

if __name__ == "__main__":
    sys.exit(main())
