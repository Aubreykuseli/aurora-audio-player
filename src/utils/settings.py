# -*- coding: utf-8 -*-
"""Application settings with pydantic-settings persistence."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

CONFIG_PATH = Path.home() / ".aurora" / "config.json"

DEFAULTS = {
    "volume": 72,
    "crossfade_sec": 3.0,
    "replaygain_enabled": True,
    "replaygain_mode": "track",       # "track" | "album"
    "replaygain_preamp_db": 0.0,
    "output_device": "",
    "audio_backend": "auto",          # "auto" | "wasapi" | "asio" | "pulse"
    "exclusive_mode": False,
    "buffer_ms": 100,
    "sample_rate_conversion": True,
    "bit_perfect": False,
    "theme": "dark",
    "accent_color": "#7c6cff",
    "library_folders": [],
    "watch_folders": True,
    "auto_scan_on_start": True,
    "scan_recursively": True,
    "cache_album_art": True,
    "album_art_cache_dir": str(Path.home() / ".aurora" / "art_cache"),
    "lastfm_enabled": False,
    "lastfm_username": "",
    "lastfm_api_key": "",
    "lastfm_api_secret": "",
    "lyrics_auto_fetch": True,
    "lyrics_providers": ["lrclib", "genius"],
    "discord_rpc": False,
    "minimize_to_tray": True,
    "global_hotkeys": True,
    "equalizer": {"bands": {b: 0.0 for b in ("32","64","125","250","500","1k","2k","4k","8k","16k")}, "preset": "Flat", "enabled": True},
    "crossfeed_enabled": False,
    "crossfeed_level": 0.3,
    "internet_radio_stations": [],
    "podcast_subscriptions": [],
    "db_auto_backup": True,
    "backup_interval_days": 7,
    "log_level": "INFO",
}


class Settings:
    """Simple settings container with JSON persistence."""

    def __init__(self, data: dict) -> None:
        # Use object.__setattr__ to bypass our custom __setattr__ for _data
        object.__setattr__(self, "_data", {**DEFAULTS, **data})

    def __getattr__(self, item: str):
        try:
            return self._data[item]
        except KeyError:
            raise AttributeError(f"No setting '{item}'")

    def __setattr__(self, key: str, value) -> None:
        if key.startswith("_"):
            super().__setattr__(key, value)
        else:
            self._data[key] = value

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    def set(self, key: str, value) -> None:
        self._data[key] = value

    def save(self) -> None:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        log.debug("Settings saved")

    @classmethod
    def load(cls) -> "Settings":
        if CONFIG_PATH.exists():
            try:
                data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                return cls(data)
            except Exception as exc:
                log.warning("Could not load config, using defaults: %s", exc)
        return cls({})

    def reset(self) -> None:
        self._data = dict(DEFAULTS)

    @property
    def library_folder_paths(self) -> list[Path]:
        return [Path(f) for f in self._data.get("library_folders", [])]

    def add_library_folder(self, path: Path) -> None:
        folders = self._data.setdefault("library_folders", [])
        s = str(path)
        if s not in folders:
            folders.append(s)

    def remove_library_folder(self, path: Path) -> None:
        folders = self._data.get("library_folders", [])
        s = str(path)
        if s in folders:
            folders.remove(s)
