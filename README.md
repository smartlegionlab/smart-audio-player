# Smart Audio Player <sup>v0.1.1</sup>

[![Release](https://img.shields.io/github/v/release/smartlegionlab/smart-audio-player)](https://github.com/smartlegionlab/smart-audio-player/releases)
[![Stars](https://img.shields.io/github/stars/smartlegionlab/smart-audio-player?style=flat)](https://github.com/smartlegionlab/smart-audio-player/stargazers)
[![Forks](https://img.shields.io/github/forks/smartlegionlab/smart-audio-player?style=flat)](https://github.com/smartlegionlab/smart-audio-player/forks)
[![License](https://img.shields.io/github/license/smartlegionlab/smart-audio-player)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.8%2B-blue)](https://python.org)
[![PyQt5](https://img.shields.io/badge/PyQt5-5.15-green)](https://pypi.org/project/PyQt5/)
[![Platform](https://img.shields.io/badge/platform-linux-lightgrey)](https://kernel.org)
[![Tests](https://img.shields.io/badge/tests-161%20passed-brightgreen)](tests)

Desktop audio player for Linux. Tracks are added to a playlist from a folder or from
picked files, metadata is read from the file tags, playback runs through a GStreamer
pipeline and the application keeps running in the system tray after the window is closed.

The interface is PyQt5 with the Fusion style and a custom dark palette. The audio
backend is `playbin` from GStreamer with `equalizer-10bands` as an audio filter and
`autoaudiosink` as the output element.

## Screenshot

![Smart Audio Player main window](data/images/smart-audio-player.png)

## Features

- Named playlists: create, rename, delete and switch; each keeps its own tracks and
  position, every playlist is restored on the next start
- A folder is scanned into the active playlist, so a new folder never mixes silently
  with the previous one; individual files are appended the same way
- Metadata read from file tags: title, artist, album, genre, year, track number,
  duration, bitrate, sample rate and channel count
- Embedded cover art extracted from ID3 (MP3), Vorbis comments (FLAC, OGG), MP4 atoms
  and ASF tags, decoded in a worker pool, cached and scaled to 512 px
- Cover art can be disabled in Settings for machines with slow or remote storage
- Diagnostics mode that reports a blocked interface thread with its stack trace
- Search over title, artist, album, genre, year and file name with a 150 ms debounce
- Filters: all tracks and missing files
- Playlist operations: append, insert next, move up and down, move to top and bottom,
  remove, clear, remove duplicates
- Shuffle with played history and repeat off, repeat all, repeat one
- Seek bar with click and drag, five second wheel step, restart-on-previous rule
- Volume with square-law mapping, mute toggle and preset levels in the tray menu
- Playback speed from 0.5x to 2.0x without stopping the pipeline
- Ten band graphic equalizer, 29 Hz to 15 kHz, gain from -12 dB to +12 dB, ten presets
- M3U8 playlist import and export
- Track details window with the full tag set and the absolute path
- System tray icon with playback control, state marker and notifications
- Window layout, panel visibility, volume, repeat mode and every playlist restored on
  start; `File -> Reset Application` returns the player to its first-run state
- Single instance protection with `QLockFile`
- Non-blocking folder scanning in a `QThread`
- Background pipeline, so the interface never waits for the audio server

## Requirements

- Linux with a system tray
- Python 3.8 or newer
- PyQt5 5.15
- PyGObject with GStreamer 1.0 introspection (`python3-gi`, `gir1.2-gstreamer-1.0`)
- GStreamer plugins for the audio formats in use (`gstreamer1.0-plugins-base`,
  `gstreamer1.0-plugins-good` for MP3 and Vorbis, `gstreamer1.0-plugins-bad` for
  containers outside the base set)
- `mutagen` for tag and cover reading
- `libxcb-cursor0` on Qt 5.15 X11 sessions

Package commands:

| Distribution | Command |
|--------------|---------|
| Debian / Ubuntu | `sudo apt install python3-pyqt5 python3-gi gir1.2-gstreamer-1.0 gstreamer1.0-plugins-good gstreamer1.0-plugins-bad python3-mutagen libxcb-cursor0` |
| Fedora | `sudo dnf install python3-qt5 python3-gobject gstreamer1-plugins-good gstreamer1-plugins-bad-free python3-mutagen xcb-util-cursor` |
| Arch | `sudo pacman -S python-pyqt5 python-gobject gst-plugins-good gst-plugins-bad python-mutagen xcb-util-cursor` |

Without PyGObject or GStreamer the application still starts and manages the playlists
and the settings, but playback reports the missing backend.

## Install

One command:

```bash
curl -fsSL https://raw.githubusercontent.com/smartlegionlab/smart-audio-player/master/install.sh | bash
```

The installer clones the repository into a temporary directory, copies the application
to `~/.local/share/smart-audio-player`, creates a virtual environment with access to the
system packages, adds the launcher `~/.local/bin/smart-audio-player`, registers the
application menu entry and removes the temporary clone. Settings and playlist data are
not touched.

After installation:

```bash
smart-audio-player
```

To create the desktop shortcut during installation:

```bash
export SMART_AUDIO_PLAYER_CREATE_DESKTOP_SHORTCUT=1
curl -fsSL https://raw.githubusercontent.com/smartlegionlab/smart-audio-player/master/install.sh | bash
```

The command line accepts `--minimized` or `--hidden` to start without showing the
window.

### Removal

```bash
curl -fsSL https://raw.githubusercontent.com/smartlegionlab/smart-audio-player/master/uninstall.sh | bash
```

The uninstaller stops running instances and removes the application directory, the
launcher, the menu entry, the desktop shortcut and the autostart entry. Add `--purge`
to remove the settings and the session as well.

### From source

```bash
git clone https://github.com/smartlegionlab/smart-audio-player.git
cd smart-audio-player
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m smart_audio_player
```

`./install.sh` works from a local checkout as well: the script detects its own directory
and installs from it instead of cloning. The package directory is copied as is, so new
modules need no installer changes.

## Configuration

| File | Content |
|------|---------|
| `~/.config/smart-audio-player/settings.json` | volume, repeat mode, shuffle, equalizer, speed, tray behaviour, window geometry, panel visibility |
| `~/.cache/smart-audio-player/session.json` | playlists with their tracks, the active playlist, the current track and the playback position |
| `~/.cache/smart-audio-player/smart-audio-player.lock` | single instance lock |

`SMART_AUDIO_PLAYER_CONFIG_DIR` and `SMART_AUDIO_PLAYER_CACHE_DIR` override the
directories; the tests use them for isolation. Writes are atomic: the data goes to a
temporary file, is flushed and renamed over the target.

Settings written by an older version are normalised on load: unknown enum values fall
back to defaults, volume and speed are clamped, duplicated folders are dropped and a
malformed equalizer payload is replaced by the flat curve.

## Formats

Recognized containers: `aac`, `ac3`, `aif`, `aiff`, `amr`, `ape`, `asf`, `dts`, `flac`,
`m1a`, `m2a`, `m4a`, `m4b`, `mka`, `mp1`, `mp2`, `mp3`, `mpc`, `oga`, `ogg`, `opus`,
`spx`, `wav`, `wave`, `wma`, `wv`.

The list shows containers the application accepts when scanning. Actual decoding depends
on the installed GStreamer plugins; a file without a matching decoder is reported as a
playback error and the playlist advances to the next entry.

## Interface

### Main window

- **Header bar**: application title, version, backend name. Toggle with
  `View -> Header Bar` (`Ctrl+H`).
- **Playlist bar**: the playlist selector with the `New`, `Rename` and `Delete` buttons,
  `Add Folder`, `Add Files`, `Remove`, move up and down, `Clear`, `Save` and `Open`.
- **Playlist table**: columns `#`, `Title`, `Artist`, `Album`, `Year`, `Genre`, `Time`,
  `Format`. The current track keeps a `>` marker and a distinct row background even when
  the selection is cleared elsewhere; the view scrolls to it when playback moves to
  another track. Missing files are shown in red. Row count and total duration are shown
  below the table.
- **Details panel**: two column header with the cover, title, artist, album and the
  playback state, followed by the `Album`, `Audio` and `File` sections with separate
  headings. Actions are stacked below: the primary button toggles between `Play`,
  `Pause` and `Resume` for the current track, then `Play Next`, `Show File`,
  `Copy Path` and `Remove from Playlist`. The panel follows the current track when
  nothing is selected. Toggle with `View -> Details Panel` (`Ctrl+D`).
- **Transport bar**: cover, title, artist and album of the current track, shuffle,
  previous, play/pause, next, stop, repeat, volume and mute, seek bar with the position
  and the duration.
- **Status bar**: last action, scan progress and counters for tracks, albums, artists,
  total duration and playlist length. Toggle the counters with `View -> Statistics Bar`
  (`Ctrl+B`).

### Context menu (right-click on a track)

- `Play`
- `Remove from Playlist` (the file stays on the disk)
- `Move to Top`, `Move to Bottom`
- `Track Details`, `Show in File Manager`

### Menus

| Menu | Entries |
|------|---------|
| `File` | Add Folder, Add Files, New Playlist, Clear Playlist, Remove Missing Tracks, Save Playlist, Load Playlist, Reset Application, Settings, Exit |
| `Edit` | Focus Search, Select All Tracks, Clear Selection, Remove Selected from Playlist |
| `Playback` | Play / Pause, Stop, Previous, Next, seek by 5 and 30 seconds, Shuffle, Repeat, Mute, Volume Up, Volume Down, Equalizer, Playback Speed Up, Playback Speed Down, Reset Playback Speed |
| `View` | Header Bar, Details Panel, Statistics Bar, Reset Layout |
| `Playlist` | Play Selected, Play Next Selected, New Playlist, Rename Playlist, Delete Playlist, Remove Selected, Clear Playlist, Remove Duplicates, Show in File Manager |
| `Help` | Help, Keyboard Shortcuts, About |

### Keyboard shortcuts

| Shortcut | Action |
|----------|--------|
| `Ctrl+O` | Add music folder |
| `Ctrl+Shift+O` | Add individual files |
| `Ctrl+N` | New playlist |
| `F2` | Rename the current playlist |
| `Ctrl+Shift+S` | Save the playlist as an M3U8 file |
| `Ctrl+Shift+L` | Load a playlist |
| `Ctrl+,` | Settings |
| `Ctrl+Q` | Exit |
| `Ctrl+F` | Focus the search field |
| `Ctrl+A` | Select all tracks |
| `Ctrl+Shift+A` | Clear the selection |
| `Delete` | Remove the selection from the playlist |
| `Space` | Play / pause |
| `Ctrl+S` | Stop |
| `Ctrl+Left` / `Ctrl+Right` | Previous / next track |
| `Left` / `Right` | Seek backward / forward 5 seconds |
| `Shift+Left` / `Shift+Right` | Seek backward / forward 30 seconds |
| `S` | Shuffle |
| `R` | Cycle repeat mode |
| `Ctrl+M` | Mute |
| `Ctrl+Up` / `Ctrl+Down` | Volume up / down |
| `Ctrl+E` | Equalizer |
| `Ctrl+[` / `Ctrl+]` | Playback speed down / up |
| `Ctrl+\` | Reset playback speed to 1.0x |
| `Ctrl+R` | Show the current file in the file manager |
| `Ctrl+Shift+F` | Open the current folder |
| `Ctrl+H` | Toggle the header bar |
| `Ctrl+D` | Toggle the details panel |
| `Ctrl+B` | Toggle the statistics bar |
| `Return` | Play the selected track |
| `Ctrl+Return` | Play the selected track next |
| `Ctrl+Shift+Return` | Append the selection to the playlist |
| `F1` | Help |
| `Ctrl+/` | Keyboard shortcuts |
| `Ctrl+Alt+A` | About |

`Help -> Keyboard Shortcuts` is generated from the registered menu actions, so it always
lists the active combinations.

## System tray

Closing the window hides it to the tray; playback continues. A left click or a double
click restores the window. The tray icon carries a state marker on the application tile:
green for playing, yellow for paused, grey for stopped and red for an error.

The context menu contains the current track with the elapsed and total time, the state
line, `Play` / `Pause`, `Previous`, `Next`, `Stop`, `Shuffle`, `Repeat`, `Mute`, a
volume submenu with 0, 25, 50, 75 and 100 percent, `Show Window`, `Open Current Folder`,
`Equalizer`, `Settings`, `About` and `Exit`.

The menu acts on the playback service directly, so the window may stay hidden. With
`Settings -> Closing the window -> Hide to the system tray` disabled, the close button
terminates the application instead of hiding it.

## Equalizer

Ten bands: 29 Hz, 59 Hz, 119 Hz, 237 Hz, 474 Hz, 947 Hz, 1.9 kHz, 3.8 kHz, 7.5 kHz and
15 kHz. The gain range is -12 dB to +12 dB per band. Presets: Flat, Rock, Pop, Jazz,
Classical, Bass Boost, Treble Boost, Vocal, Loudness, Electronic. Moving a band switches
the preset label to `Custom`; the curve is applied to the pipeline through the
`equalizer-10bands` filter, so a change takes effect during playback without a restart.

With the equalizer disabled every band is set to 0 dB and the filter becomes a pass
through.

## Architecture

The project is split into a core without dependencies, a backend layer and a thin
interface:

```
smart_audio_player/
    core/           pure Python: no PyQt5, no GStreamer
        track.py        track model and formatting helpers
        playlist.py     playlist model: cursor, history, shuffle pool, repeat modes
        collection.py   named playlists: create, rename, delete, switch, payload
        engine.py       PlaybackEngine: playback decisions, talks to AudioPort only
        ports.py        AudioPort, AudioListener and EngineListener contracts
        m3u.py          M3U8 reader and writer
        metadata.py     mutagen based tag and cover reading
        scanner.py      folder traversal
        storage.py      settings and session payloads
        equalizer.py    equalizer model
    backends/       audio implementations of AudioPort
        gst.py          GStreamer playbin backend
        null.py         null backend that reports the missing dependencies
    player.py       PlayerService: adapts the engine to Qt signals and settings
    main_window.py  window, menus, session persistence
    tray.py         tray icon
    ui/             widgets, dialogs and workers
```

The engine owns every playback decision: which track starts next, whether the end of the
file advances the playlist, what happens when a file is missing or the decoder fails.
It receives the audio device as an `AudioPort` and the interface events through an
`EngineListener`, so the whole playback logic runs in tests against a fake port without
Qt, GStreamer or an audio device. The backend receives the engine as an `AudioListener`.

## How It Works

1. **Scanning**: `os.walk` collects the audio files of the selected folder, hidden
   directories and files are skipped, the metadata of each file is read by mutagen in a
   background thread, and the result is appended to the active playlist. Duplicates by
   absolute path are skipped.
2. **Playlists**: `PlaylistCollection` keeps the named playlists and the active one. The
   engine is bound to the active playlist, so switching a playlist stops playback and
   loads the tracks of the selected list. The session stores every playlist with its
   tracks, cursor, repeat and shuffle state; on start only paths whose files still exist
   are restored, and a session written by an older version is ignored rather than
   half-applied.
3. **Playback**: the engine asks the backend to load a file URI into `playbin`, which
   sets the state to `PAUSED` first, configures the audio sink of the first audio stream
   and then switches to `PLAYING`. Position and duration are queried from the pipeline on
   a 250 ms timer. End of stream, `SEGMENT_DONE` and bus errors are delivered to the
   engine through the GLib main loop instead of running a pipeline transition inside the
   bus callback. Seek requests use flush seeks only; a `SEGMENT` flag would turn the end of
   the file into `SEGMENT_DONE` without end of stream and stop the auto advance.
4. **Errors**: a missing file is re-read once; an unrecoverable decode error is reported
   and the playlist advances, so a single damaged file does not stop playback.
5. **Tray**: the tray icon mirrors the state of the playback service and forwards the
   menu actions to the same methods the window uses.

## Development

```bash
python3 -m pytest          # with pytest installed
python3 tests/conftest.py  # standalone runner in the same environment
```

The suite covers the track model, metadata reading, the scanner on real `WAV` files, the
playlist collection, the playlist with all repeat and shuffle transitions, the playback
engine against a fake audio port, the GStreamer backend against a recording pipeline,
settings and session storage, the equalizer model, the widgets, and the main window with
the tray notifications stubbed out.

`tools/build_icon.py` regenerates `data/icons/icon.png` from the drawing code in
`smart_audio_player/icons.py`.

Run the player with `--diagnose` (or `SMART_AUDIO_PLAYER_WATCHDOG=1`) to enable the main
thread watchdog. When the interface thread is blocked for more than five seconds, the
stack trace is written to stderr and to
`~/.cache/smart-audio-player/main-thread-watchdog.log`.

## Application Icon

`data/icons/icon.png` is generated by `tools/build_icon.py` and referenced by the window,
the tray and the desktop entry. Replacing the image keeps every reference valid; deleting
it falls back to the procedurally drawn icon at runtime.

## Ecosystem

This project is part of the [Smart Legion Lab](https://github.com/smartlegionlab)
desktop toolset: applications for Linux built on PyQt5 with a shared dark theme,
document based help and about windows, generated tray icons and the same installation
layout.

| Project | Description |
|---------|-------------|
| **[Smart Audio Player](https://github.com/smartlegionlab/smart-audio-player)** (this) | Audio player with named playlists and tray control |
| **[Smart Limit Monitor](https://github.com/smartlegionlab/smart-limit-monitor-py)** | System tray monitor for API balance |
| **[Secure File Manager](https://github.com/smartlegionlab/secure-file-manager)** | File operations with path validation |
| **[Forgejo Sync Manager GUI](https://github.com/smartlegionlab/forgejo-sync-manager-gui)** | Desktop GUI for batch repository synchronization |

## License

[BSD 3-Clause License](https://github.com/smartlegionlab/smart-audio-player/blob/master/LICENSE)

Copyright (©) 2026, [Alexander Suvorov](https://github.com/smartlegionlab)
All rights reserved.

## Disclaimer

**By using this software, you agree to the full disclaimer terms.**

**Summary:** Software provided "AS IS" without warranty. You assume all risks.

**Full legal disclaimer:** See [DISCLAIMER.md](https://github.com/smartlegionlab/smart-audio-player/blob/master/DISCLAIMER.md)
