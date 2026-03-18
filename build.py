# -*- coding: utf-8 -*-
"""Build script  -  create a standalone executable with PyInstaller.

Usage:
    python build.py                  # build for current platform
    python build.py --onefile        # single-file executable
    python build.py --debug          # include debug console
    python build.py --installer      # also create MSI (Windows only, requires NSIS)
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"


def run(cmd: list[str]) -> None:
    print(f">>> {' '.join(str(c) for c in cmd)}")
    result = subprocess.run(cmd, check=True)
    if result.returncode:
        sys.exit(result.returncode)


def build(onefile: bool = False, debug: bool = False) -> None:
    args = [
        sys.executable, "-m", "PyInstaller",
        "--name", "Aurora",
        "--noconfirm",
        "--clean",
        "--add-data", f"resources{os.pathsep}resources",
        "--hidden-import", "vlc",
        "--hidden-import", "mutagen",
        "--hidden-import", "sqlalchemy",
        "--hidden-import", "PyQt6.QtWidgets",
        "--hidden-import", "PyQt6.QtCore",
        "--hidden-import", "PyQt6.QtGui",
        "--collect-all", "vlc",
    ]

    if onefile:
        args.append("--onefile")
    else:
        args.append("--onedir")

    if not debug:
        args.extend(["--noconsole"] if platform.system() == "Windows" else [])

    plat = platform.system()
    if plat == "Windows":
        icon = ROOT / "resources" / "icons" / "aurora.ico"
        if icon.exists():
            args.extend(["--icon", str(icon)])
        # Bundle WASAPI/ASIO DLLs
        dll_dir = ROOT / "audio_engine" / "dll"
        if dll_dir.exists():
            for dll in dll_dir.glob("*.dll"):
                args.extend(["--add-binary", f"{dll}{os.pathsep}."])
    elif plat == "Darwin":
        icon = ROOT / "resources" / "icons" / "aurora.icns"
        if icon.exists():
            args.extend(["--icon", str(icon)])
        args.extend(["--osx-bundle-identifier", "com.aurora.audioplayer"])

    args.append(str(ROOT / "main.py"))
    run(args)
    print(f"\nBuild complete -> {DIST}/")


def build_msi() -> None:
    """Create an MSI installer using NSIS (Windows only)."""
    if platform.system() != "Windows":
        print("MSI build is Windows-only")
        return
    nsis = shutil.which("makensis")
    if not nsis:
        print("NSIS not found  -  install from https://nsis.sourceforge.io/")
        return
    nsi_script = ROOT / "installer" / "aurora.nsi"
    if not nsi_script.exists():
        print(f"NSI script not found at {nsi_script}")
        return
    run([nsis, str(nsi_script)])
    print("MSI created in dist/")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--onefile", action="store_true")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--installer", action="store_true")
    args = parser.parse_args()

    build(onefile=args.onefile, debug=args.debug)
    if args.installer:
        build_msi()
