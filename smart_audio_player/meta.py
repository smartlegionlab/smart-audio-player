# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

__version__ = "0.1.0"
__app_name__ = "Smart Audio Player"
__package_name__ = "smart-audio-player"
__author__ = "Alexander Suvorov"
__copyright__ = "Copyright (c) 2026, Alexander Suvorov. All rights reserved."
__license__ = "BSD 3-Clause"
__author_url__ = "https://github.com/smartlegionlab"
__repo_url__ = "https://github.com/smartlegionlab/smart-audio-player"
__license_url__ = f"{__repo_url__}/blob/master/LICENSE"
__readme_url__ = f"{__repo_url__}#readme"
__site_url__ = "https://smartlegionlab.github.io/projects/smart-audio-player.html"
__description__ = "Audio player for Linux with named playlists and system tray control."


def app_version() -> str:
    return f"v{__version__}"
