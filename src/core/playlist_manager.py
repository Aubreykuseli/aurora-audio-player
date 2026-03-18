# -*- coding: utf-8 -*-
"""Playlist manager  -  in-memory queue with shuffle, repeat, and persistence."""

from __future__ import annotations

import json
import logging
import random
from dataclasses import dataclass, field, asdict
from enum import Enum, auto
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)


class RepeatMode(Enum):
    OFF = auto()
    ONE = auto()
    ALL = auto()


@dataclass
class Track:
    """Minimal track representation used in the playlist."""
    path: Path
    title: str = ""
    artist: str = ""
    album: str = ""
    duration: float = 0.0          # seconds
    track_number: int = 0
    disc_number: int = 1
    year: int = 0
    genre: str = ""
    format: str = ""               # "FLAC", "MP3", etc.
    bitrate: int = 0               # kbps
    sample_rate: int = 44100       # Hz
    bit_depth: int = 16
    replay_gain: float = 0.0       # dB
    album_art_path: Optional[Path] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["path"] = str(self.path)
        if self.album_art_path:
            d["album_art_path"] = str(self.album_art_path)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Track":
        d = dict(d)
        d["path"] = Path(d["path"])
        if d.get("album_art_path"):
            d["album_art_path"] = Path(d["album_art_path"])
        return cls(**d)


class PlaylistManager:
    """Manages the active playback queue.

    Thread-safe for read access; mutations should happen on the main thread.
    """

    def __init__(self, settings) -> None:  # type: ignore[type-arg]
        self._tracks: list[Track] = []
        self._order: list[int] = []          # indices into _tracks
        self._current_idx: int = -1          # index into _order
        self._repeat = RepeatMode.OFF
        self._shuffle = False
        self._settings = settings
        self._history: list[int] = []        # track indices visited

    # ------------------------------------------------------------------
    # Queue manipulation
    # ------------------------------------------------------------------

    def set_tracks(self, tracks: list[Track]) -> None:
        """Replace the entire playlist."""
        self._tracks = list(tracks)
        self._rebuild_order()
        self._current_idx = 0 if self._tracks else -1
        self._history.clear()

    def add(self, track: Track) -> None:
        """Append a single track."""
        self._tracks.append(track)
        self._order.append(len(self._tracks) - 1)

    def insert(self, index: int, track: Track) -> None:
        """Insert a track at a given position in the display order."""
        self._tracks.append(track)
        self._order.insert(index, len(self._tracks) - 1)

    def remove(self, index: int) -> None:
        """Remove track at display position `index`."""
        if 0 <= index < len(self._order):
            self._order.pop(index)
            if self._current_idx >= len(self._order):
                self._current_idx = len(self._order) - 1

    def move(self, from_idx: int, to_idx: int) -> None:
        """Drag-and-drop reorder."""
        if 0 <= from_idx < len(self._order) and 0 <= to_idx < len(self._order):
            item = self._order.pop(from_idx)
            self._order.insert(to_idx, item)

    def clear(self) -> None:
        self._tracks.clear()
        self._order.clear()
        self._current_idx = -1
        self._history.clear()

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    @property
    def current(self) -> Optional[Track]:
        if self._current_idx < 0 or not self._order:
            return None
        return self._tracks[self._order[self._current_idx]]

    @property
    def current_index(self) -> int:
        return self._current_idx

    def next(self) -> Optional[Track]:
        """Advance to the next track; returns the new current track."""
        if not self._order:
            return None
        if self._repeat == RepeatMode.ONE:
            return self.current
        if self._shuffle:
            return self._next_shuffle()
        self._current_idx += 1
        if self._current_idx >= len(self._order):
            if self._repeat == RepeatMode.ALL:
                self._current_idx = 0
            else:
                self._current_idx = len(self._order) - 1
                return None
        return self.current

    def previous(self) -> Optional[Track]:
        """Go back one track."""
        if not self._order:
            return None
        if self._shuffle and self._history:
            self._current_idx = self._history.pop()
            return self.current
        self._current_idx = max(0, self._current_idx - 1)
        return self.current

    def jump(self, display_index: int) -> Optional[Track]:
        """Jump to a specific position in the displayed list."""
        if 0 <= display_index < len(self._order):
            self._history.append(self._current_idx)
            self._current_idx = display_index
            return self.current
        return None

    def _next_shuffle(self) -> Optional[Track]:
        n = len(self._order)
        if n <= 1:
            return self.current
        self._history.append(self._current_idx)
        candidates = [i for i in range(n) if i != self._current_idx]
        self._current_idx = random.choice(candidates)
        return self.current

    # ------------------------------------------------------------------
    # Shuffle / repeat
    # ------------------------------------------------------------------

    @property
    def shuffle(self) -> bool:
        return self._shuffle

    @shuffle.setter
    def shuffle(self, value: bool) -> None:
        self._shuffle = value
        if value:
            self._rebuild_order(shuffle=True)

    @property
    def repeat(self) -> RepeatMode:
        return self._repeat

    @repeat.setter
    def repeat(self, value: RepeatMode) -> None:
        self._repeat = value

    def _rebuild_order(self, shuffle: bool = False) -> None:
        self._order = list(range(len(self._tracks)))
        if shuffle:
            random.shuffle(self._order)

    # ------------------------------------------------------------------
    # Display / iteration
    # ------------------------------------------------------------------

    def __len__(self) -> int:
        return len(self._order)

    def __iter__(self):
        for idx in self._order:
            yield self._tracks[idx]

    def display_tracks(self) -> list[Track]:
        return [self._tracks[i] for i in self._order]

    # ------------------------------------------------------------------
    # Persistence (M3U / PLS / XSPF / JSON)
    # ------------------------------------------------------------------

    def save_m3u(self, path: Path) -> None:
        """Export current playlist as M3U8."""
        lines = ["#EXTM3U"]
        for t in self:
            secs = int(t.duration)
            lines.append(f"#EXTINF:{secs},{t.artist} - {t.title}")
            lines.append(str(t.path))
        path.write_text("\n".join(lines), encoding="utf-8")
        log.info("Playlist saved to %s", path)

    def load_m3u(self, path: Path) -> None:
        """Load an M3U/M3U8 playlist."""
        from src.utils.tag_editor import read_tags
        self.clear()
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        pending_info: Optional[str] = None
        for line in lines:
            line = line.strip()
            if line.startswith("#EXTINF:"):
                pending_info = line
            elif line and not line.startswith("#"):
                p = Path(line)
                if not p.is_absolute():
                    p = path.parent / p
                if p.exists():
                    track = read_tags(p)
                    self.add(track)
                pending_info = None
        log.info("Loaded %d tracks from %s", len(self), path)

    def save_json(self, path: Path) -> None:
        data = {"tracks": [t.to_dict() for t in self._tracks],
                "order": self._order, "current": self._current_idx}
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def load_json(self, path: Path) -> None:
        data = json.loads(path.read_text(encoding="utf-8"))
        self._tracks = [Track.from_dict(d) for d in data.get("tracks", [])]
        self._order = data.get("order", list(range(len(self._tracks))))
        self._current_idx = data.get("current", 0)

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    @property
    def total_duration(self) -> float:
        return sum(t.duration for t in self)

    @property
    def total_tracks(self) -> int:
        return len(self)
