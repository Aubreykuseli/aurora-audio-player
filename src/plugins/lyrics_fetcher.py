# -*- coding: utf-8 -*-
"""Lyrics fetcher  -  auto-fetch synced (LRC) and plain lyrics."""

from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path
from typing import Optional
import urllib.parse
import urllib.request

log = logging.getLogger(__name__)

CACHE_DIR = Path.home() / ".aurora" / "lyrics_cache"


class LyricsLine:
    """A single line of time-synced lyrics."""
    def __init__(self, timestamp: float, text: str) -> None:
        self.timestamp = timestamp
        self.text = text

    def __repr__(self) -> str:
        return f"[{self.timestamp:.2f}] {self.text}"


class Lyrics:
    """Holds lyrics for a track  -  either plain text or time-synced LRC."""

    def __init__(
        self,
        plain: str = "",
        synced: Optional[list[LyricsLine]] = None,
        source: str = "",
    ) -> None:
        self.plain = plain
        self.synced = synced or []
        self.source = source

    @property
    def is_synced(self) -> bool:
        return len(self.synced) > 0

    def current_line(self, position: float) -> Optional[LyricsLine]:
        """Return the lyrics line that should be displayed at `position` seconds."""
        if not self.synced:
            return None
        result = None
        for line in self.synced:
            if line.timestamp <= position:
                result = line
            else:
                break
        return result

    def to_lrc(self) -> str:
        lines = []
        for line in self.synced:
            m = int(line.timestamp // 60)
            s = line.timestamp % 60
            lines.append(f"[{m:02d}:{s:05.2f}]{line.text}")
        return "\n".join(lines)

    @classmethod
    def from_lrc(cls, lrc_text: str, source: str = "") -> "Lyrics":
        pattern = re.compile(r"\[(\d+):(\d+\.\d+)\](.*)")
        lines = []
        plain_lines = []
        for raw in lrc_text.splitlines():
            m = pattern.match(raw.strip())
            if m:
                minutes, seconds, text = m.groups()
                ts = int(minutes) * 60 + float(seconds)
                lines.append(LyricsLine(ts, text.strip()))
                plain_lines.append(text.strip())
        lyrics = cls(plain="\n".join(plain_lines), synced=lines, source=source)
        return lyrics


class LyricsFetcher:
    """Fetch lyrics from multiple providers with local caching."""

    def __init__(self, settings) -> None:  # type: ignore[type-arg]
        self._settings = settings
        CACHE_DIR.mkdir(parents=True, exist_ok=True)

    def fetch(self, title: str, artist: str, album: str = "",
              duration: float = 0.0) -> Optional[Lyrics]:
        """Fetch lyrics, checking cache first. Returns None if not found."""
        cache_key = self._cache_key(title, artist)
        cached = self._load_cache(cache_key)
        if cached:
            return cached

        providers = self._settings.get("lyrics_providers", ["lrclib"])
        lyrics: Optional[Lyrics] = None

        for provider in providers:
            try:
                if provider == "lrclib":
                    lyrics = self._fetch_lrclib(title, artist, album, duration)
                elif provider == "genius":
                    lyrics = self._fetch_genius(title, artist)
                if lyrics:
                    log.info("Lyrics found via %s for '%s'", provider, title)
                    self._save_cache(cache_key, lyrics)
                    return lyrics
            except Exception as exc:
                log.debug("Provider %s failed: %s", provider, exc)

        log.info("No lyrics found for '%s' by '%s'", title, artist)
        return None

    # ------------------------------------------------------------------
    # Providers
    # ------------------------------------------------------------------

    def _fetch_lrclib(self, title: str, artist: str, album: str,
                      duration: float) -> Optional[Lyrics]:
        """Fetch from lrclib.net (free, no API key needed, supports LRC)."""
        params = {
            "track_name": title,
            "artist_name": artist,
            "album_name": album,
            "duration": int(duration),
        }
        url = "https://lrclib.net/api/get?" + urllib.parse.urlencode(
            {k: v for k, v in params.items() if v}
        )
        data = self._get_json(url)
        if not data:
            return None

        synced_lrc = data.get("syncedLyrics", "")
        plain = data.get("plainLyrics", "")

        if synced_lrc:
            return Lyrics.from_lrc(synced_lrc, source="lrclib")
        if plain:
            return Lyrics(plain=plain, source="lrclib")
        return None

    def _fetch_genius(self, title: str, artist: str) -> Optional[Lyrics]:
        """Fetch plain lyrics via Genius API (requires API key in settings)."""
        api_key = self._settings.get("genius_api_key", "")
        if not api_key:
            return None

        search_url = (
            "https://api.genius.com/search?q="
            + urllib.parse.quote(f"{artist} {title}")
        )
        headers = {"Authorization": f"Bearer {api_key}",
                   "User-Agent": "AuroraAudioPlayer/1.0"}
        data = self._get_json(search_url, headers=headers)
        if not data:
            return None

        hits = data.get("response", {}).get("hits", [])
        if not hits:
            return None

        # Get lyrics URL from first result
        song_url = hits[0].get("result", {}).get("url", "")
        if not song_url:
            return None

        # Scrape lyrics page (basic extraction)
        try:
            req = urllib.request.Request(song_url, headers={
                "User-Agent": "Mozilla/5.0"
            })
            with urllib.request.urlopen(req, timeout=8) as resp:
                html = resp.read().decode("utf-8", errors="ignore")

            # Extract text between lyrics containers (simplified)
            # A full implementation would use BeautifulSoup
            plain = self._extract_genius_text(html)
            if plain:
                return Lyrics(plain=plain, source="genius")
        except Exception as exc:
            log.debug("Genius scrape failed: %s", exc)

        return None

    @staticmethod
    def _extract_genius_text(html: str) -> str:
        """Very basic Genius lyrics extraction."""
        import re
        matches = re.findall(r'<div[^>]*data-lyrics-container[^>]*>(.*?)</div>',
                             html, re.DOTALL)
        if not matches:
            return ""
        text = " ".join(matches)
        text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"\[([^\]]+)\]", r"\n[\1]\n", text)
        return text.strip()

    # ------------------------------------------------------------------
    # Cache
    # ------------------------------------------------------------------

    def _cache_key(self, title: str, artist: str) -> str:
        import hashlib
        raw = f"{artist.lower().strip()}-{title.lower().strip()}"
        return hashlib.md5(raw.encode("utf-8")).hexdigest()

    def _load_cache(self, key: str) -> Optional[Lyrics]:
        plain_f = CACHE_DIR / f"{key}.txt"
        lrc_f = CACHE_DIR / f"{key}.lrc"
        if lrc_f.exists():
            return Lyrics.from_lrc(lrc_f.read_text(encoding="utf-8"), source="cache")
        if plain_f.exists():
            return Lyrics(plain=plain_f.read_text(encoding="utf-8"), source="cache")
        return None

    def _save_cache(self, key: str, lyrics: Lyrics) -> None:
        try:
            if lyrics.is_synced:
                (CACHE_DIR / f"{key}.lrc").write_text(lyrics.to_lrc(), encoding="utf-8")
            elif lyrics.plain:
                (CACHE_DIR / f"{key}.txt").write_text(lyrics.plain, encoding="utf-8")
        except Exception as exc:
            log.debug("Lyrics cache write failed: %s", exc)

    # ------------------------------------------------------------------
    # HTTP helper
    # ------------------------------------------------------------------

    def _get_json(self, url: str, headers: Optional[dict] = None) -> Optional[dict]:
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "AuroraAudioPlayer/1.0",
                **(headers or {}),
            })
            with urllib.request.urlopen(req, timeout=8) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:
            log.debug("HTTP GET failed (%s): %s", url, exc)
            return None
