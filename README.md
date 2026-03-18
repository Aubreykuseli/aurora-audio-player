# Aurora Audio Player

**Professional audio player built in Python by Aubrey Macpherson Kuseli Jnr.**

---

## Quick Start — No VLC Required

Aurora works straight out of the box using `pygame` for audio. VLC is **completely optional**.

```bash
# 1. Install dependencies (pygame included — no VLC needed)
pip install -r requirements.txt

# 2. Run
python main.py
```

That's it. Add files via the **Files** or **Folder** button in the sidebar.

---

## App Icon

The icon is included at:

```
resources/
  icons/
    aurora.ico   ← Windows taskbar & window icon  (place here)
    aurora.png   ← Linux / macOS icon
```

**You don't need to do anything** — Aurora loads it automatically on startup.

If you ever replace it with your own icon, keep the same filename and location:
- **Windows**: `resources/icons/aurora.ico`  (`.ico` format, ideally multi-size: 16, 32, 48, 256)
- **macOS**: `resources/icons/aurora.icns`
- **Linux**: `resources/icons/aurora.png`  (256×256 PNG recommended)

---

## VLC — Completely Optional

| Backend | Format Support | Requires |
|---|---|---|
| **pygame** (default) | MP3, WAV, FLAC, OGG, OPUS, M4A, AAC | Nothing extra |
| **VLC** (optional) | All of the above + WMA, APE, WavPack, DSD, network streams | Install VLC app |

Aurora auto-detects VLC at startup. If found it uses VLC; otherwise it falls back to pygame silently. Both backends support the full UI — EQ, visualizer, playlists, radio, podcasts.

### To enable VLC (optional upgrade):

1. Download the **same bitness** as your Python:
   - 64-bit Python → [64-bit VLC](https://www.videolan.org/vlc/)
   - 32-bit Python → 32-bit VLC
2. Install normally
3. Restart Aurora — it detects VLC automatically, no config needed

---

## Features

| Category | Details |
|---|---|
| **Playback** | MP3, FLAC, WAV, OGG, AAC, OPUS, M4A + more with VLC |
| **Equalizer** | 10-band EQ, 12 built-in presets, custom adjustments |
| **Visualizer** | Spectrum analyzer with peak hold |
| **Library** | SQLite index, recursive folder scan, search |
| **Playlists** | Create, rename, reorder, export M3U — double-click to play |
| **Radio** | 19 built-in stations + add your own Icecast/HTTP streams |
| **Podcasts** | Subscribe via RSS, stream or download episodes |
| **Mini Player** | Compact floating player (topbar button or Ctrl+M) |
| **Themes** | Dark and Light — persists across sessions |
| **Tray** | Minimize to system tray, tray controls |

---

## Keyboard Shortcuts

| Key | Action |
|---|---|
| `Space` | Play / Pause |
| `Ctrl+Right` | Next track |
| `Ctrl+Left` | Previous track |
| `Ctrl+O` | Open files |
| `Ctrl+Shift+O` | Open folder |
| `Ctrl+Up / Down` | Volume +/- 5% |
| `Ctrl+L` | Like current track |
| `Ctrl+M` | Toggle Mini Player |

---

## Installation (Full)

```bash
# Python 3.9 or newer required
python --version

# Install
pip install -r requirements.txt

# Launch
python main.py

# With files at startup
python main.py track.flac folder/

# Start minimised to tray
python main.py --minimized

# Debug logging
python main.py --debug
```

---

## Project Structure

```
aurora_audio_player/
├── main.py                    Entry point
├── requirements.txt
├── resources/
│   └── icons/
│       ├── aurora.ico         Windows icon  ← put your icon here
│       └── aurora.png         Linux/macOS icon
├── src/
│   ├── core/
│   │   ├── audio_engine.py    pygame + VLC playback
│   │   ├── playlist_manager.py
│   │   ├── library_manager.py
│   │   └── equalizer.py
│   ├── gui/
│   │   ├── main_window.py     Main PyQt6 window
│   │   └── splash.py          Splash screen (theme-aware)
│   └── utils/
│       ├── tag_editor.py      mutagen metadata read/write
│       └── settings.py        JSON settings (~/.aurora/config.json)
└── tests/
```

---

## Configuration

Settings are saved automatically to `~/.aurora/config.json`. Key options:

```json
{
  "volume": 72,
  "theme": "dark",
  "audio_backend": "auto",
  "replaygain_enabled": true,
  "library_folders": ["C:/Users/you/Music"],
  "minimize_to_tray": true
}
```

---

## Developer

**Aubrey Macpherson Kuseli Jnr**
- Email: kuseli13@gmail.com
- GitHub: https://github.com/Aubreykuseli
- LinkedIn: https://mw.linkedin.com/in/aubrey-macpherson-kuseli-jnr-5a3233332
- Facebook: https://www.facebook.com/aubreykuseli.1999/

MIT License — Copyright (c) 2026 Aubrey Macpherson Kuseli Jnr


---

## Features

| Category | Features |
|---|---|
| **Audio Engine** | MP3, WAV, FLAC, AAC, OGG, M4A, OPUS, APE, WV, DSD (DSF/DFF) |
| **Quality** | 24-bit/192kHz, WASAPI Exclusive, ASIO, ReplayGain, crossfade, gapless |
| **GUI** | PyQt6 dark/light themes, drag-and-drop playlist, spectrum analyzer, waveform |
| **Library** | SQLite index, recursive scan, watch folders, duplicate detection, tag editing |
| **EQ** | 10-band equalizer, 12 built-in presets, custom preset saving |
| **Plugins** | Last.fm scrobbling, internet radio (Icecast), podcasts (RSS), lyrics (LRC/plain) |
| **Formats** | Import/export M3U, M3U8, JSON playlists |

---

## Installation

### Prerequisites

- Python 3.10 or newer
- [VLC media player](https://www.videolan.org/) (required for audio playback — `libvlc` must be on PATH or installed system-wide)

### Quick start

```bash
# 1. Clone the repository
git clone https://github.com/yourname/aurora-audio-player
cd aurora-audio-player

# 2. Create a virtual environment (recommended)
python -m venv .venv
source .venv/bin/activate        # Linux/macOS
.venv\Scripts\activate           # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Launch
python main.py
```

### Windows — WASAPI / ASIO (optional)

The WASAPI and ASIO DLLs (`audio_engine/dll/`) require separate compilation:

```
cd audio_engine/dll
cmake . -G "Visual Studio 17 2022" -A x64
cmake --build . --config Release
```

See `docs/BUILD_DLL.md` for full instructions.

---

## Usage

### Command line

```bash
# Open specific files at startup
python main.py track1.flac track2.mp3

# Start minimised to tray
python main.py --minimized

# Enable verbose logging
python main.py --debug
```

### Keyboard shortcuts

| Key | Action |
|---|---|
| `Space` | Play / Pause |
| `Ctrl+Right` | Next track |
| `Ctrl+Left` | Previous track |
| `Ctrl+O` | Open files |
| `Ctrl+Shift+O` | Open folder |
| `Ctrl+E` | Open equalizer |
| `Ctrl+Q` | Quit |

Media keys (play/pause/next/previous) are also supported.

---

## Project structure

```
aurora_audio_player/
├── main.py                         Entry point
├── requirements.txt
├── setup.py                        Packaging
├── build.py                        PyInstaller build script
├── src/
│   ├── core/
│   │   ├── audio_engine.py         VLC-backed playback engine
│   │   ├── playlist_manager.py     Queue, shuffle, repeat, M3U export
│   │   ├── library_manager.py      SQLite library with background scanner
│   │   └── equalizer.py            10-band EQ state + presets
│   ├── gui/
│   │   ├── main_window.py          Main PyQt6 window
│   │   ├── playlist_view.py        Drag-and-drop table view
│   │   ├── equalizer_dialog.py     EQ dialog
│   │   └── visualizer.py           Spectrum + waveform widgets
│   ├── utils/
│   │   ├── tag_editor.py           mutagen read/write
│   │   ├── file_scanner.py         Folder scanning + watchdog
│   │   └── settings.py             JSON settings persistence
│   └── plugins/
│       ├── lastfm_scrobbler.py     Last.fm API integration
│       ├── internet_radio.py       Icecast/HTTP stream manager
│       ├── podcast_manager.py      RSS feed + download manager
│       └── lyrics_fetcher.py       LRCLib + Genius lyrics, LRC sync
├── audio_engine/
│   ├── bindings/
│   │   └── ctypes_interface.py     WASAPI/ASIO ctypes stubs
│   └── dll/                        C++ DLL sources (Windows only)
├── resources/
│   ├── icons/
│   ├── styles/
│   └── translations/
└── tests/
    └── test_aurora.py
```

---

## Configuration

Aurora stores all configuration in `~/.aurora/config.json`. Key settings:

```json
{
  "volume": 72,
  "crossfade_sec": 3.0,
  "replaygain_enabled": true,
  "audio_backend": "auto",
  "exclusive_mode": false,
  "theme": "dark",
  "library_folders": ["/home/user/Music"],
  "lastfm_enabled": false,
  "lyrics_auto_fetch": true
}
```

---

## Building a standalone executable

```bash
# Standard build (folder output)
python build.py

# Single-file executable
python build.py --onefile

# Windows MSI installer (requires NSIS)
python build.py --installer
```

Output appears in `dist/`.

---

## Running tests

```bash
pytest tests/ -v --cov=src --cov-report=html
# Coverage report in htmlcov/index.html
```

---

## Adding a plugin

1. Create `src/plugins/my_plugin.py`
2. Import and instantiate in `main.py` or `main_window.py`
3. Register any UI entry points in `MainWindow._build_ui()`

---

## License

MIT License — see `LICENSE` for details.
