# -*- coding: utf-8 -*-
"""
Aurora Audio Engine.
Backend priority: VLC (if installed) -> pygame (always available via pip)
"""

from __future__ import annotations

import logging
import os
import platform
import sys
import threading
import time
from enum import Enum, auto
from pathlib import Path
from typing import Callable, Optional

log = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {
    ".mp3", ".wav", ".flac", ".ogg", ".m4a", ".aac",
    ".opus", ".wma", ".aiff", ".ape", ".wv",
}


class PlaybackState(Enum):
    STOPPED   = auto()
    PLAYING   = auto()
    PAUSED    = auto()
    BUFFERING = auto()
    ERROR     = auto()


class PlaybackEvent:
    def __init__(self, state: PlaybackState, position: float = 0.0,
                 duration: float = 0.0, track_path: Optional[Path] = None,
                 error: Optional[str] = None):
        self.state      = state
        self.position   = position
        self.duration   = duration
        self.track_path = track_path
        self.error      = error


StateCallback = Callable[[PlaybackEvent], None]


# ---------------------------------------------------------------------------
# VLC path helper
# ---------------------------------------------------------------------------
def _setup_vlc_path() -> bool:
    if platform.system() != "Windows":
        return True
    is64 = sys.maxsize > 2**32
    candidates = (
        [r"C:\Program Files\VideoLAN\VLC",
         r"C:\Program Files (x86)\VideoLAN\VLC"]
        if is64 else
        [r"C:\Program Files (x86)\VideoLAN\VLC",
         r"C:\Program Files\VideoLAN\VLC"]
    )
    for p in candidates:
        dll = os.path.join(p, "libvlc.dll")
        if not os.path.exists(dll):
            continue
        try:
            with open(dll, "rb") as f:
                f.seek(0x3C)
                pe = int.from_bytes(f.read(4), "little")
                f.seek(pe + 4)
                machine = int.from_bytes(f.read(2), "little")
            if (machine == 0x8664) != is64:
                continue
        except Exception:
            pass
        try:
            os.add_dll_directory(p)
            os.environ["PATH"] = p + os.pathsep + os.environ.get("PATH", "")
            log.info("VLC found: %s", p)
            return True
        except Exception:
            pass
    return False


# ---------------------------------------------------------------------------
# Pygame backend
# ---------------------------------------------------------------------------
class _PygameBackend:
    def __init__(self):
        self._pygame   = None
        self._loaded   = False
        self._path: Optional[Path] = None
        self._duration = 0.0
        self._start_time = 0.0
        self._pause_pos  = 0.0
        self._paused     = False
        self._init()

    def _init(self):
        try:
            import pygame  # type: ignore
            pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=2048)
            pygame.mixer.init()
            self._pygame = pygame
            log.info("pygame.mixer ready (%.0f Hz)", pygame.mixer.get_init()[0])
        except Exception as exc:
            log.warning("pygame unavailable: %s  -- run: pip install pygame", exc)

    @property
    def available(self): return self._pygame is not None

    def load(self, path: Path) -> bool:
        if not self._pygame:
            return False
        try:
            self._pygame.mixer.music.load(str(path))
            self._duration = 0.0
            try:
                from mutagen import File as MF  # type: ignore
                mf = MF(str(path))
                if mf and hasattr(mf, "info"):
                    self._duration = float(getattr(mf.info, "length", 0.0))
            except Exception:
                pass
            self._path    = path
            self._loaded  = True
            self._paused  = False
            self._pause_pos  = 0.0
            self._start_time = 0.0
            return True
        except Exception as exc:
            log.error("pygame load failed: %s", exc)
            return False

    def play(self):
        if not self._pygame or not self._loaded:
            return
        if self._paused:
            self._pygame.mixer.music.unpause()
            self._paused = False
            self._start_time = time.time() - self._pause_pos
        else:
            self._pygame.mixer.music.play()
            self._start_time = time.time()
            self._pause_pos  = 0.0

    def pause(self):
        if not self._pygame:
            return
        self._pause_pos = self.position
        self._pygame.mixer.music.pause()
        self._paused = True

    def stop(self):
        if self._pygame:
            self._pygame.mixer.music.stop()
        self._paused     = False
        self._pause_pos  = 0.0
        self._start_time = 0.0

    def seek(self, seconds: float):
        if not self._pygame or not self._loaded:
            return
        try:
            self._pygame.mixer.music.play(start=max(0.0, seconds))
            self._start_time = time.time() - seconds
            self._paused    = False
            self._pause_pos = 0.0
        except Exception as exc:
            log.debug("seek error: %s", exc)

    def set_volume(self, v: int):
        if self._pygame:
            self._pygame.mixer.music.set_volume(max(0, min(100, v)) / 100.0)

    @property
    def is_playing(self) -> bool:
        return bool(self._pygame and
                    self._pygame.mixer.music.get_busy() and
                    not self._paused)

    @property
    def position(self) -> float:
        if self._paused:
            return self._pause_pos
        if not self._loaded or self._start_time == 0.0:
            return 0.0
        if self._pygame and self._pygame.mixer.music.get_busy():
            return max(0.0, time.time() - self._start_time)
        # Music has ended naturally — clamp to duration
        if self._duration > 0:
            return self._duration
        return 0.0

    @property
    def duration(self) -> float:
        return self._duration

    @property
    def ended(self) -> bool:
        if not self._pygame or not self._loaded or self._start_time == 0.0:
            return False
        if self._paused:
            return False
        # Ended = was playing, now not busy, and a meaningful amount of time has passed
        return (
            not self._pygame.mixer.music.get_busy()
            and (time.time() - self._start_time) > 0.5
        )


# ---------------------------------------------------------------------------
# VLC backend (optional)
# ---------------------------------------------------------------------------
class _VLCBackend:
    def __init__(self):
        self._instance = None
        self._player   = None
        self._duration = 0.0
        _setup_vlc_path()
        self._init()

    def _init(self):
        try:
            import vlc  # type: ignore
            self._instance = vlc.Instance("--no-video --quiet")
            self._player   = self._instance.media_player_new()
            self._vlc      = vlc
            log.info("VLC backend ready")
        except Exception as exc:
            log.info("VLC not available (%s) - using pygame", exc)

    @property
    def available(self): return self._player is not None

    def load(self, path: Path) -> bool:
        if not self._player:
            return False
        try:
            media = self._instance.media_new(str(path))
            media.parse()
            self._duration = media.get_duration() / 1000.0
            self._player.set_media(media)
            return True
        except Exception as exc:
            log.error("VLC load: %s", exc)
            return False

    def play(self):
        if self._player: self._player.play()

    def pause(self):
        if self._player: self._player.pause()

    def stop(self):
        if self._player: self._player.stop()

    def seek(self, seconds: float):
        if self._player and self._duration > 0:
            self._player.set_position(max(0.0, min(1.0, seconds / self._duration)))

    def set_volume(self, v: int):
        if self._player:
            self._player.audio_set_volume(max(0, min(100, v)))

    def apply_eq(self, bands: dict):
        try:
            import vlc  # type: ignore
            eq = vlc.AudioEqualizer()
            fm = {"32": 0,"64": 1,"125": 2,"250": 3,"500": 4,
                  "1k": 5,"2k": 6,"4k": 7,"8k": 8,"16k": 9}
            for k, db in bands.items():
                if k in fm:
                    eq.set_amp_at_index(float(db), fm[k])
            self._player.set_equalizer(eq)
        except Exception:
            pass

    @property
    def is_playing(self) -> bool:
        return bool(self._player and self._player.is_playing())

    @property
    def position(self) -> float:
        if not self._player:
            return 0.0
        try:
            return max(0.0, self._player.get_time() / 1000.0)
        except Exception:
            return 0.0

    @property
    def duration(self) -> float:
        return self._duration

    @property
    def ended(self) -> bool:
        if not self._player:
            return False
        try:
            import vlc  # type: ignore
            return self._player.get_state() == vlc.State.Ended
        except Exception:
            return False


# ---------------------------------------------------------------------------
# Public AudioEngine
# ---------------------------------------------------------------------------
class AudioEngine:
    """Public audio engine. Uses VLC if available, otherwise pygame."""

    def __init__(self, settings) -> None:
        self._settings  = settings
        self._listeners: list[StateCallback] = []
        self._state     = PlaybackState.STOPPED
        self._current_path: Optional[Path] = None
        self._volume: int = getattr(settings, "volume", 80)
        self._lock      = threading.RLock()

        vlc_be = _VLCBackend()
        if vlc_be.available:
            self._be           = vlc_be
            self._backend_name = "VLC"
        else:
            self._be           = _PygameBackend()
            self._backend_name = "pygame" if self._be.available else "none"

        if self._backend_name == "none":
            log.error("No audio backend! Run: pip install pygame")
        else:
            log.info("Audio backend: %s", self._backend_name)

        self._be.set_volume(self._volume)
        # _player attribute expected by some GUI checks
        self._player = self._be.available

        self._stop_poll = threading.Event()
        self._poll_thread = threading.Thread(
            target=self._poll_loop, daemon=True, name="aurora-poll")
        self._poll_thread.start()

    # ------------------------------------------------------------------
    def load_url(self, url: str) -> bool:
        """Load a streaming URL (radio/podcast). Does not require a file path."""
        with self._lock:
            try:
                be = self._be
                if hasattr(be, "_instance") and be.available:
                    # VLC: create media from URL
                    media = be._instance.media_new(url)
                    be._player.set_media(media)
                    be._duration = 0.0
                    self._current_path = None
                    self._state = PlaybackState.STOPPED
                    return True
                elif hasattr(be, "_pygame") and be._pygame:
                    # pygame: load URL directly (works for HTTP streams)
                    be._pygame.mixer.music.load(url)
                    be._loaded = True
                    be._duration = 0.0
                    be._paused = False
                    be._pause_pos = 0.0
                    be._start_time = 0.0
                    self._current_path = None
                    self._state = PlaybackState.STOPPED
                    return True
            except Exception as exc:
                log.error("load_url failed for %s: %s", url, exc)
        return False

    def load(self, path: Path) -> bool:
        if not path.exists():
            log.error("File not found: %s", path)
            return False
        with self._lock:
            ok = self._be.load(path)
            if ok:
                self._current_path = path
                self._state = PlaybackState.STOPPED
            return ok

    def play(self):
        with self._lock:
            self._be.play()
            self._state = PlaybackState.PLAYING
            self._emit(PlaybackState.PLAYING)

    def pause(self):
        with self._lock:
            self._be.pause()
            self._state = PlaybackState.PAUSED
            self._emit(PlaybackState.PAUSED)

    def stop(self):
        with self._lock:
            self._be.stop()
            self._state = PlaybackState.STOPPED
            self._emit(PlaybackState.STOPPED)

    def seek(self, seconds: float):
        self._be.seek(seconds)

    def apply_equalizer(self, bands: dict):
        if hasattr(self._be, "apply_eq"):
            self._be.apply_eq(bands)
            # VLC resets internal volume when set_equalizer is called — restore it
            self._be.set_volume(self._volume)

    @property
    def state(self) -> PlaybackState:
        return self._state

    @property
    def position(self) -> float:
        return self._be.position

    @property
    def duration(self) -> float:
        return self._be.duration

    @property
    def volume(self) -> int:
        return self._volume

    @volume.setter
    def volume(self, v: int):
        self._volume = max(0, min(100, v))
        self._be.set_volume(self._volume)

    def add_listener(self, cb: StateCallback):
        self._listeners.append(cb)

    def remove_listener(self, cb: StateCallback):
        self._listeners = [l for l in self._listeners if l is not cb]

    def _emit(self, state: PlaybackState, **kw):
        evt = PlaybackEvent(
            state=state,
            position=self.position,
            duration=self.duration,
            track_path=kw.get("track_path", self._current_path),
        )
        for cb in list(self._listeners):
            try:
                cb(evt)
            except Exception as exc:
                log.debug("Listener error: %s", exc)

    def _poll_loop(self):
        """Background thread: detect natural end-of-track and emit STOPPED."""
        while not self._stop_poll.is_set():
            self._stop_poll.wait(0.5)   # 500 ms — GUI timer handles UI updates at 300 ms
            try:
                with self._lock:
                    if self._state == PlaybackState.PLAYING and self._be.ended:
                        self._state = PlaybackState.STOPPED
                        self._emit(PlaybackState.STOPPED)
            except Exception:
                pass

    def shutdown(self):
        self._stop_poll.set()
        self._be.stop()
        log.info("AudioEngine shut down")
