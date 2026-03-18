# -*- coding: utf-8 -*-
"""Aurora Audio Player - main entry point."""

from __future__ import annotations

import sys
import logging
import argparse
import platform
import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Bootstrap logging
# ---------------------------------------------------------------------------
LOG_DIR = Path.home() / ".aurora" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOG_DIR / "aurora.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("aurora.main")


def _find_vlc() -> bool:
    """Find VLC and add it to the DLL search path.
    
    Prefers 64-bit VLC when running 64-bit Python, and vice versa.
    Returns True if a compatible VLC was found.
    """
    if platform.system() != "Windows":
        return True

    is_64bit_python = sys.maxsize > 2**32

    # Order matters: prefer architecture-matching VLC first
    if is_64bit_python:
        candidates = [
            r"C:\Program Files\VideoLAN\VLC",           # 64-bit VLC on 64-bit Windows
            r"C:\Program Files (x86)\VideoLAN\VLC",     # 32-bit VLC (will fail with 64-bit Python)
        ]
    else:
        candidates = [
            r"C:\Program Files (x86)\VideoLAN\VLC",     # 32-bit VLC on 32-bit Python
            r"C:\Program Files\VideoLAN\VLC",
        ]

    # Also check environment variable
    vlc_env = os.environ.get("VLC_PLUGIN_PATH", "")
    if vlc_env:
        candidates.insert(0, str(Path(vlc_env).parent))

    for path in candidates:
        dll = os.path.join(path, "libvlc.dll")
        if not os.path.exists(dll):
            continue

        # Quick architecture check by reading the PE header
        try:
            with open(dll, "rb") as f:
                f.seek(0x3C)
                pe_offset = int.from_bytes(f.read(4), "little")
                f.seek(pe_offset + 4)
                machine = int.from_bytes(f.read(2), "little")
            # 0x8664 = AMD64 (64-bit), 0x14c = i386 (32-bit)
            dll_is_64bit = (machine == 0x8664)
            if dll_is_64bit != is_64bit_python:
                log.warning(
                    "Skipping %s VLC at %s (Python is %s-bit)",
                    "64-bit" if dll_is_64bit else "32-bit",
                    path,
                    "64" if is_64bit_python else "32",
                )
                continue
        except Exception:
            pass  # If we can't check, try anyway

        try:
            os.add_dll_directory(path)
            os.environ["PATH"] = path + os.pathsep + os.environ.get("PATH", "")
            log.info("Using VLC at: %s", path)
            return True
        except Exception as exc:
            log.warning("Could not add VLC directory %s: %s", path, exc)

    # No matching VLC found - give clear instructions
    python_bits = "64-bit" if is_64bit_python else "32-bit"
    log.warning(
        "No compatible VLC found for %s Python. "
        "Download the %s VLC installer from https://www.videolan.org/vlc/ "
        "Audio playback will be disabled until VLC is installed.",
        python_bits, python_bits
    )
    return False


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Aurora Audio Player")
    p.add_argument("files", nargs="*", help="Audio files / folders to open at start-up")
    p.add_argument("--minimized", action="store_true", help="Start minimised to tray")
    p.add_argument("--no-gui", action="store_true", help="Headless mode (CLI only)")
    p.add_argument("--debug", action="store_true", help="Verbose debug logging")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)

    log.info("Aurora Audio Player starting up")
    _find_vlc()

    try:
        from PyQt6.QtWidgets import QApplication, QMessageBox
        from PyQt6.QtCore import Qt
        from src.gui.main_window import MainWindow
        from src.utils.settings import Settings
        from src.core.library_manager import LibraryManager
        from src.core.audio_engine import AudioEngine

        settings = Settings.load()
        library = LibraryManager(settings)
        engine = AudioEngine(settings)

        app = QApplication(sys.argv)
        app.setApplicationName("Aurora Audio Player")
        app.setApplicationVersion("2.0.0")
        app.setOrganizationName("Aurora")

        # ── App icon — check root directory first, then resources/icons ──
        from PyQt6.QtGui import QIcon
        _icon_candidates = [
            Path(__file__).parent / "icon.ico",                          # user's own icon in root
            Path(__file__).parent / "icon.png",
            Path(__file__).parent / "resources" / "icons" / "aurora.ico",
            Path(__file__).parent / "resources" / "icons" / "aurora.png",
        ]
        for _ic in _icon_candidates:
            if _ic.exists():
                app.setWindowIcon(QIcon(str(_ic)))
                break

        # Install custom style for crisp checkboxes
        from src.gui.main_window import AuroraStyle
        app.setStyle(AuroraStyle())

        # AA_UseHighDpiPixmaps removed in PyQt6 6.0+ (always enabled)
        try:
            app.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)
        except AttributeError:
            pass

        # ── Splash screen — read theme from userdata.json (where it's actually saved) ──
        try:
            import json as _json
            _ud = Path.home() / ".aurora" / "userdata.json"
            _is_dark_theme = (_json.loads(_ud.read_text(encoding="utf-8")).get("theme","dark") == "dark") if _ud.exists() else True
        except Exception:
            _is_dark_theme = True
        try:
            from src.gui.splash import AuroraSplash
            splash = AuroraSplash(is_dark=_is_dark_theme)
        except TypeError:
            from src.gui.splash import AuroraSplash  # noqa: F811
            splash = AuroraSplash()
        splash.show()
        app.processEvents()

        splash.set_progress(10, "Loading settings…")
        # settings / library / engine already constructed above
        splash.set_progress(30, "Initialising audio engine…")
        app.processEvents()

        splash.set_progress(55, "Building interface…")
        app.processEvents()

        # Show info if VLC not found — pygame is the fallback and works well
        if engine._player is None:
            python_bits = "64-bit" if sys.maxsize > 2**32 else "32-bit"
            QMessageBox.information(
                None,
                "Using pygame Audio Backend",
                f"Aurora is running with the pygame audio backend.\n\n"
                f"Everything works: play, pause, seek, EQ, playlists, radio.\n\n"
                f"For even better format support and gapless playback, you can\n"
                f"optionally install the {python_bits} VLC media player from:\n"
                f"  https://www.videolan.org/vlc/\n\n"
                f"VLC is completely optional — Aurora works great without it."
            )

        splash.set_progress(80, "Loading user data…")
        app.processEvents()

        window = MainWindow(engine=engine, library=library, settings=settings)

        splash.set_progress(100, "Ready")
        app.processEvents()

        if args.minimized:
            window.hide()
            splash.finish_splash(window)
        else:
            window.show()
            splash.finish_splash(window)

        if args.files:
            for f in args.files:
                window.open_path(Path(f))

        sys.exit(app.exec())

    except ImportError as exc:
        log.error("Missing dependency: %s - run `pip install -r requirements.txt`", exc)
        sys.exit(1)
    except Exception as exc:
        log.exception("Fatal error: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
