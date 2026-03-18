# -*- coding: utf-8 -*-
"""Last.fm scrobbling plugin."""

from __future__ import annotations

import hashlib
import logging
import threading
import time
from pathlib import Path
from typing import Optional
from urllib.parse import urlencode
from urllib.request import urlopen, Request
import json

log = logging.getLogger(__name__)

API_URL = "https://ws.audioscrobbler.com/2.0/"


class LastFMScrobbler:
    """Scrobbles tracks to Last.fm using the official API.

    Requires a Last.fm API key and secret. Sessions are obtained via
    the desktop auth flow (md5 password is no longer preferred;
    use the web auth flow for new accounts).
    """

    def __init__(self, settings) -> None:  # type: ignore[type-arg]
        self._settings = settings
        self._session_key: Optional[str] = None
        self._queue: list[dict] = []
        self._lock = threading.Lock()
        self._scrobble_timer: Optional[threading.Timer] = None
        self._current_track: Optional[dict] = None
        self._track_start: float = 0.0
        self._scrobbled_current = False

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    def authenticate(self, username: str, password: str) -> bool:
        """Authenticate with username + password (md5). Returns True on success."""
        try:
            token = self._get_mobile_session(username, password)
            if token:
                self._session_key = token
                log.info("Last.fm authenticated for %s", username)
                return True
        except Exception as exc:
            log.error("Last.fm auth failed: %s", exc)
        return False

    def _get_mobile_session(self, username: str, password: str) -> Optional[str]:
        params = {
            "method": "auth.getMobileSession",
            "username": username,
            "password": password,
            "api_key": self._settings.lastfm_api_key,
        }
        params["api_sig"] = self._sign(params)
        params["format"] = "json"
        data = self._post(params)
        return data.get("session", {}).get("key")

    # ------------------------------------------------------------------
    # Now playing + scrobble
    # ------------------------------------------------------------------

    def track_started(self, title: str, artist: str, album: str, duration: float) -> None:
        """Call when a new track starts playing."""
        self._current_track = {
            "track": title, "artist": artist, "album": album, "duration": int(duration)
        }
        self._track_start = time.time()
        self._scrobbled_current = False

        if self._settings.lastfm_enabled and self._session_key:
            threading.Thread(
                target=self._update_now_playing,
                args=(title, artist, album),
                daemon=True,
            ).start()

        # Schedule scrobble at 50% of duration or 4 minutes
        delay = min(duration * 0.5, 240)
        if self._scrobble_timer:
            self._scrobble_timer.cancel()
        self._scrobble_timer = threading.Timer(delay, self._scrobble_current)
        self._scrobble_timer.start()

    def track_stopped(self) -> None:
        if self._scrobble_timer:
            self._scrobble_timer.cancel()
        self._current_track = None

    def _update_now_playing(self, title: str, artist: str, album: str) -> None:
        try:
            params = {
                "method": "track.updateNowPlaying",
                "track": title,
                "artist": artist,
                "album": album,
                "api_key": self._settings.lastfm_api_key,
                "sk": self._session_key,
            }
            params["api_sig"] = self._sign(params)
            params["format"] = "json"
            self._post(params)
            log.debug("Now playing updated: %s - %s", artist, title)
        except Exception as exc:
            log.warning("Now playing update failed: %s", exc)

    def _scrobble_current(self) -> None:
        if not self._current_track or self._scrobbled_current:
            return
        if not (self._settings.lastfm_enabled and self._session_key):
            return
        try:
            track = dict(self._current_track)
            track["timestamp"] = int(self._track_start)
            track["api_key"] = self._settings.lastfm_api_key
            track["sk"] = self._session_key
            track["method"] = "track.scrobble"
            track["api_sig"] = self._sign(track)
            track["format"] = "json"
            self._post(track)
            self._scrobbled_current = True
            log.info("Scrobbled: %s - %s", track.get("artist"), track.get("track"))
        except Exception as exc:
            log.warning("Scrobble failed: %s", exc)
            # Queue for retry
            with self._lock:
                self._queue.append(dict(self._current_track))

    # ------------------------------------------------------------------
    # Signing / HTTP
    # ------------------------------------------------------------------

    def _sign(self, params: dict) -> str:
        """Generate Last.fm API signature."""
        filtered = {k: v for k, v in params.items() if k not in ("format", "callback")}
        sig_str = "".join(f"{k}{v}" for k, v in sorted(filtered.items()))
        sig_str += self._settings.lastfm_api_secret
        return hashlib.md5(sig_str.encode("utf-8")).hexdigest()

    def _post(self, params: dict) -> dict:
        data = urlencode(params).encode("utf-8")
        req = Request(API_URL, data=data, method="POST")
        req.add_header("User-Agent", "AuroraAudioPlayer/1.0")
        with urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
