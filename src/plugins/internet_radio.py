# -*- coding: utf-8 -*-
"""Internet radio plugin  -  manage and play radio streams."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional
import json

log = logging.getLogger(__name__)

BUILT_IN_STATIONS = [
    {"name": "BBC Radio 1", "url": "https://stream.live.vc.bbcmedia.co.uk/bbc_radio_one", "genre": "Pop/Dance", "bitrate": 128},
    {"name": "BBC Radio 6 Music", "url": "https://stream.live.vc.bbcmedia.co.uk/bbc_6music", "genre": "Alternative", "bitrate": 128},
    {"name": "KEXP 90.3 FM", "url": "https://kexp-mp3-128.streamguys1.com/kexp128.mp3", "genre": "Indie/Alternative", "bitrate": 128},
    {"name": "Jazz FM", "url": "https://listen.jazzfm.com/jazzfm_128.mp3", "genre": "Jazz", "bitrate": 128},
    {"name": "Soma FM - Groove Salad", "url": "https://ice1.somafm.com/groovesalad-256-mp3", "genre": "Ambient/Electronic", "bitrate": 256},
    {"name": "FIP Radio", "url": "https://icecast.radiofrance.fr/fip-midfi.mp3", "genre": "Eclectic", "bitrate": 128},
]


@dataclass
class RadioStation:
    name: str
    url: str
    genre: str = ""
    bitrate: int = 128
    description: str = ""
    logo_url: str = ""
    is_favorite: bool = False
    is_custom: bool = False

    def to_dict(self) -> dict:
        return {
            "name": self.name, "url": self.url, "genre": self.genre,
            "bitrate": self.bitrate, "description": self.description,
            "logo_url": self.logo_url, "is_favorite": self.is_favorite,
            "is_custom": self.is_custom,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "RadioStation":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


class InternetRadioManager:
    """Manages internet radio station list and playback via the audio engine."""

    def __init__(self, engine, settings) -> None:  # type: ignore[type-arg]
        self._engine = engine
        self._settings = settings
        self._stations: list[RadioStation] = [
            RadioStation(**s) for s in BUILT_IN_STATIONS
        ]
        self._current: Optional[RadioStation] = None
        self._load_custom()

    def stations(self) -> list[RadioStation]:
        return list(self._stations)

    def add_station(self, station: RadioStation) -> None:
        station.is_custom = True
        self._stations.append(station)
        self._save_custom()

    def remove_station(self, name: str) -> None:
        self._stations = [s for s in self._stations if s.name != name or not s.is_custom]
        self._save_custom()

    def play(self, station: RadioStation) -> None:
        """Stream a radio station through the audio engine."""
        self._current = station
        log.info("Tuning to: %s (%s)", station.name, station.url)
        # VLC can stream URLs directly
        if self._engine._player is not None:
            try:
                import vlc  # type: ignore
                media = self._engine._instance.media_new(station.url)
                self._engine._player.set_media(media)
                self._engine._player.play()
                log.info("Streaming: %s", station.name)
            except Exception as exc:
                log.error("Failed to play radio: %s", exc)

    def stop(self) -> None:
        self._engine.stop()
        self._current = None

    @property
    def current(self) -> Optional[RadioStation]:
        return self._current

    def search_icecast(self, query: str) -> list[RadioStation]:
        """Search the Icecast directory for stations."""
        try:
            import urllib.request
            import xml.etree.ElementTree as ET
            url = f"https://dir.xiph.org/search?q={query}&format=rss"
            with urllib.request.urlopen(url, timeout=5) as resp:
                root = ET.fromstring(resp.read())
            results = []
            for item in root.findall(".//item")[:10]:
                name = (item.findtext("title") or "").strip()
                stream_url = (item.findtext("link") or "").strip()
                if name and stream_url:
                    results.append(RadioStation(name=name, url=stream_url))
            return results
        except Exception as exc:
            log.warning("Icecast search failed: %s", exc)
            return []

    def _save_custom(self) -> None:
        path = Path.home() / ".aurora" / "radio_stations.json"
        custom = [s.to_dict() for s in self._stations if s.is_custom]
        path.write_text(json.dumps(custom, indent=2), encoding="utf-8")

    def _load_custom(self) -> None:
        path = Path.home() / ".aurora" / "radio_stations.json"
        if path.exists():
            try:
                custom = json.loads(path.read_text(encoding="utf-8"))
                for d in custom:
                    self._stations.append(RadioStation.from_dict(d))
            except Exception as exc:
                log.warning("Could not load custom stations: %s", exc)
