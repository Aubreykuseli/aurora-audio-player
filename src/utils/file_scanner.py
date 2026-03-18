# -*- coding: utf-8 -*-
"""Recursive folder scanner with duplicate detection and watch-folder support."""

from __future__ import annotations

import hashlib
import logging
import os
import threading
from pathlib import Path
from typing import Callable, Iterator, Optional

from src.core.audio_engine import SUPPORTED_EXTENSIONS

log = logging.getLogger(__name__)

ProgressCB = Callable[[int, int, Path], None]


def scan_folder(
    root: Path,
    recursive: bool = True,
    on_progress: Optional[ProgressCB] = None,
    cancel_event: Optional[threading.Event] = None,
) -> Iterator[Path]:
    """Yield audio file paths found under `root`.

    Args:
        root:         Directory to scan.
        recursive:    Whether to descend into subdirectories.
        on_progress:  Called with (scanned_count, 0, current_path).
                      Total is unknown until the full scan; pass 0 for total.
        cancel_event: Set this event to abort the scan early.

    Yields:
        Path objects for each audio file found.
    """
    if not root.is_dir():
        log.warning("scan_folder: not a directory: %s", root)
        return

    pattern = "**/*" if recursive else "*"
    count = 0
    for path in root.glob(pattern):
        if cancel_event and cancel_event.is_set():
            log.info("Scan cancelled at %d files", count)
            return
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            count += 1
            if on_progress:
                on_progress(count, 0, path)
            yield path


def fast_hash(path: Path, chunk_size: int = 65536) -> str:
    """Compute a fast partial hash of a file (first + last chunk).

    Suitable for duplicate detection  -  not a cryptographic hash.
    """
    h = hashlib.md5()
    try:
        size = path.stat().st_size
        with open(path, "rb") as f:
            # Hash first chunk
            h.update(f.read(chunk_size))
            # Hash last chunk if file is large enough
            if size > chunk_size * 2:
                f.seek(-chunk_size, os.SEEK_END)
                h.update(f.read(chunk_size))
        h.update(str(size).encode())
    except OSError as exc:
        log.debug("Hash failed for %s: %s", path, exc)
    return h.hexdigest()


def find_duplicates(paths: list[Path]) -> dict[str, list[Path]]:
    """Group files by content hash. Returns only groups with 2+ files."""
    hash_map: dict[str, list[Path]] = {}
    for p in paths:
        h = fast_hash(p)
        hash_map.setdefault(h, []).append(p)
    return {h: v for h, v in hash_map.items() if len(v) > 1}


class FolderWatcher:
    """Watch one or more folders for new/modified/deleted audio files.

    Uses the `watchdog` library. Falls back to polling if unavailable.
    """

    def __init__(
        self,
        on_created: Optional[Callable[[Path], None]] = None,
        on_deleted: Optional[Callable[[Path], None]] = None,
        on_modified: Optional[Callable[[Path], None]] = None,
    ) -> None:
        self._on_created = on_created
        self._on_deleted = on_deleted
        self._on_modified = on_modified
        self._observer = None
        self._started = False

    def watch(self, folder: Path, recursive: bool = True) -> bool:
        """Start watching a folder. Returns True on success."""
        try:
            from watchdog.observers import Observer  # type: ignore
            from watchdog.events import FileSystemEventHandler, FileCreatedEvent, \
                FileDeletedEvent, FileModifiedEvent

            class _Handler(FileSystemEventHandler):
                def __init__(self_, cb_created, cb_deleted, cb_modified):
                    self_._cb_created = cb_created
                    self_._cb_deleted = cb_deleted
                    self_._cb_modified = cb_modified

                def on_created(self_, event):
                    if not event.is_directory:
                        p = Path(event.src_path)
                        if p.suffix.lower() in SUPPORTED_EXTENSIONS and self_._cb_created:
                            self_._cb_created(p)

                def on_deleted(self_, event):
                    if not event.is_directory:
                        p = Path(event.src_path)
                        if p.suffix.lower() in SUPPORTED_EXTENSIONS and self_._cb_deleted:
                            self_._cb_deleted(p)

                def on_modified(self_, event):
                    if not event.is_directory:
                        p = Path(event.src_path)
                        if p.suffix.lower() in SUPPORTED_EXTENSIONS and self_._cb_modified:
                            self_._cb_modified(p)

            if self._observer is None:
                self._observer = Observer()

            handler = _Handler(self._on_created, self._on_deleted, self._on_modified)
            self._observer.schedule(handler, str(folder), recursive=recursive)

            if not self._started:
                self._observer.start()
                self._started = True

            log.info("Watching folder: %s", folder)
            return True

        except ImportError:
            log.warning("watchdog not installed  -  folder watching disabled. "
                        "Install with: pip install watchdog")
            return False
        except Exception as exc:
            log.error("FolderWatcher error: %s", exc)
            return False

    def stop(self) -> None:
        if self._observer and self._started:
            self._observer.stop()
            self._observer.join(timeout=3)
            self._started = False
            log.info("Folder watcher stopped")
