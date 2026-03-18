# -*- coding: utf-8 -*-
"""Aurora Audio Player  -  test suite.

Run with: pytest tests/ -v --cov=src --cov-report=html
"""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import MagicMock, patch, PropertyMock
import pytest

# ---------------------------------------------------------------------------
# Settings tests
# ---------------------------------------------------------------------------

class TestSettings:
    def test_defaults_loaded(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.utils.settings.CONFIG_PATH", tmp_path / "config.json")
        from src.utils.settings import Settings
        s = Settings.load()
        assert s.volume == 72
        assert s.crossfade_sec == 3.0

    def test_save_and_reload(self, tmp_path, monkeypatch):
        cfg = tmp_path / "config.json"
        monkeypatch.setattr("src.utils.settings.CONFIG_PATH", cfg)
        from src.utils.settings import Settings
        s = Settings.load()
        s.volume = 50
        s.save()
        s2 = Settings.load()
        assert s2.volume == 50

    def test_add_library_folder(self, tmp_path, monkeypatch):
        monkeypatch.setattr("src.utils.settings.CONFIG_PATH", tmp_path / "c.json")
        from src.utils.settings import Settings
        s = Settings.load()
        folder = tmp_path / "music"
        folder.mkdir()
        s.add_library_folder(folder)
        assert str(folder) in s._data["library_folders"]
        s.add_library_folder(folder)  # idempotent
        assert s._data["library_folders"].count(str(folder)) == 1


# ---------------------------------------------------------------------------
# PlaylistManager tests
# ---------------------------------------------------------------------------

class TestPlaylistManager:
    @pytest.fixture
    def pm(self):
        from src.utils.settings import Settings
        from src.core.playlist_manager import PlaylistManager
        return PlaylistManager(Settings({}))

    @pytest.fixture
    def tracks(self, tmp_path):
        from src.core.playlist_manager import Track
        files = []
        for i in range(5):
            p = tmp_path / f"track{i}.mp3"
            p.touch()
            files.append(Track(path=p, title=f"Track {i}", artist="Artist", duration=180.0))
        return files

    def test_add_and_count(self, pm, tracks):
        for t in tracks:
            pm.add(t)
        assert len(pm) == 5

    def test_next_cycles(self, pm, tracks):
        pm.set_tracks(tracks)
        pm.repeat = __import__("src.core.playlist_manager", fromlist=["RepeatMode"]).RepeatMode.ALL
        for _ in range(len(tracks)):
            pm.next()
        assert pm.current_index == 0  # wrapped back

    def test_jump(self, pm, tracks):
        pm.set_tracks(tracks)
        t = pm.jump(3)
        assert t.title == "Track 3"

    def test_shuffle_no_repeat(self, pm, tracks):
        pm.set_tracks(tracks)
        pm.shuffle = True
        seen = set()
        for _ in range(10):
            t = pm.next()
            if t:
                seen.add(t.title)
        assert len(seen) > 1  # shuffle produces varied order

    def test_clear(self, pm, tracks):
        pm.set_tracks(tracks)
        pm.clear()
        assert len(pm) == 0
        assert pm.current is None

    def test_save_load_m3u(self, pm, tracks, tmp_path):
        pm.set_tracks(tracks)
        out = tmp_path / "test.m3u"
        pm.save_m3u(out)
        lines = out.read_text().splitlines()
        assert lines[0] == "#EXTM3U"
        assert any(str(tracks[0].path) in l for l in lines)


# ---------------------------------------------------------------------------
# Equalizer tests
# ---------------------------------------------------------------------------

class TestEqualizer:
    def test_preset_apply(self):
        from src.core.equalizer import EqualizerState
        eq = EqualizerState()
        assert eq.set_preset("Rock")
        assert eq.bands["32"] == 5.0
        assert eq.preset_name == "Rock"

    def test_invalid_preset(self):
        from src.core.equalizer import EqualizerState
        eq = EqualizerState()
        assert not eq.set_preset("DoesNotExist")

    def test_band_clamp(self):
        from src.core.equalizer import EqualizerState
        eq = EqualizerState()
        eq.set_band("32", 999.0)
        assert eq.bands["32"] == 12.0
        eq.set_band("32", -999.0)
        assert eq.bands["32"] == -12.0

    def test_serialise_round_trip(self):
        from src.core.equalizer import EqualizerState
        eq = EqualizerState()
        eq.set_preset("Jazz")
        d = eq.to_dict()
        eq2 = EqualizerState.from_dict(d)
        assert eq2.preset_name == "Jazz"
        assert eq2.bands == eq.bands

    def test_as_list_length(self):
        from src.core.equalizer import EqualizerState
        eq = EqualizerState()
        assert len(eq.as_list) == 10


# ---------------------------------------------------------------------------
# Tag editor tests
# ---------------------------------------------------------------------------

class TestTagEditor:
    def test_safe_int(self):
        from src.utils.tag_editor import _safe_int
        assert _safe_int("42") == 42
        assert _safe_int("bad") == 0
        assert _safe_int("3/12") == 0  # raw fraction -> 0 (split needed)

    def test_safe_float(self):
        from src.utils.tag_editor import _safe_float
        assert _safe_float("1.5") == 1.5
        assert _safe_float("") == 0.0

    def test_format_map(self):
        from src.utils.tag_editor import FORMAT_MAP
        assert FORMAT_MAP[".mp3"] == "MP3"
        assert FORMAT_MAP[".flac"] == "FLAC"
        assert FORMAT_MAP[".dsf"] == "DSD"

    def test_read_tags_nonexistent(self, tmp_path):
        from src.utils.tag_editor import read_tags
        p = tmp_path / "ghost.mp3"
        p.touch()  # empty file  -  mutagen will fail gracefully
        t = read_tags(p)
        assert isinstance(t, dict)
        assert t["title"] == p.stem  # falls back to filename stem


# ---------------------------------------------------------------------------
# AudioEngine tests (mocked VLC)
# ---------------------------------------------------------------------------

class TestAudioEngine:
    @pytest.fixture
    def engine(self):
        from src.utils.settings import Settings
        settings = Settings({"volume": 80, "crossfade_sec": 3.0,
                             "replaygain_enabled": True})
        with patch("src.core.audio_engine.AudioEngine._init_vlc"):
            from src.core.audio_engine import AudioEngine
            e = AudioEngine(settings)
            e._player = MagicMock()
            e._instance = MagicMock()
            e._player.get_time.return_value = 30000    # 30s in ms
            e._player.get_length.return_value = 180000 # 3 min
            return e

    def test_initial_state(self, engine):
        from src.core.audio_engine import PlaybackState
        assert engine.state == PlaybackState.STOPPED

    def test_volume_clamp(self, engine):
        engine.volume = 150
        assert engine.volume == 100
        engine.volume = -10
        assert engine.volume == 0

    def test_mute(self, engine):
        engine.muted = True
        engine._player.audio_set_volume.assert_called_with(0)

    def test_position(self, engine):
        assert engine.position == 30.0

    def test_duration(self, engine):
        assert engine.duration == 180.0

    def test_listener_fires(self, engine):
        from src.core.audio_engine import PlaybackState
        received = []
        engine.add_listener(received.append)
        engine._emit(PlaybackState.PLAYING)
        assert len(received) == 1
        assert received[0].state == PlaybackState.PLAYING

    def test_remove_listener(self, engine):
        cb = MagicMock()
        engine.add_listener(cb)
        engine.remove_listener(cb)
        from src.core.audio_engine import PlaybackState
        engine._emit(PlaybackState.PLAYING)
        cb.assert_not_called()
