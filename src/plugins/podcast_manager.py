# -*- coding: utf-8 -*-
"""Podcast manager  -  subscribe, fetch, and play podcast episodes."""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional
import urllib.request

log = logging.getLogger(__name__)

PODCASTS_FILE = Path.home() / ".aurora" / "podcasts.json"


@dataclass
class PodcastEpisode:
    title: str
    url: str
    published: str = ""
    duration: float = 0.0
    description: str = ""
    listened: bool = False
    downloaded_path: Optional[Path] = None
    guid: str = ""

    def to_dict(self) -> dict:
        d = dict(self.__dict__)
        if self.downloaded_path:
            d["downloaded_path"] = str(self.downloaded_path)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "PodcastEpisode":
        d = dict(d)
        if d.get("downloaded_path"):
            d["downloaded_path"] = Path(d["downloaded_path"])
        return cls(**d)


@dataclass
class Podcast:
    title: str
    feed_url: str
    description: str = ""
    image_url: str = ""
    episodes: list[PodcastEpisode] = field(default_factory=list)
    last_refreshed: str = ""

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "feed_url": self.feed_url,
            "description": self.description,
            "image_url": self.image_url,
            "last_refreshed": self.last_refreshed,
            "episodes": [e.to_dict() for e in self.episodes],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Podcast":
        episodes = [PodcastEpisode.from_dict(e) for e in d.get("episodes", [])]
        return cls(
            title=d.get("title", ""),
            feed_url=d.get("feed_url", ""),
            description=d.get("description", ""),
            image_url=d.get("image_url", ""),
            last_refreshed=d.get("last_refreshed", ""),
            episodes=episodes,
        )


class PodcastManager:
    """Subscribe to RSS podcast feeds, fetch episodes, and play/download them."""

    def __init__(self, engine, settings) -> None:  # type: ignore[type-arg]
        self._engine = engine
        self._settings = settings
        self._podcasts: list[Podcast] = []
        self._download_dir = Path.home() / ".aurora" / "podcasts"
        self._download_dir.mkdir(parents=True, exist_ok=True)
        self._load()

    # ------------------------------------------------------------------
    # Subscriptions
    # ------------------------------------------------------------------

    def subscribe(self, feed_url: str) -> Optional[Podcast]:
        """Add a new podcast by RSS feed URL. Fetches initial episodes."""
        for p in self._podcasts:
            if p.feed_url == feed_url:
                log.info("Already subscribed to %s", feed_url)
                return p
        podcast = Podcast(title="Loading...", feed_url=feed_url)
        self._podcasts.append(podcast)
        self._refresh(podcast)
        self._save()
        return podcast

    def unsubscribe(self, feed_url: str) -> None:
        self._podcasts = [p for p in self._podcasts if p.feed_url != feed_url]
        self._save()

    def refresh_all(self, callback=None) -> None:
        """Refresh all subscribed feeds in background threads."""
        def worker():
            for p in self._podcasts:
                self._refresh(p)
            self._save()
            if callback:
                callback()

        threading.Thread(target=worker, daemon=True, name="aurora-podcast-refresh").start()

    def _refresh(self, podcast: Podcast) -> None:
        try:
            import feedparser  # type: ignore
            feed = feedparser.parse(podcast.feed_url)
            podcast.title = feed.feed.get("title", podcast.feed_url)
            podcast.description = feed.feed.get("summary", "")
            podcast.image_url = feed.feed.get("image", {}).get("href", "")
            podcast.last_refreshed = datetime.utcnow().isoformat()

            existing_guids = {e.guid for e in podcast.episodes}
            new_eps = []
            for entry in feed.entries:
                guid = entry.get("id", entry.get("link", ""))
                if guid in existing_guids:
                    continue
                # Find audio enclosure
                audio_url = ""
                for enc in entry.get("enclosures", []):
                    if enc.get("type", "").startswith("audio"):
                        audio_url = enc.get("href", "")
                        break
                if not audio_url:
                    continue

                duration_str = entry.get("itunes_duration", "0")
                duration = _parse_duration(duration_str)

                ep = PodcastEpisode(
                    title=entry.get("title", "Untitled"),
                    url=audio_url,
                    published=entry.get("published", ""),
                    duration=duration,
                    description=entry.get("summary", ""),
                    guid=guid,
                )
                new_eps.append(ep)

            podcast.episodes = new_eps + podcast.episodes
            log.info("Refreshed '%s': %d new episode(s)", podcast.title, len(new_eps))
        except ImportError:
            log.warning("feedparser not installed  -  run: pip install feedparser")
        except Exception as exc:
            log.error("Failed to refresh %s: %s", podcast.feed_url, exc)

    # ------------------------------------------------------------------
    # Playback
    # ------------------------------------------------------------------

    def play_episode(self, episode: PodcastEpisode) -> None:
        """Stream or play a downloaded podcast episode."""
        src = str(episode.downloaded_path) if episode.downloaded_path else episode.url
        log.info("Playing episode: %s (%s)", episode.title, src)
        if self._engine._player is not None:
            try:
                import vlc  # type: ignore
                media = self._engine._instance.media_new(src)
                self._engine._player.set_media(media)
                self._engine._player.play()
                episode.listened = True
                self._save()
            except Exception as exc:
                log.error("Podcast playback failed: %s", exc)

    # ------------------------------------------------------------------
    # Download
    # ------------------------------------------------------------------

    def download_episode(self, episode: PodcastEpisode,
                         on_progress=None) -> Optional[Path]:
        """Download an episode to local storage."""
        safe_name = "".join(c if c.isalnum() or c in "-_ " else "_" for c in episode.title)
        ext = episode.url.split("?")[0].rsplit(".", 1)[-1] or "mp3"
        dest = self._download_dir / f"{safe_name}.{ext}"

        def worker():
            try:
                req = urllib.request.Request(
                    episode.url,
                    headers={"User-Agent": "AuroraAudioPlayer/1.0"}
                )
                with urllib.request.urlopen(req, timeout=30) as resp:
                    total = int(resp.headers.get("Content-Length", 0))
                    done = 0
                    with open(dest, "wb") as f:
                        while chunk := resp.read(65536):
                            f.write(chunk)
                            done += len(chunk)
                            if on_progress and total:
                                on_progress(done, total)
                episode.downloaded_path = dest
                self._save()
                log.info("Downloaded: %s -> %s", episode.title, dest)
            except Exception as exc:
                log.error("Download failed: %s", exc)

        threading.Thread(target=worker, daemon=True, name="aurora-dl").start()
        return dest

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    @property
    def podcasts(self) -> list[Podcast]:
        return list(self._podcasts)

    def unplayed_count(self) -> int:
        return sum(1 for p in self._podcasts for e in p.episodes if not e.listened)

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _save(self) -> None:
        PODCASTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        PODCASTS_FILE.write_text(
            json.dumps([p.to_dict() for p in self._podcasts], indent=2),
            encoding="utf-8",
        )

    def _load(self) -> None:
        if PODCASTS_FILE.exists():
            try:
                data = json.loads(PODCASTS_FILE.read_text(encoding="utf-8"))
                self._podcasts = [Podcast.from_dict(d) for d in data]
            except Exception as exc:
                log.warning("Could not load podcasts: %s", exc)


def _parse_duration(value: str) -> float:
    """Parse itunes:duration which may be HH:MM:SS, MM:SS, or seconds."""
    if not value:
        return 0.0
    try:
        parts = [float(x) for x in value.strip().split(":")]
        if len(parts) == 3:
            return parts[0] * 3600 + parts[1] * 60 + parts[2]
        if len(parts) == 2:
            return parts[0] * 60 + parts[1]
        return float(parts[0])
    except (ValueError, IndexError):
        return 0.0
