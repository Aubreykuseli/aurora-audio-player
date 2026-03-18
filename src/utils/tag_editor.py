# -*- coding: utf-8 -*-
"""Tag reading and writing using mutagen. Returns plain dicts."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

FORMAT_MAP = {
    ".mp3": "MP3", ".flac": "FLAC", ".ogg": "OGG", ".opus": "OPUS",
    ".m4a": "AAC", ".aac": "AAC", ".wav": "WAV", ".aiff": "AIFF",
    ".ape": "APE", ".wv": "WavPack", ".wma": "WMA",
    ".dsf": "DSD", ".dff": "DSD",
}


def read_tags(path: Path) -> dict:
    """Read audio metadata. Always returns a plain dict with keys:
    title, artist, album, genre, year, track_number, disc_number,
    duration, bitrate, sample_rate, bit_depth, replay_gain, format.
    Never raises - falls back to safe defaults on any error.
    """
    info = {
        "title":        path.stem,
        "artist":       "",
        "album":        "",
        "genre":        "",
        "year":         0,
        "track_number": 0,
        "disc_number":  1,
        "duration":     0.0,
        "bitrate":      0,
        "sample_rate":  44100,
        "bit_depth":    16,
        "replay_gain":  0.0,
        "format":       FORMAT_MAP.get(path.suffix.lower(),
                                       path.suffix.upper().lstrip(".")),
    }
    try:
        from mutagen import File as MFile  # type: ignore
        audio = MFile(str(path), easy=True)
        if audio is None:
            return info

        if hasattr(audio, "info"):
            ai = audio.info
            info["duration"]    = float(getattr(ai, "length",      0.0))
            info["bitrate"]     = int(getattr(ai,   "bitrate",     0) / 1000)
            info["sample_rate"] = int(getattr(ai,   "sample_rate", 44100))
            info["bit_depth"]   = int(getattr(ai,   "bits_per_sample", 16))

        def _get(key: str, default: str = "") -> str:
            val = audio.get(key)
            return str(val[0]).strip() if val else default

        info["title"]  = _get("title")  or path.stem
        info["artist"] = _get("artist")
        info["album"]  = _get("album")
        info["genre"]  = _get("genre")
        info["year"]   = _safe_int(_get("date", "0")[:4])

        tn = _get("tracknumber", "0")
        info["track_number"] = _safe_int(tn.split("/")[0])
        dn = _get("discnumber", "1")
        info["disc_number"]  = _safe_int(dn.split("/")[0]) or 1

        rg = _get("replaygain_track_gain", "0")
        info["replay_gain"] = _safe_float(
            rg.replace(" dB", "").replace("dB", ""))

    except Exception as exc:
        log.debug("Tag read error for %s: %s", path, exc)

    return info


def write_tags(path: Path, updates: dict) -> bool:
    """Write metadata fields back to a file. Returns True on success."""
    try:
        from mutagen import File as MFile  # type: ignore
        audio = MFile(str(path), easy=True)
        if audio is None:
            return False
        field_map = {
            "title": "title", "artist": "artist", "album": "album",
            "genre": "genre", "year": "date", "track_number": "tracknumber",
        }
        for key, tag in field_map.items():
            if key in updates:
                audio[tag] = [str(updates[key])]
        audio.save()
        log.info("Tags saved for %s", path.name)
        return True
    except Exception as exc:
        log.error("Tag write failed for %s: %s", path, exc)
        return False


def extract_album_art(path: Path, cache_dir: Path) -> Optional[Path]:
    """Extract embedded album art and cache it. Returns cache path or None."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    # Use hash of full path to avoid collisions between same-named files
    import hashlib
    path_hash = hashlib.md5(str(path).encode()).hexdigest()[:12]
    cache_key = f"{path_hash}_{path.stat().st_size}.png"
    cached = cache_dir / cache_key
    if cached.exists():
        return cached
    try:
        from mutagen import File as MFile  # type: ignore
        audio = MFile(str(path))
        if audio is None:
            return None
        art_data: Optional[bytes] = None

        # ID3 (MP3)
        if hasattr(audio, "tags") and audio.tags:
            for key in list(audio.tags.keys()):
                if key.startswith("APIC"):
                    art_data = audio.tags[key].data
                    break

        # FLAC / OGG
        if art_data is None and hasattr(audio, "pictures"):
            pics = audio.pictures
            if pics:
                art_data = pics[0].data

        # MP4/M4A
        if art_data is None and hasattr(audio, "tags") and audio.tags:
            covr = audio.tags.get("covr")
            if covr:
                art_data = bytes(covr[0])

        if art_data:
            cached.write_bytes(art_data)
            return cached
    except Exception as exc:
        log.debug("Art extraction failed for %s: %s", path, exc)
    return None


def _safe_int(value: str, default: int = 0) -> int:
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


def _safe_float(value: str, default: float = 0.0) -> float:
    try:
        return float(value)
    except (ValueError, TypeError):
        return default
