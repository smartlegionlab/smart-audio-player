# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

import platform

from PyQt5.QtCore import PYQT_VERSION_STR, QT_VERSION_STR

from ...backends import BACKEND_AVAILABLE, BACKEND_NAME, backend_error
from ...core.storage import EQUALIZER_PRESETS
from ...core.track import SUPPORTED_EXTENSIONS
from ...meta import (
    __app_name__, __author_url__, __license__, __license_url__, __readme_url__,
    __repo_url__, __site_url__, __version__
)
from ...paths import cache_dir, config_dir
from ...theme import ModernDarkTheme
from .document_dialog import (
    DocumentDialog, bullets, heading, page, paragraph, table, title
)

DISCLAIMER_URL = f"{__repo_url__}/blob/master/DISCLAIMER.md"


def _link(url: str, text: str) -> str:
    return (f'<a href="{url}" style="color: {ModernDarkTheme.INFO_COLOR};'
            f' text-decoration: none;">{text}</a>')


def build_about_document() -> str:
    backend = BACKEND_NAME if BACKEND_AVAILABLE else "unavailable"
    body = [
        title(__app_name__, f"Version {__version__}  |  {__license__} license"),
        paragraph(
            "Desktop audio player for Linux. Reads audio files from user-selected "
            "folders, reads the tags, manages named playlists and "
            "playlist and controls playback through a GStreamer pipeline."
        ),
        heading("Capabilities"),
        bullets([
            "Named playlists filled by recursive folder scanning with tags read from the files",
            "Playlist with shuffle, repeat all, repeat one and manual reordering",
            "Embedded cover art, seek bar, volume and playback speed control",
            "10-band equalizer with presets",
            "Search and filters over the playlist, removal of missing files",
            "Playlist import and export in M3U8 format",
            "System tray icon with playback control and window restore",
            "Persistent settings, restored window layout and playback session",
        ]),
        heading("Environment"),
        table(
            [
                ["Application", __app_name__],
                ["Interface", f"PyQt5 {PYQT_VERSION_STR} (Qt {QT_VERSION_STR})"],
                ["Python", platform.python_version()],
                ["Platform", f"{platform.system()} {platform.release()}"],
                ["Audio backend", backend],
                ["Equalizer presets", str(len(EQUALIZER_PRESETS))],
                ["Formats", str(len(SUPPORTED_EXTENSIONS))],
            ],
            headers=["Component", "Value"],
        ),
        heading("Configuration"),
        table(
            [
                ["Settings", str(config_dir() / "settings.json")],
                ["Cache", str(cache_dir())],
            ],
            headers=["Item", "Path"],
        ),
        heading("Links"),
        table(
            [
                ["Website", _link(__site_url__, "smartlegionlab.github.io")],
                ["Repository", _link(__repo_url__, "smart-audio-player")],
                ["Documentation", _link(__readme_url__, "README.md")],
                ["Disclaimer", _link(DISCLAIMER_URL, "DISCLAIMER.md")],
                ["License", _link(__license_url__, f"{__license__} License")],
                ["Author", _link(__author_url__, "Alexander Suvorov")],
            ],
            headers=["Resource", "Address"],
            raw_columns=(1,),
        ),
        heading("Disclaimer"),
        paragraph(
            "The software is provided as is, without warranty of any kind. Playback "
            "depends on the installed GStreamer plugins and on the audio server of the "
            "session. Full terms are available in the disclaimer document."
        ),
        heading("Author"),
        paragraph(f"Copyright (c) 2026, Alexander Suvorov. All rights reserved."),
    ]
    if not BACKEND_AVAILABLE:
        body.append(heading("Audio backend"))
        body.append(paragraph(backend_error()))
    return page("".join(body))


class AboutDialog(DocumentDialog):
    def __init__(self, parent=None):
        super().__init__("About", build_about_document(), parent, width=780, height=680)
