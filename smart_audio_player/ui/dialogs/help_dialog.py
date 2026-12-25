# Copyright (c) 2026, Alexander Suvorov. All rights reserved.
# License: BSD 3-Clause, see LICENSE file.

from ...core.storage import EQUALIZER_PRESETS
from ...core.track import SUPPORTED_EXTENSIONS
from ...meta import __app_name__
from ...paths import cache_dir, config_dir
from .document_dialog import (
    DocumentDialog, bullets, heading, numbered, page, paragraph, table, title
)


def build_help_document() -> str:
    formats = ", ".join(sorted(ext.lstrip(".").upper() for ext in SUPPORTED_EXTENSIONS))
    presets = ", ".join(EQUALIZER_PRESETS.keys())
    body = [
        title(__app_name__, "Reference for the audio player"),
        heading("Overview"),
        paragraph(
            "The application plays files through a GStreamer pipeline. Tracks are added "
            "to a playlist by scanning a folder or by picking files; the player keeps the "
            "playlists between launches. Closing the window hides it to the system tray; "
            "playback continues. The exit command is available from the tray menu and "
            "from the File menu."
        ),
        table(
            [
                ["Playlist", "Ordered list of tracks built from a folder or from picked "
                             "files; metadata is read from the file tags"],
                ["Playlists", "Any number of named playlists; the active one is shown in "
                              "the table and is played by the transport"],
                ["Audio backend", "GStreamer playbin with equalizer-10bands as an audio "
                                  "filter and autoaudiosink as the output"],
                ["Settings", str(config_dir() / "settings.json")],
                ["Session", str(cache_dir() / "session.json")],
                ["Reset", "File -> Reset Application drops every playlist and every "
                          "setting and returns the player to its first-run state"],
            ],
            headers=["Item", "Behavior"],
        ),
        heading("Adding music"),
        numbered([
            "Press **Add Folder** above the playlist table, or use "
            "**File -> Add Folder** (`Ctrl+O`). The scanned tracks are appended to the "
            "active playlist.",
            "Select a folder. Subfolders are included when recursive scanning is enabled "
            "in Settings.",
            "Individual files are appended with **File -> Add Files** "
            "(`Ctrl+Shift+O`).",
            "Scanning runs in a background thread; the status bar reports progress.",
            "**Remove** drops the selection, **Clear** empties the playlist, "
            "**File -> Reset Application** returns the player to its first-run state.",
        ]),
        paragraph(
            "Supported containers: " + formats + ". The actual decoding depends on the "
            "installed GStreamer plugins; the list shows containers the application "
            "recognizes, not a guarantee of a decoder."
        ),
        heading("Playlist table"),
        table(
            [
                ["#", "Position in the current view; the current track is marked"],
                ["Title", "Tag title, otherwise the file name without extension"],
                ["Artist", "Tag artist"],
                ["Album", "Tag album"],
                ["Year", "Tag year, reduced to four digits"],
                ["Genre", "Tag genre"],
                ["Time", "Duration reported by the decoder"],
                ["Format", "Container extension in upper case"],
            ],
            headers=["Column", "Meaning"],
        ),
        bullets([
            "Double-click plays the track inside the filtered view.",
            "The search field matches title, artist, album, genre, year and file name "
            "case-insensitively after a short typing delay.",
            "The filter selector limits the view to all tracks, missing files, recently "
            "added files or the hundred longest tracks.",
            "Multiple selection with `Ctrl` and `Shift` feeds every batch action.",
            "The context menu plays, adds to the playlist, inspects, reveals or removes the selection "
            "and can filter the view by the album or artist of the current track.",
        ]),
        heading("Playback"),
        table(
            [
                ["`Play / Pause`", "Start or pause the current track; without a current "
                                   "track it starts the first playlist entry"],
                ["`Previous`", "Restart the track when more than three seconds elapsed, "
                               "otherwise move to the previous playlist entry"],
                ["`Next`", "Move to the next playlist entry; respects shuffle and repeat"],
                ["`Stop`", "Stop playback and release the pipeline"],
                ["`Shuffle`", "Random order for the next tracks; the played history is "
                              "kept for Previous"],
                ["`Repeat`", "Cycle through repeat off, repeat all and repeat one"],
                ["Seek bar", "Click or drag to seek; the wheel moves five seconds"],
                ["Volume", "0 to 100 percent with a square-law mapping; the mute button "
                           "keeps the previous level"],
            ],
            headers=["Control", "Behavior"],
        ),
        paragraph(
            "A file that disappeared from the disk is re-read once. If it is still "
            "missing the application reports the error and advances to the next playlist "
            "entry instead of stopping."
        ),
        heading("Playlist"),
        paragraph(
            "The playlist panel is a tab of the workspace. The current entry is marked with "
            "`>`. Double-click plays an entry immediately, the toolbar buttons move the "
            "selection, remove entries, clear the playlist or export it to an M3U8 file."
        ),
        heading("Equalizer"),
        paragraph(
            "Ten bands from 29 Hz to 15 kHz with a gain range of -12 dB to +12 dB. The "
            "equalizer is applied as an audio filter of the pipeline, so a change takes "
            "effect during playback. The preset list contains: " + presets +
            ". Moving any band switches the preset to Custom."
        ),
        heading("Layout"),
        bullets([
            "**View -> Header Bar** (`Ctrl+H`) shows or hides the header with the "
            "application title.",
            "**View -> Details Panel** (`Ctrl+D`) shows or hides the track details panel.",
            "**View -> Statistics Bar** (`Ctrl+B`) shows or hides the counters in the "
            "status bar.",
            "**Playlist -> New Playlist** (`Ctrl+N`) creates another playlist.",
            "**View -> Reset Layout** restores the default panel visibility and splitter "
            "widths.",
            "Window geometry, splitter position and panel visibility are restored on the "
            "next start.",
        ]),
        heading("System tray"),
        bullets([
            "Closing the window hides it to the tray; playback is not interrupted.",
            "A left click on the tray icon restores the window.",
            "The context menu exposes play, pause, previous, next, stop, shuffle, repeat, "
            "mute, volume presets, the current folder, the equalizer, settings, about and "
            "the exit command.",
            "The tray icon carries a state marker: green for playing, yellow for paused, "
            "grey for stopped and red for an error.",
            "Closing to the tray can be disabled in Settings; the exit command then "
            "terminates the application from the window as well.",
        ]),
        heading("Keyboard shortcuts"),
        paragraph(
            "The complete list with all registered combinations is available in "
            "**Help -> Keyboard Shortcuts** (`Ctrl+/`)."
        ),
        heading("Troubleshooting"),
        bullets([
            "**No sound** - check the volume of the application, the mute state and the "
            "output device of the session.",
            "**Playback error on start** - the container needs a GStreamer plugin that is "
            "not installed, or the file is damaged. Install the plugin packages of the "
            "distribution.",
            "**Empty playlist after restart** - the tracks are stored in the session "
            "file; a folder removed from the disk is kept but its tracks are reported as "
            "missing.",
            "**Duplicate tracks** - the same folder added twice is ignored; use "
            "**Playlist -> Remove Duplicates** for the playlist.",
            "**Audio backend unavailable** - PyGObject or GStreamer is missing. Install "
            "`python3-gi`, `gir1.2-gstreamer-1.0` and `gstreamer1.0-plugins-good`.",
        ]),
        heading("Data safety"),
        bullets([
            "The application never modifies audio files, only reads them.",
            "Removing a track from a playlist affects the playlist only; the file "
            "stays on the disk.",
            "The settings and the cache can be removed by deleting the directories "
            "listed above.",
        ]),
    ]
    return page("".join(body))


class HelpDialog(DocumentDialog):
    def __init__(self, parent=None):
        super().__init__("Help", build_help_document(), parent, width=860, height=720)
