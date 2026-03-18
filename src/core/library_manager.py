# -*- coding: utf-8 -*-
"""Library manager  -  scans folders, indexes metadata, manages SQLite database."""

from __future__ import annotations

import hashlib
import logging
import threading
from pathlib import Path
from typing import Callable, Optional

log = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int, str], None]   # scanned, total, current_file


class LibraryManager:
    """Manages the persistent music library backed by SQLite via SQLAlchemy."""

    def __init__(self, settings) -> None:  # type: ignore[type-arg]
        self._settings = settings
        self._db_path = Path.home() / ".aurora" / "library.db"
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._engine = None
        self._Session = None
        self._scan_thread: Optional[threading.Thread] = None
        self._cancel_scan = threading.Event()
        self._listeners: list[ProgressCallback] = []
        self._init_db()

    # ------------------------------------------------------------------
    # Database bootstrap
    # ------------------------------------------------------------------

    def _init_db(self) -> None:
        try:
            from sqlalchemy import (
                create_engine, Column, Integer, String, Float,
                Boolean, DateTime, Text
            )
            from sqlalchemy.orm import declarative_base, sessionmaker
            import datetime

            engine = create_engine(
                f"sqlite:///{self._db_path}",
                connect_args={"check_same_thread": False},
            )
            Base = declarative_base()

            class TrackRecord(Base):  # type: ignore[valid-type]
                __tablename__ = "tracks"
                id = Column(Integer, primary_key=True, autoincrement=True)
                path = Column(String, unique=True, nullable=False, index=True)
                title = Column(String, default="")
                artist = Column(String, default="", index=True)
                album = Column(String, default="", index=True)
                album_artist = Column(String, default="")
                genre = Column(String, default="")
                year = Column(Integer, default=0)
                track_number = Column(Integer, default=0)
                disc_number = Column(Integer, default=1)
                duration = Column(Float, default=0.0)
                bitrate = Column(Integer, default=0)
                sample_rate = Column(Integer, default=44100)
                bit_depth = Column(Integer, default=16)
                file_size = Column(Integer, default=0)
                format = Column(String, default="")
                replay_gain = Column(Float, default=0.0)
                album_art_path = Column(String, nullable=True)
                play_count = Column(Integer, default=0)
                last_played = Column(DateTime, nullable=True)
                date_added = Column(DateTime, default=datetime.datetime.utcnow)
                rating = Column(Integer, default=0)
                loved = Column(Boolean, default=False)
                file_hash = Column(String, nullable=True, index=True)
                lyrics = Column(Text, nullable=True)

            class PlaylistRecord(Base):  # type: ignore[valid-type]
                __tablename__ = "playlists"
                id = Column(Integer, primary_key=True, autoincrement=True)
                name = Column(String, unique=True)
                created_at = Column(DateTime, default=datetime.datetime.utcnow)
                track_paths = Column(Text, default="")   # JSON list

            Base.metadata.create_all(engine)
            self._engine = engine
            self._Session = sessionmaker(bind=engine)
            self._TrackRecord = TrackRecord
            self._PlaylistRecord = PlaylistRecord
            log.info("Library database initialised at %s", self._db_path)
        except ImportError:
            log.warning("SQLAlchemy not installed  -  library features disabled. "
                        "Install with: pip install sqlalchemy")

    # ------------------------------------------------------------------
    # Scanning
    # ------------------------------------------------------------------

    def scan_folder(
        self,
        folder: Path,
        recursive: bool = True,
        on_progress: Optional[ProgressCallback] = None,
    ) -> None:
        """Start a background folder scan."""
        if self._scan_thread and self._scan_thread.is_alive():
            log.warning("Scan already in progress  -  cancelling previous")
            self._cancel_scan.set()
            self._scan_thread.join(timeout=3)

        self._cancel_scan.clear()
        self._scan_thread = threading.Thread(
            target=self._scan_worker,
            args=(folder, recursive, on_progress),
            daemon=True,
            name="aurora-scan",
        )
        self._scan_thread.start()

    def cancel_scan(self) -> None:
        self._cancel_scan.set()

    def _scan_worker(
        self,
        folder: Path,
        recursive: bool,
        on_progress: Optional[ProgressCallback],
    ) -> None:
        from src.core.audio_engine import SUPPORTED_EXTENSIONS
        from src.utils.tag_editor import read_tags

        pattern = "**/*" if recursive else "*"
        files = [
            p for p in folder.glob(pattern)
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
        ]
        total = len(files)
        log.info("Scanning %d files in %s", total, folder)

        processed = 0
        for i, path in enumerate(files):
            if self._cancel_scan.is_set():
                log.info("Scan cancelled at %d/%d", i, total)
                break
            try:
                if on_progress:
                    on_progress(i + 1, total, path.name)
                if not self._is_indexed(path):
                    track = read_tags(path)
                    track["path"] = str(path)   # ensure path key is set
                    self._upsert_track(track)
                processed = i + 1
            except Exception as exc:
                log.debug("Error scanning %s: %s", path, exc)

        log.info("Scan complete (%d files processed)", processed)

    def _is_indexed(self, path: Path) -> bool:
        if self._Session is None:
            return False
        try:
            session = self._Session()
            exists = session.query(self._TrackRecord).filter_by(
                path=str(path)
            ).first() is not None
            session.close()
            return exists
        except Exception:
            return False

    def _upsert_track(self, track) -> None:
        """Insert or update a track in the database. Accepts Track dataclass or dict."""
        if self._Session is None:
            return
        try:
            # Normalise: accept both Track dataclass and plain dict
            if isinstance(track, dict):
                path = Path(track["path"]) if "path" in track else None
                if path is None:
                    return
                data = dict(
                    path=str(path),
                    title=track.get("title", ""),
                    artist=track.get("artist", ""),
                    album=track.get("album", ""),
                    genre=track.get("genre", ""),
                    year=track.get("year", 0),
                    track_number=track.get("track_number", 0),
                    disc_number=track.get("disc_number", 1),
                    duration=track.get("duration", 0.0),
                    bitrate=track.get("bitrate", 0),
                    sample_rate=track.get("sample_rate", 44100),
                    bit_depth=track.get("bit_depth", 16),
                    format=track.get("format", ""),
                    replay_gain=track.get("replay_gain", 0.0),
                    file_size=path.stat().st_size if path.exists() else 0,
                )
            else:
                path = track.path
                data = dict(
                    path=str(path),
                    title=track.title,
                    artist=track.artist,
                    album=track.album,
                    genre=getattr(track, "genre", ""),
                    year=getattr(track, "year", 0),
                    track_number=getattr(track, "track_number", 0),
                    disc_number=getattr(track, "disc_number", 1),
                    duration=track.duration,
                    bitrate=track.bitrate,
                    sample_rate=track.sample_rate,
                    bit_depth=track.bit_depth,
                    format=track.format,
                    replay_gain=track.replay_gain,
                    file_size=path.stat().st_size if path.exists() else 0,
                )
            session = self._Session()
            existing = session.query(self._TrackRecord).filter_by(
                path=data["path"]
            ).first()
            if existing:
                for k, v in data.items():
                    setattr(existing, k, v)
            else:
                session.add(self._TrackRecord(**data))
            session.commit()
            session.close()
        except Exception as exc:
            log.debug("DB upsert failed: %s", exc)

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def search(self, query: str, limit: int = 200) -> list:
        """Full-text search across title, artist, album."""
        if self._Session is None:
            return []
        session = self._Session()
        try:
            q = f"%{query}%"
            TR = self._TrackRecord
            results = (
                session.query(TR)
                .filter(
                    TR.title.like(q) | TR.artist.like(q) | TR.album.like(q)
                )
                .limit(limit)
                .all()
            )
            return self._records_to_tracks(results)
        finally:
            session.close()

    def get_all(self, sort_by: str = "artist", limit: int = 5000) -> list:
        if self._Session is None:
            return []
        session = self._Session()
        try:
            col = getattr(self._TrackRecord, sort_by, self._TrackRecord.artist)
            results = session.query(self._TrackRecord).order_by(col).limit(limit).all()
            return self._records_to_tracks(results)
        finally:
            session.close()

    def get_artists(self) -> list[str]:
        if self._Session is None:
            return []
        session = self._Session()
        try:
            rows = session.query(self._TrackRecord.artist).distinct().all()
            return sorted({r.artist for r in rows if r.artist})
        finally:
            session.close()

    def get_albums(self, artist: Optional[str] = None) -> list[str]:
        if self._Session is None:
            return []
        session = self._Session()
        try:
            q = session.query(self._TrackRecord.album).distinct()
            if artist:
                q = q.filter_by(artist=artist)
            return sorted({r.album for r in q.all() if r.album})
        finally:
            session.close()

    def find_duplicates(self) -> list[list]:
        """Find tracks with identical file content (by hash)."""
        if self._Session is None:
            return []
        session = self._Session()
        try:
            from sqlalchemy import func
            dupes = (
                session.query(self._TrackRecord.file_hash)
                .group_by(self._TrackRecord.file_hash)
                .having(func.count(self._TrackRecord.file_hash) > 1)
                .all()
            )
            groups = []
            for (h,) in dupes:
                if h:
                    group = session.query(self._TrackRecord).filter_by(file_hash=h).all()
                    groups.append(self._records_to_tracks(group))
            return groups
        finally:
            session.close()

    def update_play_count(self, path: Path) -> None:
        import datetime
        if self._Session is None:
            return
        session = self._Session()
        try:
            rec = session.query(self._TrackRecord).filter_by(path=str(path)).first()
            if rec:
                rec.play_count = (rec.play_count or 0) + 1
                rec.last_played = datetime.datetime.utcnow()
                session.commit()
        finally:
            session.close()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _records_to_tracks(self, records: list) -> list:
        """Convert SQLAlchemy records to Track objects."""
        from src.core.playlist_manager import Track
        result = []
        for r in records:
            try:
                t = Track(
                    path=Path(r.path),
                    title=r.title or "",
                    artist=r.artist or "",
                    album=r.album or "",
                    duration=r.duration or 0.0,
                    track_number=r.track_number or 0,
                    disc_number=r.disc_number or 1,
                    year=r.year or 0,
                    genre=r.genre or "",
                    format=r.format or "",
                    bitrate=r.bitrate or 0,
                    sample_rate=r.sample_rate or 44100,
                    bit_depth=r.bit_depth or 16,
                    replay_gain=r.replay_gain or 0.0,
                )
                result.append(t)
            except Exception as exc:
                log.debug("Could not convert record %s: %s", getattr(r, "path", "?"), exc)
        return result

    @property
    def total_tracks(self) -> int:
        if self._Session is None:
            return 0
        session = self._Session()
        try:
            return session.query(self._TrackRecord).count()
        finally:
            session.close()
